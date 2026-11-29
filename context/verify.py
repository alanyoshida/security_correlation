"""Check the graph loaded in Neo4j against the ontology.

The checks are the COGL graph verifier (cogl/verify.py); this module reads the
nodes and edges from Neo4j, read only, and runs it.

Usage: python3 -m context.verify [--ontology DIR] [--json]
"""
import argparse
import json
import sys

from cogl.verify import DEFECT_CLASSES, report, summary, verify  # noqa: F401  (re-exported for the project)

NODES_QUERY = "MATCH (n:Entity) RETURN n.id AS id, n.type AS type, properties(n) AS props"
EDGES_QUERY = ("MATCH (a:Entity)-[r]->(b:Entity) "
               "RETURN a.id AS from, type(r) AS relationship, b.id AS to, properties(r) AS props")


def read_graph(run):
    """(nodes, edges) read with `run(query) -> list of dict rows`. Read only."""
    nodes = []
    for row in run(NODES_QUERY):
        props = {k: v for k, v in (row["props"] or {}).items() if k not in ("id", "type")}
        nodes.append({"id": row["id"], "type": row["type"], "props": props})
    edges = [{"from": r["from"], "relationship": r["relationship"], "to": r["to"], "props": r["props"] or {}}
             for r in run(EDGES_QUERY)]
    return nodes, edges



def main(argv=None, run=None):
    from ontology import validate
    parser = argparse.ArgumentParser(prog="python3 -m context.verify", description=__doc__.splitlines()[0])
    parser.add_argument("--ontology", help="ontology directory (default: ontology/)")
    parser.add_argument("--json", action="store_true", help="print the defects as JSON")
    args = parser.parse_args(argv)
    m = validate.load_model(args.ontology)
    if run is None:
        from context.stores import Graph
        run = Graph().cypher
    defects = verify(m, *read_graph(run))
    if args.json:
        print(json.dumps({"summary": summary(defects),
                          "defects": [{"class": c, "element": e, "message": msg} for c, e, msg in defects]}, indent=1))
    else:
        print(report(defects))
    return 1 if defects else 0


if __name__ == "__main__":
    sys.exit(main())
