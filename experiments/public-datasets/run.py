"""Loads the public datasets into the stores of the experiment and measures what the pipeline read.

Steps (openspec/changes/archive/2026-12-09-public-datasets):
1. converts each dataset to the format of the Elastic integration (to_ecs.py), counting what is discarded;
2. builds a source directory with the graph from the log (entities.py), the accepted calls as the raw source
   cloudtrail_data and the denied calls as cloudtrail_denied (raw index only, no adapter);
3. copies the ontology, with the adapters marking context.public_dataset instead of context.synthetic and no
   crown jewels;
4. runs context.load against the Neo4j and the Elasticsearch of the experiment (docker-compose.yml), and checks
   that the stores of the project did not change;
5. checks the answer key of each dataset through the observed-access endpoint of the portal (R26).

Nothing of the datasets goes to a language model. The result goes to data/result.json.

Usage: python3 experiments/public-datasets/run.py [--only DATASET ...]
"""
import argparse
import json
import shutil
import sys
import time
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path[:0] = [str(HERE), str(ROOT)]

import entities  # noqa: E402
import fetch  # noqa: E402
import to_ecs  # noqa: E402
from context import load as context_load  # noqa: E402
from context.stores import Facts, Graph  # noqa: E402

NEO4J_URL, ELASTIC_URL, PASSWORD = "http://127.0.0.1:7476", "http://127.0.0.1:9201", "public-datasets"
RUN = fetch.DATA / "run"


def experiment_stores():
    return Graph(url=NEO4J_URL, password=PASSWORD), Facts(url=ELASTIC_URL, password=PASSWORD)


def ontology_copy(target):
    """ontology/ with the adapters marking the dataset of each document and no crown jewels."""
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(ROOT / "ontology", target, ignore=shutil.ignore_patterns("__pycache__", "*.py"))
    for path in (target / "adapters").glob("*.yaml"):
        ad = yaml.safe_load(path.read_text(encoding="utf-8"))
        fact = ad.get("fact")
        if fact:
            fact.pop("fixed", None)
            fact.setdefault("fields", {})["context.public_dataset"] = "public_dataset"
        path.write_text(yaml.safe_dump(ad, allow_unicode=True, sort_keys=False), encoding="utf-8")
    jewels = target / "crown_jewels.yaml"
    jewels.write_text("crown_jewels: []\n", encoding="utf-8")
    return target


def source_dir(target, accepted, denied):
    """The directory context.load reads: graph from the log, no spreadsheet rows, incidents or risks."""
    if target.exists():
        shutil.rmtree(target)
    (target / "raw").mkdir(parents=True)
    graph, skipped = entities.graph_of(accepted)
    (target / "graph.json").write_text(json.dumps(graph, indent=1), encoding="utf-8")
    for name in ("incidents", "risks"):
        (target / f"{name}.json").write_text("[]\n", encoding="utf-8")
    shutil.copy(ROOT / "data" / "synthetic" / "business_units.csv", target / "business_units.csv")
    with open(target / "business_units.csv", encoding="utf-8") as f:
        header = f.readline()
    (target / "business_units.csv").write_text(header, encoding="utf-8")
    (target / "raw" / "cloudtrail_data.json").write_text(json.dumps(accepted), encoding="utf-8")
    (target / "raw" / "cloudtrail_denied.json").write_text(json.dumps(denied), encoding="utf-8")
    return graph, skipped


def project_counts():
    """Nodes and edges of the project's Neo4j and documents of its Elasticsearch, to check they do not change."""
    graph, facts = Graph(), Facts()
    g = graph.cypher("MATCH (n) WITH count(n) AS n OPTIONAL MATCH ()-[r]->() RETURN n, count(r) AS r")[0]
    indices = facts.call("GET", "_cat/indices?format=json&h=index,docs.count")
    return {"neo4j": g, "elasticsearch": {i["index"]: i["docs.count"] for i in indices
                                          if not i["index"].startswith(".")}}


def observed(bucket):
    """The observed accesses of a bucket, through the portal endpoint of R26, over the experiment stores."""
    from fastapi.testclient import TestClient
    from portal.api.app import create_app
    from portal.api.results import MemoryResults
    from tests.portal_support import SETTINGS, Keys, MemoryAudit
    keys = Keys()
    app = create_app(settings=SETTINGS, keys=keys, audit=MemoryAudit(), results=MemoryResults(),
                     new_graph=lambda: Graph(url=NEO4J_URL, password=PASSWORD),
                     new_facts=lambda: Facts(url=ELASTIC_URL, password=PASSWORD))
    r = TestClient(app).get("/api/entities/observed-access", params={"id": bucket, "window": "P30D", "limit": 200},
                            headers=keys.header("reader"))
    return r.json() if r.status_code == 200 else {"status": r.status_code, "detail": r.text[:300]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--only", nargs="+", choices=sorted(fetch.DATASETS))
    args = parser.parse_args(argv)
    names = [n for n in (args.only or fetch.DATASETS) if fetch.path_of(n).exists()]
    missing = sorted(set(args.only or fetch.DATASETS) - set(names))
    result = {"datasets": {}, "missing": missing}

    accepted, denied = [], []
    for name in names:
        start = time.perf_counter()
        a, d, counts = to_ecs.convert_file(fetch.path_of(name), name)
        counts["seconds"] = round(time.perf_counter() - start, 1)
        result["datasets"][name] = counts
        accepted += a
        denied += d

    # Event IDs repeat across datasets only by accident; the load keys facts by ID, so keep the first.
    seen, unique = set(), []
    for doc in accepted:
        if doc["event"]["id"] not in seen:
            seen.add(doc["event"]["id"])
            unique.append(doc)
    result["duplicate_event_ids"] = len(accepted) - len(unique)

    graph, skipped = source_dir(RUN / "source", unique, denied)
    result["graph_from_log"] = {"nodes": len(graph["nodes"]),
                                "by_type": {t: sum(1 for n in graph["nodes"] if n["type"] == t)
                                            for t in sorted({n["type"] for n in graph["nodes"]})},
                                "skipped_identities": len(skipped), "skipped_examples": skipped[:5]}
    ontology = ontology_copy(RUN / "ontology")

    before = project_counts()
    g, f = experiment_stores()
    g.cypher("MATCH (n) DETACH DELETE n")
    start = time.perf_counter()
    summary = context_load.load(RUN / "source", graph=g, facts=f, ontology=ontology)
    result["load_seconds"] = round(time.perf_counter() - start, 1)
    result["load"] = {k: summary[k] for k in ("neo4j", "elasticsearch", "pending", "defects", "storage",
                                              "consistent")}
    result["project_unchanged"] = project_counts() == before

    result["answer_key"] = {}
    for name in names:
        key = fetch.DATASETS[name].get("answer_key")
        if not key:
            continue
        seen_access = observed(key["bucket"])
        actors = {e["from"]: e["count"] for e in seen_access.get("edges", [])}
        result["answer_key"][name] = {**key, "found": key["actor"] in actors,
                                      "accesses_of_actor": actors.get(key["actor"], 0),
                                      "total_pairs": seen_access.get("total_pairs"),
                                      "total_accesses": seen_access.get("total_accesses"),
                                      "window": seen_access.get("window")}

    out = fetch.DATA / "result.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0 if result["project_unchanged"] and all(a["found"] for a in result["answer_key"].values()) else 1


if __name__ == "__main__":
    sys.exit(main())
