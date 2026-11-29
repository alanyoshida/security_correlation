"""Check the nodes and edges of the graph against the ontology.

Nothing here is specific to one type or relationship: the checks read the
declarations of the ontology (attributes, enums, rules, unique_keys,
required_from, single_source). The defect classes keep the codes D01-D18 of
the experiment in experiments/semantic-standards/PROTOCOLO.md, so the coverage
can be compared.

Input format, the same the synthetic generator writes:
  node: {"id": ..., "type": ..., "props": {...}}
  edge: {"from": node id, "relationship": ..., "to": node id, "props": {...}}

Usage: python3 -m context.verify [--ontology DIR] [--json]
"""
import argparse
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone

DEFECT_CLASSES = {
    "D01": "node of a type the ontology does not declare",
    "D02": "node of an abstract type or of a mixin",
    "D03": "edge from a type the relationship does not accept",
    "D04": "edge to a type the relationship does not accept",
    "D05": "edge of a relationship the ontology does not declare",
    "D06": "edge without source",
    "D07": "edge without since",
    "D08": "edge that ends before it starts",
    "D09": "value of the wrong kind (for example a date that is not a date)",
    "D10": "edge to or from a node that does not exist",
    "D11": "node or edge without a required property",
    "D12": "nodes that repeat a unique key",
    "D13": "conditional rule not met",
    "D14": "number outside the declared minimum or maximum",
    "D15": "facts relationship stored as a graph edge",
    "D16": "value not in the declared list",
    "D17": "node without a relationship it must have",
    "D18": "target linked to two sources at the same time",
}
FOREVER = datetime.max.replace(tzinfo=timezone.utc)


def parse_datetime(value):
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _kind_ok(range_, value, enums):
    if range_ in enums:
        return True  # list membership is checked apart (D16)
    if range_ in (None, "string"):
        return isinstance(value, str)
    if range_ == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if range_ == "float":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if range_ == "boolean":
        return isinstance(value, bool)
    if range_ == "datetime":
        return parse_datetime(value) is not None
    return True


def _values(value, spec):
    return value if spec.get("multivalued") and isinstance(value, list) else [value]


def check_properties(element, props, attributes, enums, required_class="D11"):
    """Defects of the declared properties of one node or edge."""
    found = []
    for name, spec in attributes.items():
        value = props.get(name)
        if value is None:
            if spec.get("required"):
                code = {"source": "D06", "since": "D07"}.get(name, required_class) if element.startswith("edge") else required_class
                found.append((code, element, f"{name}: missing"))
            continue
        range_ = spec.get("range")
        for item in _values(value, spec):
            if not _kind_ok(range_, item, enums):
                found.append(("D09", element, f"{name}: {item!r} is not {range_ or 'string'}"))
            elif range_ in enums and item not in enums[range_]:
                found.append(("D16", element, f"{name}: {item!r} is not in {range_}"))
            elif isinstance(item, (int, float)) and not isinstance(item, bool):
                if "minimum_value" in spec and item < spec["minimum_value"]:
                    found.append(("D14", element, f"{name}: {item} is below {spec['minimum_value']}"))
                if "maximum_value" in spec and item > spec["maximum_value"]:
                    found.append(("D14", element, f"{name}: {item} is above {spec['maximum_value']}"))
    return found


def _condition_holds(condition, value, enums):
    if "required" in condition and (value is not None) != condition["required"]:
        return False
    if "equals_string" in condition and value != condition["equals_string"]:
        return False
    if "equals_number" in condition and value != condition["equals_number"]:
        return False
    number = isinstance(value, (int, float)) and not isinstance(value, bool)
    if "minimum_value" in condition and not (number and value >= condition["minimum_value"]):
        return False
    if "maximum_value" in condition and not (number and value <= condition["maximum_value"]):
        return False
    if "range" in condition:
        range_ = condition["range"]
        if value is None or not _kind_ok(range_, value, enums) or (range_ in enums and value not in enums[range_]):
            return False
    return True


def check_rules(element, props, rules, enums):
    found = []
    for rule in rules:
        pre = rule["preconditions"]["slot_conditions"]
        if all(_condition_holds(c, props.get(p), enums) for p, c in pre.items()):
            post = rule["postconditions"]["slot_conditions"]
            if not all(_condition_holds(c, props.get(p), enums) for p, c in post.items()):
                found.append(("D13", element, f"rule not met: {rule['description']}"))
    return found


def _period(edge):
    start = parse_datetime(edge["props"].get("since"))
    end = parse_datetime(edge["props"].get("until")) if edge["props"].get("until") is not None else FOREVER
    return start, end


def _current(edge, now):
    until = edge["props"].get("until")
    return until is None or (parse_datetime(until) or FOREVER) > now


