"""Heavy computations run after the data change, with the result kept (openspec/changes/archive/2026-12-01-background-computations).

  marks     every operation that changes the loaded data writes a mark (context-changes): the load, the
            load of one source, the crown jewels, a trial, discarding a trial and an approval;
  results   each computation keeps its last result (portal-computed) with the mark and the ontology
            version it started from; an error keeps the last good result;
  registry  the computations: the defects of the graph against the ontology, and the discovery
            (which writes pending proposals under the same rules as the command line, never decides).

The portal runs them in the background when the last mark or the ontology version changed
(portal/api/computations.py). From the command line, after a load done by hand:

  python3 -m context.computations [defects] [discovery]
"""
import argparse
import json
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from context.stores import StoreError

CHANGES_INDEX = "context-changes"
RESULTS_INDEX = "portal-computed"
KINDS = ("load", "source", "crown_jewels", "trial", "discard_trial", "approve")
CHANGES_MAPPING = {"dynamic": "strict", "properties": {
    "id": {"type": "keyword"}, "kind": {"type": "keyword"}, "at": {"type": "date"},
    "ontology_version": {"type": "keyword"}, "ontology": {"type": "keyword"}, "detail": {"type": "keyword"}}}
RESULTS_MAPPING = {"dynamic": "strict", "properties": {
    "name": {"type": "keyword"}, "change": {"type": "keyword"}, "change_at": {"type": "date"},
    "change_kind": {"type": "keyword"}, "ontology_version": {"type": "keyword"},
    "started": {"type": "date"}, "finished": {"type": "date"}, "seconds": {"type": "float"},
    "error": {"type": "text"}, "error_at": {"type": "date"}, "error_change": {"type": "keyword"},
    "error_version": {"type": "keyword"}, "result": {"type": "object", "enabled": False}}}


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def ontology_path(ontology=None):
    from ontology import validate
    return str(Path(ontology or validate.ROOT).resolve())


def _create(facts, index, mapping):
    try:
        facts.call("PUT", index, {"mappings": mapping})
    except StoreError as error:
        if "resource_already_exists_exception" not in str(error):
            raise


# --- marks -----------------------------------------------------------------------------------
class MemoryMarks:
    def __init__(self):
        self.marks = []

    def put(self, mark):
        self.marks.append(dict(mark))

    def latest(self):
        return dict(self.marks[-1]) if self.marks else None


class ElasticMarks:
    def __init__(self, facts=None, index=CHANGES_INDEX):
        from context.stores import Facts
        self.facts, self.index = facts or Facts(), index
        _create(self.facts, self.index, CHANGES_MAPPING)

    def put(self, mark):
        self.facts.call("PUT", f"{self.index}/_doc/{mark['id']}?refresh=wait_for", mark)

    def latest(self):
        hits = self.facts.call("POST", f"{self.index}/_search",
                               {"size": 1, "sort": [{"at": "desc"}]})["hits"]["hits"]
        return hits[0]["_source"] if hits else None


def mark(facts, kind, ontology=None, detail=None, version=None):
    """Records that the loaded data changed. Called at the end of an operation that succeeded.

    The mark is a signal for the background computations: when it cannot be written (the store is
    down, or a test passes a fake store) the operation already holds, so it only warns.
    """
    assert kind in KINDS, kind
    try:
        if version is None:
            from ontology import validate
            version = validate.load_model(ontology).version
        entry = {"id": uuid.uuid4().hex, "kind": kind, "at": now(), "ontology_version": version,
                 "ontology": ontology_path(ontology), **({"detail": str(detail)} if detail else {})}
        ElasticMarks(facts).put(entry)
        return entry
    except Exception as error:  # noqa: BLE001  (see the docstring)
        print(f"warning: the data change mark ({kind}) was not written: {error}", file=sys.stderr)
        return None


# --- results ---------------------------------------------------------------------------------
class MemoryResults:
    def __init__(self):
        self.docs = {}

    def get(self, name):
        return dict(self.docs[name]) if name in self.docs else None

    def put(self, doc):
        self.docs[doc["name"]] = dict(doc)


