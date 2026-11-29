"""Export the graph loaded in Neo4j to the JSON file `cogl verify` reads. Read only.

Usage: python3 -m context.export_graph --out graph.json
"""
import argparse
import json
import sys

from context.verify import read_graph


def export(run, path):
    """Writes {"nodes", "edges"} read with `run(query)` to path; returns the counts."""
    nodes, edges = read_graph(run)
    with open(path, "w", encoding="utf-8") as out:
        json.dump({"nodes": nodes, "edges": edges}, out, ensure_ascii=False, indent=1, sort_keys=True, default=str)
    return len(nodes), len(edges)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python3 -m context.export_graph", description=__doc__.splitlines()[0])
    parser.add_argument("--out", required=True, help="JSON file to write")
    args = parser.parse_args(argv)
    from context.stores import Graph
    n_nodes, n_edges = export(Graph().cypher, args.out)
    print(f"{n_nodes} nodes and {n_edges} edges written to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
