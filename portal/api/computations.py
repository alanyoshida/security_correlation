"""Background computations of the portal (openspec/changes/archive/2026-12-01-background-computations).

  GET  /api/computations          the state of each computation: last result, mark, stale, running job  (reader)
  POST /api/computations/{name}   starts a computation now, as a job                                       (tester)

The watcher compares, for each computation, the mark and the ontology version of its last result with
the last data change mark and the version in force. When they differ and no job of that computation
is running, it starts one through the portal jobs. It checks every PORTAL_COMPUTE_INTERVAL seconds
(30 by default) and right after the portal's own jobs that change the data.

It only acts on marks of the portal's own ontology folder: a load done with another folder (a test
with a copy) is recorded but starts nothing, so the discovery never writes in the portal's proposals
what it found in data loaded with another ontology.
"""
import os
import threading
from types import SimpleNamespace

from fastapi import APIRouter, Depends, HTTPException, Request

from context import computations
from portal.api.auth import Person, require

router = APIRouter()
SYSTEM = SimpleNamespace(username="system")
INTERVAL = 30
# Portal jobs after which the data may have changed (their functions write the mark themselves).
CHANGING_ACTIONS = {"trial", "discard_trial", "approve", "reject"}


class Watcher:
    def __init__(self, jobs, workspace, new_graph, new_facts, results=None, marks=None, interval=None):
        self.jobs, self.workspace = jobs, workspace
        self.new_graph, self.new_facts = new_graph, new_facts
        self._results, self._marks = results, marks
        self.interval = INTERVAL if interval is None else interval
        self.running = {}  # computation -> job id
        self.lock = threading.Lock()
        self.stop_event = threading.Event()
        self.thread = None

    # The Elasticsearch stores are created on first use, so building the app opens no connection.
    @property
    def results(self):
        if self._results is None:
            self._results = computations.ElasticResults(self.new_facts())
        return self._results

    @property
    def marks(self):
        if self._marks is None:
            self._marks = computations.ElasticMarks(self.new_facts())
        return self._marks

    def is_running(self, name):
        job_id = self.running.get(name)
        if not job_id:
            return None
        job = self.jobs.get(job_id)
        return job_id if job and job["state"] == "running" else None

    def start(self, name, person=SYSTEM):
        """Starts the computation unless one of it is already running; returns the job."""
        if name not in computations.REGISTRY:
            raise KeyError(name)
        with self.lock:
            job_id = self.is_running(name)
            if job_id:
                return self.jobs.get(job_id)

            def work():
                doc = computations.run(name, self.new_graph(), self.new_facts(), self.workspace,
                                       self.results, self.marks)
                return {k: doc[k] for k in ("change", "ontology_version", "finished", "seconds")}

            job = self.jobs.start(f"compute:{name}", name, person, work, done=lambda job: self.after_change())
            self.running[name] = job["id"]
            return job

    def own(self, mark):
        return not mark or mark.get("ontology") == computations.ontology_path(self.workspace.ontology)

    def check(self):
        """Starts the computations whose result is behind the data or the ontology. Returns their names."""
        latest = self.marks.latest()
        if not self.own(latest):
            return []
        version = computations.current_version(self.workspace)
        started = []
        for name in computations.REGISTRY:
            doc = self.results.get(name)
            if (not self.is_running(name) and computations.is_stale(doc, latest, version)
                    and not computations.failed_on(doc, latest, version)):
                self.start(name)
                started.append(name)
        return started

    def status(self, name):
        doc = self.results.get(name) or {}
        latest = self.marks.latest()
        version = computations.current_version(self.workspace)
        return {"name": name, "pending": "finished" not in doc,
                "finished": doc.get("finished"), "seconds": doc.get("seconds"),
                "change": doc.get("change"), "change_at": doc.get("change_at"), "change_kind": doc.get("change_kind"),
                "ontology_version": doc.get("ontology_version"),
                "stale": computations.is_stale(doc, latest, version),
                "latest_change": latest and {k: latest.get(k) for k in ("id", "kind", "at", "detail")},
                "other_ontology": not self.own(latest),
                "running": self.is_running(name),
                "error": doc.get("error"), "error_at": doc.get("error_at"),
                "result": doc.get("result")}

    def after_change(self):
        """Called right after a portal job that changed the data. Only while watching: the tests, which
        build the app without the watcher, call check() themselves."""
        if self.thread is None:
            return []
        try:
            return self.check()
        except Exception as error:  # noqa: BLE001  (the action that changed the data already holds)
            print(f"warning: background computations check failed: {error}")
            return []

    # --- the thread ---
    def loop(self):
        while not self.stop_event.wait(self.interval):
            try:
                self.check()
            except Exception as error:  # noqa: BLE001  (a store down must not stop the watch)
                print(f"warning: background computations check failed: {error}")

    def watch(self):
        if self.thread is None and self.interval > 0:
            try:
                self.check()
            except Exception as error:  # noqa: BLE001
                print(f"warning: background computations check failed: {error}")
            self.thread = threading.Thread(target=self.loop, name="computations-watcher", daemon=True)
            self.thread.start()

    def stop(self):
        self.stop_event.set()


def interval_from_env():
    return int(os.environ.get("PORTAL_COMPUTE_INTERVAL") or INTERVAL)


def watcher_of(request):
    return request.app.state.computations


def without_result(status):
    return {k: v for k, v in status.items() if k != "result"}


@router.get("/api/computations")
def list_computations(request: Request, person: Person = Depends(require("reader"))):
    w = watcher_of(request)
    out = []
    for name in computations.REGISTRY:
        s = w.status(name)
        result = s.get("result") or {}
        if name == "discovery":
            s["summary"] = {k: result.get(k) for k in ("pending", "invalid")} if result else None
        out.append(without_result(s))
    return {"computations": out}


@router.post("/api/computations/{name}", status_code=202)
def start_computation(name: str, request: Request, person: Person = Depends(require("tester"))):
    if name not in computations.REGISTRY:
        raise HTTPException(404, f"unknown computation: {name}; known: {', '.join(computations.REGISTRY)}")
    job = watcher_of(request).start(name, person)
    request.app.state.audit.record(request, person, "ok", action=f"compute:{name}", target=name)
    return {"job_id": job["id"], "state": job["state"]}