class ElasticResults:
    def __init__(self, facts=None, index=RESULTS_INDEX):
        from context.stores import Facts
        self.facts, self.index = facts or Facts(), index
        _create(self.facts, self.index, RESULTS_MAPPING)

    def get(self, name):
        try:
            return self.facts.call("GET", f"{self.index}/_doc/{name}")["_source"]
        except StoreError as error:
            if "HTTP 404" in str(error):
                return None
            raise

    def put(self, doc):
        self.facts.call("PUT", f"{self.index}/_doc/{doc['name']}?refresh=wait_for", doc)


# --- the computations --------------------------------------------------------------------------
def defects(graph, facts, workspace):
    """The defects of the loaded graph against the ontology in force (the checks of cogl verify)."""
    from cogl.verify import summary, verify
    from context.verify import read_graph
    from ontology import validate
    m = validate.load_model(workspace.ontology)
    nodes, edges = read_graph(graph.cypher)
    found = verify(m, nodes, edges)
    return {"version": m.version, "nodes": len(nodes), "edges": len(edges), "summary": summary(found),
            "defects": [{"class": c, "element": e, "message": msg} for c, e, msg in found]}


def discovery(graph, facts, workspace):
    """The discovery, writing the proposals like the command line, under the lock of the decisions."""
    from discovery.decision import lock
    from discovery.discover import discover
    with lock(workspace):
        report, generated = discover(workspace, graph, facts)
    states = [p.get("state", "pending") for p in generated]
    return {"sources": {s: {"adapter": d["adapter"], "fields": len(d["fields"]), "pairs": len(d["pairs"])}
                        for s, d in report["sources"].items()},
            "proposals": [p["id"] for p in generated], "pending": states.count("pending"),
            "invalid": states.count("invalid"), "measures": report.get("measures")}


REGISTRY = {"defects": defects, "discovery": discovery}


def current_version(workspace):
    from ontology import validate
    return validate.load_model(workspace.ontology).version


def run(name, graph, facts, workspace, results, marks):
    """Runs one computation and keeps its result with the mark and version it started from.

    An error keeps the last good result and records the error; it is raised again for the job."""
    if name not in REGISTRY:
        raise KeyError(f"unknown computation: {name}")
    latest = marks.latest() or {}
    version = current_version(workspace)
    started, clock = now(), time.perf_counter()
    try:
        result = REGISTRY[name](graph, facts, workspace)
    except Exception as error:
        kept = results.get(name) or {"name": name}
        kept.update(error=f"{type(error).__name__}: {error}", error_at=now(), error_version=version,
                    **({"error_change": latest["id"]} if latest.get("id") else {}))
        results.put(kept)
        raise
    doc = {"name": name, "change": latest.get("id"), "change_at": latest.get("at"), "change_kind": latest.get("kind"),
           "ontology_version": version, "started": started, "finished": now(),
           "seconds": round(time.perf_counter() - clock, 3), "result": result}
    results.put({k: v for k, v in doc.items() if v is not None})  # a success clears the last error
    return doc


def failed_on(doc, latest, version):
    """True when the last attempt on these same data and ontology failed: the watcher does not retry it
    by itself (a person can ask again), so a computation that always fails does not loop."""
    return bool(doc and doc.get("error") and doc.get("error_version") == version
                and doc.get("error_change") == (latest or {}).get("id"))


def is_stale(doc, latest, version):
    """True when the data or the ontology changed after the result was computed."""
    if not doc or "finished" not in doc:
        return True
    return doc.get("change") != (latest or {}).get("id") or doc.get("ontology_version") != version


def main(argv=None):
    from context.stores import Facts, Graph
    from discovery.workspace import Workspace
    p = argparse.ArgumentParser(prog="python3 -m context.computations", description=__doc__.splitlines()[0])
    p.add_argument("names", nargs="*", help=f"computations to run: {', '.join(REGISTRY)} (default: all)")
    p.add_argument("--workspace", default=None, help="root with ontology/ and proposals/ (default: the project)")
    args = p.parse_args(argv)
    unknown = sorted(set(args.names) - set(REGISTRY))
    if unknown:
        p.error(f"unknown computation(s): {', '.join(unknown)}; known: {', '.join(REGISTRY)}")
    graph, facts, workspace = Graph(), Facts(), Workspace(args.workspace)
    results, marks = ElasticResults(facts), ElasticMarks(facts)
    out = {}
    for name in args.names or list(REGISTRY):
        doc = run(name, graph, facts, workspace, results, marks)
        out[name] = {k: doc[k] for k in ("change", "change_kind", "ontology_version", "finished", "seconds")}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