def verify(model, nodes, edges, now=None):
    """List of defects (class, element, message) for the graph, in a stable order."""
    now = now or datetime.now(timezone.utc)
    enums = model.enums
    found = []
    by_id = {}
    for node in nodes:
        by_id[node["id"]] = node
        element = f"node {node['id']}"
        type_ = model.types.get(node.get("type"))
        if type_ is None:
            found.append(("D01", element, f"type {node.get('type')!r} is not declared"))
            continue
        if type_.abstract or type_.mixin:
            found.append(("D02", element, f"type {type_.name} is {'a mixin' if type_.mixin else 'abstract'}"))
        props = node.get("props") or {}
        found += check_properties(element, props, type_.attributes, enums)
        found += check_rules(element, props, type_.rules, enums)

    edge_attributes = model.edge_attributes
    for position, edge in enumerate(edges):
        rel_name = edge.get("relationship")
        element = f"edge {edge.get('from')} -{rel_name}-> {edge.get('to')}"
        rel = model.relationships.get(rel_name)
        if rel is None:
            found.append(("D05", element, f"relationship {rel_name!r} is not declared"))
            continue
        if rel.storage == "facts":
            found.append(("D15", element, f"{rel_name} is kept in the fact documents, not in the graph"))
        for side, end, code in (("from", rel.sources, "D03"), ("to", rel.targets, "D04")):
            node = by_id.get(edge.get(side))
            if node is None:
                found.append(("D10", element, f"{side}: node {edge.get(side)!r} does not exist"))
            elif node.get("type") in model.types and not model.accepts(end, node["type"]):
                found.append((code, element, f"{side}: {node['type']} is not accepted (accepted: {', '.join(end)})"))
        props = edge.get("props") or {}
        found += check_properties(element, props, {**edge_attributes, **rel.attributes}, enums)
        start, end_ = parse_datetime(props.get("since")), parse_datetime(props.get("until"))
        if start and end_ and end_ < start:
            found.append(("D08", element, f"until {props['until']} is before since {props['since']}"))
        found += check_rules(element, props, list(model.edge_rules) + list(rel.rules), enums)

    found += _unique_keys(model, nodes)
    found += _required_relationships(model, nodes, edges, now)
    found += _single_sources(model, edges)
    return sorted(set(found))


def _unique_keys(model, nodes):
    found, groups = [], defaultdict(list)
    for node in nodes:
        type_ = model.types.get(node.get("type"))
        if type_ is None:
            continue
        for key_name, props in type_.unique_keys.items():
            values = tuple((node.get("props") or {}).get(p) for p in props)
            if None not in values:
                groups[(key_name, values)].append(node["id"])
    for (key_name, values), ids in groups.items():
        if len(ids) > 1:
            for id_ in ids:
                found.append(("D12", f"node {id_}", f"{key_name} {list(values)} repeats in {', '.join(sorted(ids))}"))
    return found


def _required_relationships(model, nodes, edges, now):
    found = []
    have = {(e.get("from"), e.get("relationship")) for e in edges if _current(e, now)}
    for rel in model.relationships.values():
        if not rel.required_from:
            continue
        for node in nodes:
            if node.get("type") in model.types and model.accepts(rel.required_from, node["type"]) \
                    and (node["id"], rel.name) not in have:
                found.append(("D17", f"node {node['id']}", f"no current {rel.name} edge"))
    return found


def _single_sources(model, edges):
    found = []
    single = {r.name for r in model.relationships.values() if r.single_source}
    by_target = defaultdict(list)
    for edge in edges:
        if edge.get("relationship") in single:
            by_target[(edge["relationship"], edge.get("to"))].append(edge)
    for (rel, target), group in by_target.items():
        for i, a in enumerate(group):
            for b in group[i + 1:]:
                if a.get("from") == b.get("from"):
                    continue
                (a0, a1), (b0, b1) = _period(a), _period(b)
                if a0 and b0 and a0 < b1 and b0 < a1:
                    found.append(("D18", f"node {target}",
                                  f"{rel} from {a['from']} and {b['from']} at the same time"))
    return found


def summary(defects):
    """{class: count}, only classes with defects."""
    return dict(sorted(Counter(code for code, _, _ in defects).items()))


# --- reading the graph from Neo4j ------------------------------------------------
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


def report(defects):
    lines = []
    counts = summary(defects)
    if not counts:
        return "no defects"
    lines.append(f"{len(defects)} defect(s)")
    for code, count in counts.items():
        lines.append(f"  {code} {DEFECT_CLASSES[code]}: {count}")
    lines.append("")
    lines += [f"{code} {element}: {message}" for code, element, message in defects]
    return "\n".join(lines)


def main(argv=None, run=None):
    from ontology import model as ontology_model
    parser = argparse.ArgumentParser(prog="python3 -m context.verify", description=__doc__.splitlines()[0])
    parser.add_argument("--ontology", help="ontology directory (default: ontology/)")
    parser.add_argument("--json", action="store_true", help="print the defects as JSON")
    args = parser.parse_args(argv)
    m = ontology_model.load(args.ontology)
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
