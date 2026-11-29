"""Long actions as background jobs with a state to poll (design P8).

Trialing, discarding a trial, approving, running every case and running the
agent can take seconds or minutes. Each one answers at once with a job_id and
runs in a thread of the API process; the front end polls /api/jobs/<id>.

States: running, ok, error, interrupted. A job still running when the API stops
shows up as interrupted on the next start, and the action can be repeated. The
job records live in an Elasticsearch index so they survive the restart.
"""
import threading
import traceback
import uuid
from datetime import datetime, timezone

from context.stores import Facts, StoreError

STATES = ("running", "ok", "error", "interrupted")
INDEX = "portal-jobs"
MAPPING = {"dynamic": "strict", "properties": {
    "id": {"type": "keyword"}, "action": {"type": "keyword"}, "target": {"type": "keyword"},
    "person": {"type": "keyword"}, "state": {"type": "keyword"}, "refused": {"type": "boolean"},
    "started": {"type": "date"}, "finished": {"type": "date"}, "error": {"type": "text"},
    "result": {"type": "object", "enabled": False}}}


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


class MemoryJobStore:
    def __init__(self):
        self.jobs = {}

    def put(self, job):
        self.jobs[job["id"]] = dict(job)

    def get(self, id_):
        return dict(self.jobs[id_]) if id_ in self.jobs else None

    def running(self):
        return [dict(j) for j in self.jobs.values() if j["state"] == "running"]


class ElasticJobStore:
    def __init__(self, facts=None, index=INDEX):
        self.facts = facts or Facts()
        self.index = index
        try:
            self.facts.call("PUT", self.index, {"mappings": MAPPING})
        except StoreError as error:
            if "resource_already_exists_exception" not in str(error):
                raise

    def put(self, job):
        self.facts.call("PUT", f"{self.index}/_doc/{job['id']}?refresh=wait_for", job)

    def get(self, id_):
        try:
            return self.facts.call("GET", f"{self.index}/_doc/{id_}")["_source"]
        except StoreError as error:
            if "HTTP 404" in str(error):
                return None
            raise

    def running(self):
        r = self.facts.call("POST", f"{self.index}/_search",
                            {"query": {"term": {"state": "running"}}, "size": 1000})
        return [h["_source"] for h in r["hits"]["hits"]]


class Refused(Exception):
    """An expected refusal inside a job (for example discovery.decision.Refusal)."""


class Jobs:
    def __init__(self, store=None, refusals=(Refused,)):
        self.store = store or MemoryJobStore()
        self.refusals = tuple(refusals)
        self.threads = {}
        for job in self.store.running():
            job.update(state="interrupted", finished=now(),
                       error="the API stopped while the job was running; repeat the action")
            self.store.put(job)

    def start(self, action, target, person, work, done=None):
        """Runs work() in a thread. done(job) is called at the end (for the audit record)."""
        job = {"id": uuid.uuid4().hex, "action": action, "target": target, "person": person.username,
               "state": "running", "started": now()}
        self.store.put(job)

        def run():
            try:
                job.update(state="ok", result=work())
            except self.refusals as error:
                job.update(state="error", refused=True, error=str(error))
            except Exception as error:  # the job reports it; the API keeps running
                job.update(state="error", error=f"{type(error).__name__}: {error}",
                           result={"trace": traceback.format_exc(limit=5)})
            job["finished"] = now()
            self.store.put(job)
            if done:
                done(dict(job))

        thread = threading.Thread(target=run, name=f"job-{action}-{job['id'][:8]}", daemon=True)
        self.threads[job["id"]] = thread
        thread.start()
        return dict(job)

    def get(self, id_):
        return self.store.get(id_)

    def wait(self, id_, timeout=None):
        """For the tests and the command line: blocks until the job ends."""
        thread = self.threads.get(id_)
        if thread:
            thread.join(timeout)
        return self.get(id_)
