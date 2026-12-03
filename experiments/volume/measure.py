"""Volume test: loads the scaled data set and measures each part of the project at that size.

For each scale: generate (scale.py), load into Neo4j and Elasticsearch (context.load),
then time
  - the IP scenario investigation (copy 0, and the same scenario in the last copy);
  - the discovery (on a copy of the ontology, writing nothing);
  - the portal API: entity search, neighbourhood, traversal and graph defects;
  - the incident MCP tools (the same toolbox, in process);
  - the facts: correlation of every finding against the answer key (target, business
    unit), search_facts and the aggregation by business unit in Elasticsearch.
The normal load of data/synthetic is restored at the end, even after a failure.

Usage, from the project root:
  .venv/bin/python experiments/volume/measure.py --copies 1 10 100 [--findings-factor 1] [--out FILE]
"""
import argparse
import json
import resource
import shutil
import statistics
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from context.investigate import investigate  # noqa: E402
from context.load import load  # noqa: E402
from context.stores import Facts, Graph  # noqa: E402
from context.toolbox import Toolbox  # noqa: E402
from scale import renamer, scale  # noqa: E402

SOURCE = ROOT / "data" / "synthetic"
DATA = Path(__file__).resolve().parent / "data"


def timed(fn, *args, repeat=1, **kwargs):
    """(result of the last call, median seconds)."""
    times, result = [], None
    for _ in range(repeat):
        start = time.perf_counter()
        result = fn(*args, **kwargs)
        times.append(time.perf_counter() - start)
    return result, round(statistics.median(times), 3)


def peak_mb():
    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)


def scenario_ids(scenario, k):
    rename = renamer(k)
    return json.loads(rename(json.dumps(scenario)))


def investigation(scenario, copies):
    out = {}
    for k in sorted({0, copies - 1}):
        s = scenario_ids(scenario, k)
        e = s["expected"]
        r, seconds = timed(investigate, s["ip"], s["at"], network=e["network"], repeat=3)
        hops = {h: sorted(row["node"]["id"] for row in rows) for h, rows in r["traversal"].items()}
        out[f"copy_{k}"] = {"seconds": seconds, "queries": r["queries"],
                            "identity_ok": hops.get("identity") == [e["identity"]],
                            "reach_ok": hops.get("reach") == sorted(e["reach"]),
                            "candidates": len(r["candidates"])}
    s = scenario_ids(scenario, 0)
    r, seconds = timed(investigate, s["ip"], s["at"], repeat=3)
    out["ambiguous_ip"] = {"seconds": seconds, "candidates": len(r["candidates"])}
    return out


def discovery():
    from discovery.discover import discover
    from discovery.workspace import Workspace
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copytree(ROOT / "ontology", Path(tmp) / "ontology", ignore=shutil.ignore_patterns("__pycache__"))
        start = time.perf_counter()
        report, generated = discover(Workspace(tmp), Graph(), Facts(), write=False)
        seconds = round(time.perf_counter() - start, 2)
    kinds = {}
    for p in generated:
        kinds[p["kind"]] = kinds.get(p["kind"], 0) + 1
    return {"seconds": seconds, "proposals": len(generated), "by_kind": kinds,
            "measures": report.get("measures")}


def portal(scenario):
    from fastapi.testclient import TestClient
    from portal.api.app import create_app
    from portal.api.jobs import Jobs, MemoryJobStore
    from portal.api.results import MemoryResults
    from tests.portal_support import SETTINGS, Keys, MemoryAudit
    from context import computations
    from discovery.workspace import Workspace
    from portal.api.computations import Watcher
    keys = Keys()
    jobs = Jobs(MemoryJobStore())
    app = create_app(settings=SETTINGS, keys=keys, audit=MemoryAudit(), results=MemoryResults(), jobs=jobs)
    # The defects come from the background computation (background-computations): in memory here, so the
    # measure neither reads nor writes the results of a real portal.
    app.state.computations = Watcher(jobs, Workspace(), Graph, Facts, computations.MemoryResults(),
                                     computations.MemoryMarks(), interval=0)
    client = TestClient(app)
    h = keys.header("tester")
    e = scenario["expected"]
    calls = {
        "search": lambda: client.get("/api/entities", params={"q": "api-checkout"}, headers=h),
        "neighbors": lambda: client.get("/api/entities/neighbors", params={"id": e["resource"]}, headers=h),
        "traversal": lambda: client.post("/api/traversal", headers=h, json={
            "value": scenario["ip"], "at": scenario["at"], "network": e["network"]}),
    }
    out = {}
    for name, call in calls.items():
        r, seconds = timed(call, repeat=3)
        out[name] = {"seconds": seconds, "status": r.status_code}
        if name == "search":
            out[name]["found"] = len(r.json()["entities"])
    # The first call starts the background computation; the time it takes is the old cost of every call.
    first = client.get("/api/ontology/defects", headers=h).json()
    done = jobs.wait(first["computed"]["running"])
    r, seconds = timed(lambda: client.get("/api/ontology/defects", headers=h), repeat=3)
    body = r.json()
    out["defects"] = {"seconds": seconds, "status": r.status_code, "computation_seconds": done["result"]["seconds"],
                      "nodes": body["nodes"], "edges": body["edges"], "summary": body["summary"]}
    return out


