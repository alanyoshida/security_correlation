"""Checks the split between the stores: the graph keeps structure, the facts store keeps events.

Neo4j holds entities and relationships that change little; Elasticsearch holds the logs and the facts, which are
many and keep arriving (openspec/changes/storage-split-check). This check is read only. It counts the nodes per
type, the edges per relationship and the documents per facts index, and warns when the graph looks like it grows
with the volume of events instead of the number of entities:

- a relationship whose edges, divided by the larger of its distinct source nodes and its distinct target nodes,
  go over a limit (default 20): many edges repeated between the same few nodes, which is the shape of one edge
  per event. A hub (one node with edges to many distinct nodes, like the Internet node and EXPOSES) stays near
  1 and does not warn (openspec/changes/storage-check-hubs);
- ExternalEndpoint nodes, born from the network flows, over a fraction of the graph (default 0.25).

The full load puts the result in its summary; a warning does not undo the load. This command exits with 1 when
there is a warning, which is how the CI keeps the synthetic scenario inside the limits.

Usage: python3 -m context.storage_check [--ontology DIR] [--json] [--max-average N] [--max-external F]
"""
import argparse
import json
import sys

MAX_AVERAGE = 20
MAX_EXTERNAL = 0.25
EXTERNAL = "ExternalEndpoint"

NODES_QUERY = "MATCH (n:Entity) RETURN n.type AS type, count(n) AS nodes"
DEGREE_QUERY = ("MATCH (a:Entity)-[r]->(:Entity) WITH type(r) AS relationship, a, count(r) AS c "
                "RETURN relationship, count(a) AS sources, sum(c) AS edges, max(c) AS max")
TARGETS_QUERY = "MATCH (:Entity)-[r]->(b:Entity) RETURN type(r) AS relationship, count(DISTINCT b) AS targets"


def fact_indices(model):
    """The facts indices declared by the ontology."""
    return sorted({model.index_of(name) for name in model.types if model.is_fact(name) and model.index_of(name)})


def evaluate(nodes_by_type, degrees, facts, max_average=MAX_AVERAGE, max_external=MAX_EXTERNAL):
    """Counts and warnings from the measured numbers.

    nodes_by_type: {type: nodes}; degrees: [{relationship, sources, targets, edges, max}]; facts: {index: documents}.
    The warning goes by the ratio edges / max(sources, targets); the average per source and the max are shown only."""
    total = sum(nodes_by_type.values())
    relationships = []
    warnings = []
    for d in sorted(degrees, key=lambda d: (-d["edges"], d["relationship"])):
        targets = d.get("targets", 0)
        nodes = max(d["sources"], targets)
        average = round(d["edges"] / d["sources"], 2) if d["sources"] else 0
        ratio = round(d["edges"] / nodes, 2) if nodes else 0
        relationships.append({"relationship": d["relationship"], "edges": d["edges"], "sources": d["sources"],
                              "targets": targets, "ratio": ratio, "average": average, "max": d["max"]})
        if ratio > max_average:
            warnings.append({"kind": "edges_per_node", "relationship": d["relationship"], "ratio": ratio,
                             "sources": d["sources"], "targets": targets, "limit": max_average,
                             "message": f"{d['relationship']}: {d['edges']} edges between {d['sources']} source "
                                        f"and {targets} target nodes ({ratio} per node), over the limit of "
                                        f"{max_average}: it looks like it grows with events, not with entities"})
    external = nodes_by_type.get(EXTERNAL, 0)
    fraction = round(external / total, 4) if total else 0
    if fraction > max_external:
        warnings.append({"kind": "external_endpoints", "nodes": external, "total": total, "fraction": fraction,
                         "limit": max_external,
                         "message": f"{EXTERNAL}: {external} of {total} nodes ({fraction:.1%}), over the limit of "
                                    f"{max_external:.0%}: the flows are filling the graph with destinations"})
    return {
        "graph": {"nodes": total, "edges": sum(r["edges"] for r in relationships),
                  "nodes_by_type": dict(sorted(nodes_by_type.items(), key=lambda kv: (-kv[1], kv[0]))),
                  "relationships": relationships},
        "facts": dict(sorted(facts.items())),
        "external_endpoints": {"nodes": external, "fraction": fraction},
        "limits": {"max_average": max_average, "max_external": max_external},
        "warnings": warnings,
    }


def measure(graph, facts, model):
    """(nodes_by_type, degrees, facts) read from the stores. Read only."""
    nodes = {r["type"]: r["nodes"] for r in graph.cypher(NODES_QUERY)}
    targets = {r["relationship"]: r["targets"] for r in graph.cypher(TARGETS_QUERY)}
    degrees = [{**d, "targets": targets.get(d["relationship"], 0)} for d in graph.cypher(DEGREE_QUERY)]
    counts = {i: facts.call("GET", f"{i}/_count?ignore_unavailable=true").get("count", 0)
              for i in fact_indices(model)}
    return nodes, degrees, counts


def check(graph, facts, model, max_average=MAX_AVERAGE, max_external=MAX_EXTERNAL):
    return evaluate(*measure(graph, facts, model), max_average=max_average, max_external=max_external)


def report(result):
    g = result["graph"]
    lines = [f"Graph (Neo4j): {g['nodes']} nodes, {g['edges']} edges",
             "  edges per relationship (edges, sources, targets, per node, average per source, max):"]
    lines += [f"    {r['relationship']}: {r['edges']}, {r['sources']}, {r['targets']}, {r['ratio']}, "
              f"{r['average']}, {r['max']}"
              for r in g["relationships"]]
    lines.append("  nodes per type: " + ", ".join(f"{t} {n}" for t, n in g["nodes_by_type"].items()))
    lines.append("Facts (Elasticsearch): " + ", ".join(f"{i} {n}" for i, n in result["facts"].items()))
    e = result["external_endpoints"]
    lines.append(f"{EXTERNAL}: {e['nodes']} ({e['fraction']:.1%} of the nodes)")
    if result["warnings"]:
        lines.append(f"{len(result['warnings'])} warning(s):")
        lines += [f"  - {w['message']}" for w in result["warnings"]]
    else:
        lines.append("No warnings: the graph grows with entities, not with events.")
    return "\n".join(lines)


def main(argv=None, graph=None, facts=None):
    from ontology import validate
    parser = argparse.ArgumentParser(prog="python3 -m context.storage_check", description=__doc__.splitlines()[0])
    parser.add_argument("--ontology", help="ontology directory (default: ontology/)")
    parser.add_argument("--json", action="store_true", help="print the result as JSON")
    parser.add_argument("--max-average", type=float, default=MAX_AVERAGE,
                        help=f"edges per node of a relationship: edges / max(distinct sources, distinct targets) "
                             f"(default {MAX_AVERAGE})")
    parser.add_argument("--max-external", type=float, default=MAX_EXTERNAL,
                        help=f"fraction of the nodes that may be {EXTERNAL} (default {MAX_EXTERNAL})")
    args = parser.parse_args(argv)
    model = validate.load_model(args.ontology)
    if graph is None or facts is None:
        from context.stores import Facts, Graph
        graph, facts = graph or Graph(), facts or Facts()
    result = check(graph, facts, model, args.max_average, args.max_external)
    print(json.dumps(result, ensure_ascii=False, indent=1) if args.json else report(result))
    return 1 if result["warnings"] else 0


if __name__ == "__main__":
    sys.exit(main())
