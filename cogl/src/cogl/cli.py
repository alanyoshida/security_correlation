"""The `cogl` command line.

  cogl validate <folder> [--lint] [--strict]
      Checks ontology.yaml, adapters/*.yaml and patterns/*.yaml of an ontology folder.
  cogl verify --ontology <folder> --graph <graph.json> [--json]
      Checks a graph exported to JSON against the ontology.
  cogl compare --ontology <A> --ontology <B> --graph <graph.json> [--json]
      Checks the same graph against two versions of the ontology and lists the
      defects found by only one of them.

The graph file is {"nodes": [{"id", "type", "props"}], "edges": [{"from",
"relationship", "to", "props"}]}.
"""
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

from cogl import checks, language, model as ontology_model, verify as graph_verify


class GraphFileError(ValueError):
    """The graph file is not in the expected format."""


def read_graph_file(path):
    """(nodes, edges) from a graph JSON file. Raises GraphFileError."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise GraphFileError(f"{path}: cannot read the graph: {error}") from error
    if not isinstance(data, dict):
        raise GraphFileError(f"{path}: expected an object with 'nodes' and 'edges'")
    missing = [key for key in ("nodes", "edges") if not isinstance(data.get(key), list)]
    if missing:
        raise GraphFileError(f"{path}: missing list(s): {', '.join(missing)}")
    for i, node in enumerate(data["nodes"]):
        if not isinstance(node, dict) or "id" not in node or "type" not in node:
            raise GraphFileError(f"{path}: nodes[{i}]: each node needs 'id' and 'type'")
        node.setdefault("props", {})
    for i, edge in enumerate(data["edges"]):
        if not isinstance(edge, dict) or not all(k in edge for k in ("from", "relationship", "to")):
            raise GraphFileError(f"{path}: edges[{i}]: each edge needs 'from', 'relationship' and 'to'")
        edge.setdefault("props", {})
    return data["nodes"], data["edges"]


def load_model(folder):
    """The resolved ontology of a folder, or exits with its errors."""
    try:
        return ontology_model.load(folder)
    except language.LanguageError as error:
        print("\n".join(error.errors), file=sys.stderr)
        sys.exit(1)


# --- validate ------------------------------------------------------------------------
def run_validate(args):
    folder = Path(args.folder)
    if not (folder / "ontology.yaml").exists():
        print(f"{folder}: no ontology.yaml in this folder", file=sys.stderr)
        return 2
    model, patterns, adapters, errors = checks.validate_folder(folder)
    warnings = []
    if args.lint or args.strict:
        from cogl import lint
        warnings = lint.lint_folder(folder)
    for line in errors:
        print(f"error: {line}")
    for line in warnings:
        print(f"warning: {line}")
    if errors or (args.strict and warnings):
        return 1
    print(f"ok: {len(model.types)} types, {len(model.relationships)} relationships, "
          f"{len(patterns)} pattern(s), {len(adapters)} adapter(s)"
          + (f", {len(warnings)} warning(s)" if warnings else ""))
    return 0


# --- verify --------------------------------------------------------------------------
def run_verify(args):
    model = load_model(args.ontology)
    try:
        nodes, edges = read_graph_file(args.graph)
    except GraphFileError as error:
        print(error, file=sys.stderr)
        return 2
    defects = graph_verify.verify(model, nodes, edges)
    if args.json:
        print(json.dumps({"summary": graph_verify.summary(defects),
                          "defects": [{"class": c, "element": e, "message": m} for c, e, m in defects]}, indent=1))
    else:
        print(graph_verify.report(defects))
    return 1 if defects else 0


# --- compare -------------------------------------------------------------------------
def compare(model_a, model_b, nodes, edges):
    """{"only_a": [...], "only_b": [...], "both": n}: defects found by only one version."""
    a = set(graph_verify.verify(model_a, nodes, edges))
    b = set(graph_verify.verify(model_b, nodes, edges))
    return {"only_a": sorted(a - b), "only_b": sorted(b - a), "both": len(a & b)}


def compare_report(result, name_a, name_b):
    if not result["only_a"] and not result["only_b"]:
        return f"no difference in defects ({result['both']} found by both)"
    lines = [f"{result['both']} defect(s) found by both versions"]
    for key, name in (("only_a", name_a), ("only_b", name_b)):
        by_class = defaultdict(list)
        for code, element, message in result[key]:
            by_class[code].append(f"    {element}: {message}")
        lines.append(f"only with {name}: {len(result[key])}")
        for code in sorted(by_class):
            lines.append(f"  {code} {graph_verify.DEFECT_CLASSES[code]}: {len(by_class[code])}")
            lines += by_class[code]
    return "\n".join(lines)


def run_compare(args):
    if len(args.ontology) != 2:
        print("compare needs --ontology twice: the version before and the version after", file=sys.stderr)
        return 2
    first, second = args.ontology
    model_a, model_b = load_model(first), load_model(second)
    try:
        nodes, edges = read_graph_file(args.graph)
    except GraphFileError as error:
        print(error, file=sys.stderr)
        return 2
    result = compare(model_a, model_b, nodes, edges)
    if args.json:
        as_dicts = {k: [{"class": c, "element": e, "message": m} for c, e, m in result[k]] for k in ("only_a", "only_b")}
        print(json.dumps({**as_dicts, "both": result["both"]}, indent=1))
    else:
        print(compare_report(result, first, second))
    return 1 if result["only_a"] or result["only_b"] else 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="cogl", description="COGL (Context Ontology Graph Language) tools.")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("validate", help="check an ontology folder (ontology.yaml, adapters/, patterns/)")
    p.add_argument("folder")
    p.add_argument("--lint", action="store_true", help="also report style warnings")
    p.add_argument("--strict", action="store_true", help="style warnings are errors too")
    p.set_defaults(run=run_validate)
    p = sub.add_parser("verify", help="check a graph JSON file against the ontology")
    p.add_argument("--ontology", required=True, help="ontology folder")
    p.add_argument("--graph", required=True, help="graph JSON file")
    p.add_argument("--json", action="store_true", help="print the defects as JSON")
    p.set_defaults(run=run_verify)
    p = sub.add_parser("compare", help="defects of one graph under two versions of the ontology")
    p.add_argument("--ontology", action="append", required=True, help="ontology folder; give it twice")
    p.add_argument("--graph", required=True, help="graph JSON file")
    p.add_argument("--json", action="store_true", help="print the result as JSON")
    p.set_defaults(run=run_compare)
    args = parser.parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