def attack_paths(scenario):
    """The attack paths at the scenario time (not kept: each request has its own time, proposal and crown jewel)."""
    from context import attack_paths as paths
    r, seconds = timed(paths.attack_paths, Graph(), Facts(), scenario["at"], repeat=3)
    return {"seconds": seconds, "total": r["total"]}


def mcp_tools(scenario):
    e = scenario["expected"]
    box = Toolbox(Graph(), Facts())
    out = {}
    r, out["resolve_observable"] = timed(box.run, "resolve_observable", {
        "type": "NetworkAddress", "value": scenario["ip"], "at": scenario["at"], "network": e["network"],
        "scope": None}, repeat=3)
    t, out["traverse"] = timed(box.run, "traverse", {"pattern": "T1071", "start": [e["address"]],
                                                     "at": scenario["at"]}, repeat=3)
    f, out["search_facts"] = timed(box.run, "search_facts", {"pattern": "T1071", "traversal_id": t["traversal_id"]},
                                   repeat=3)
    out["response_kb"] = round(len(json.dumps(f)) / 1024, 1)
    out["truncated"] = f.get("truncated", {})
    return out


def read_all(facts, index, size=5000):
    """Every document of a fact index, paginated by context.id (search_after)."""
    docs, after = [], None
    while True:
        body = {"size": size, "sort": [{"context.id": "asc"}], "_source": ["context"],
                "query": {"match_all": {}}}
        if after:
            body["search_after"] = after
        hits = facts.call("POST", f"{index}/_search", body)["hits"]["hits"]
        if not hits:
            return docs
        docs.extend(h["_source"] for h in hits)
        after = hits[-1]["sort"]


def facts_correlation(copies, findings_factor):
    """Every finding against the answer key: is its target the expected entity, and does it carry a BU?"""
    answer = json.loads((SOURCE / "findings_answer_key.json").read_text(encoding="utf-8"))
    expected = {}
    for k in range(copies):
        rename = renamer(k)
        for doc in json.loads(rename(json.dumps(answer))):
            c = doc["context"]
            ids = [c["id"]] + [c["id"].replace("ACH-SYNT-", f"ACH-SYNT-F{m:03d}-") for m in range(1, findings_factor)]
            for i in ids:
                expected[i] = c["target"]["id"]
    facts = Facts()
    start = time.perf_counter()
    docs = read_all(facts, "findings")
    read_seconds = round(time.perf_counter() - start, 2)
    right = wrong = no_target = with_bu = 0
    for d in docs:
        c = d.get("context") or {}
        target = (c.get("target") or {}).get("id")
        if not target:
            no_target += 1
        elif target == expected.get(c.get("id")):
            right += 1
        else:
            wrong += 1
        if c.get("business_unit"):
            with_bu += 1
    agg, agg_seconds = timed(facts.search, "findings", {
        "size": 0, "query": {"term": {"context.state": "open"}},
        "aggs": {"bu": {"terms": {"field": "context.business_unit", "size": 50, "missing": "(sem BU)"}},
                 "sev": {"terms": {"field": "vulnerability.severity"}}}}, repeat=3)
    buckets = {b["key"]: b["doc_count"] for b in agg["aggregations"]["bu"]["buckets"]}
    return {"findings_in_index": len(docs), "expected": len(expected), "read_all_seconds": read_seconds,
            "target_right": right, "target_wrong": wrong, "without_target": no_target,
            "accuracy": round(right / max(1, right + wrong), 4), "with_business_unit": with_bu,
            "aggregation_seconds": agg_seconds, "open_by_bu": buckets}


def one_scale(copies, findings_factor):
    dest = DATA / f"x{copies}f{findings_factor}"
    summary, gen_seconds = timed(scale, copies, dest, findings_factor)
    before = peak_mb()
    loaded, load_seconds = timed(load, dest)
    scenario = json.loads((SOURCE / "scenario.json").read_text(encoding="utf-8"))
    result = {
        "copies": copies, "findings_factor": findings_factor, "generated": summary, "generate_seconds": gen_seconds,
        "load": {"seconds": load_seconds, "consistent": loaded["consistent"], "neo4j": loaded["neo4j"],
                 "elasticsearch": loaded["elasticsearch"], "defects": loaded["defects"],
                 "peak_mb_before": before, "peak_mb_after": peak_mb()},
        "investigation": investigation(scenario, copies),
        "mcp_tools": mcp_tools(scenario),
        "portal": portal(scenario),
        "attack_paths": attack_paths(scenario),
        "facts": facts_correlation(copies, findings_factor),
    }
    result["discovery"] = discovery()
    result["peak_mb"] = peak_mb()
    shutil.rmtree(dest, ignore_errors=True)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--copies", type=int, nargs="+", required=True)
    p.add_argument("--findings-factor", type=int, default=1)
    p.add_argument("--out", default=None)
    args = p.parse_args()
    results = []
    try:
        for copies in args.copies:
            print(f"=== {copies} copies x findings {args.findings_factor}", flush=True)
            r = one_scale(copies, args.findings_factor)
            results.append(r)
            print(json.dumps(r, indent=1, ensure_ascii=False), flush=True)
            if args.out:
                Path(args.out).write_text(json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8")
    finally:
        print("=== restoring the normal load", flush=True)
        assert load(SOURCE)["consistent"]
    return 0


if __name__ == "__main__":
    sys.exit(main())
