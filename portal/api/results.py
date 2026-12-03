"""Results of the ontology tests: case runs and agent runs (design P5).

They go to the Elasticsearch index portal-tests, because they are bulky and need
no diff review. Each one carries the case, the proposal (or none), the ontology
version, who ran it, when, and the result.

The ontology version is the hash of the ontology/ folder in the last commit
(git rev-parse HEAD:ontology): any approval changes it, so a result goes stale
by itself.
"""
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from context.stores import Facts, StoreError

INDEX = "portal-tests"
MAPPING = {"dynamic": "strict", "properties": {
    "kind": {"type": "keyword"}, "case": {"type": "keyword"}, "run": {"type": "keyword"},
    "proposal": {"type": "keyword"},
    "ontology_version": {"type": "keyword"}, "person": {"type": "keyword"}, "at": {"type": "date"},
    "passed": {"type": "boolean"}, "passed_without": {"type": "boolean"}, "passed_with": {"type": "boolean"},
    "summary": {"type": "text"}, "detail": {"type": "object", "enabled": False}}}


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def ontology_version(root):
    """Hash of ontology/ in the last commit of the repository that holds `root`."""
    r = subprocess.run(["git", "-C", str(Path(root)), "rev-parse", "HEAD:ontology"], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"cannot read the ontology version: {r.stderr.strip()}")
    return r.stdout.strip()


class MemoryResults:
    def __init__(self):
        self.runs = []

    def save(self, run):
        run = {**run, "at": run.get("at") or now()}
        self.runs.append(run)
        return run

    def find(self, **terms):
        hits = [r for r in self.runs if all(r.get(k) == v for k, v in terms.items())]
        return sorted(hits, key=lambda r: r["at"], reverse=True)

    def count(self, **terms):
        return len(self.find(**terms))


class ElasticResults:
    def __init__(self, facts=None, index=INDEX):
        self.facts = facts or Facts()
        self.index = index
        try:
            self.facts.call("PUT", self.index, {"mappings": MAPPING})
        except StoreError as error:
            if "resource_already_exists_exception" not in str(error):
                raise
            # An index made before a field was added (e.g. run, of the assistants) gets the new fields.
            self.facts.call("PUT", f"{self.index}/_mapping", {"properties": MAPPING["properties"]})

    def save(self, run):
        run = {k: v for k, v in {**run, "at": run.get("at") or now()}.items() if v is not None}
        self.facts.call("POST", f"{self.index}/_doc?refresh=wait_for", run)
        return run

    @staticmethod
    def query(terms):
        must_not = [{"exists": {"field": k}} for k, v in terms.items() if v is None]
        filters = [{"term": {k: v}} for k, v in terms.items() if v is not None]
        return {"bool": {"filter": filters, "must_not": must_not}}

    def find(self, **terms):
        """The newest 500 matching runs (count() says how many there are)."""
        r = self.facts.call("POST", f"{self.index}/_search", {
            "query": self.query(terms), "sort": [{"at": "desc"}], "size": 500})
        return [h["_source"] for h in r["hits"]["hits"]]

    def count(self, **terms):
        return self.facts.call("POST", f"{self.index}/_count", {"query": self.query(terms)})["count"]


def latest_by_case(results, kind="case", **terms):
    """{case id: newest run} among the runs matching the terms."""
    out = {}
    for run in results.find(kind=kind, **terms):
        out.setdefault(run["case"], run)
    return out
