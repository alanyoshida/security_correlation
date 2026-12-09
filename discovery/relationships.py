"""Proposes links between entities that show up together in the documents of a source.

The candidates are pairs of entities of the same document: the adapter's and
those of pending mapping proposals. If the ontology already has a relationship
that accepts the types of the pair, the proposal is only the adapter rule; if
not, it is a new relationship.
"""
from collections import defaultdict

from context.adapt import get_path


def common_ancestor(model, observed):
    """The most specific common ancestor of a set of types."""
    observed = sorted(observed)
    common = set(model.ancestors(observed[0]))
    for t in observed[1:]:
        common &= set(model.ancestors(t))
    for t in model.ancestors(observed[0]):
        if t in common:
            return t
    return None


def accepts(model, observed, allowed):
    """Every observed type is accepted by the side (one of the allowed types, a descendant or a mixin)."""
    return all(model.accepts(allowed, t) for t in observed)


def source_entities(adapter, mappings):
    """[(local name, field, type, normalization, proposal)] in declaration order."""
    out = []
    for local, ent in ((adapter or {}).get("entities") or {}).items():
        out.append((local, ent["field"], ent["type"], ent["normalization"], None))
    for m in mappings:
        out.append((m["local_name"], m["field"], m["type"], {"value": m["value"], "key": m["key"]}, m["id"]))
    return out


def cardinality(pairs):
    by_origin, by_destination = defaultdict(set), defaultdict(set)
    for a, b in pairs:
        by_origin[a].add(b)
        by_destination[b].add(a)
    return {
        "targets_per_source": {"max": max(len(v) for v in by_origin.values()),
                               "mean": round(sum(len(v) for v in by_origin.values()) / len(by_origin), 2)},
        "sources_per_target": {"max": max(len(v) for v in by_destination.values()),
                               "mean": round(sum(len(v) for v in by_destination.values()) / len(by_destination), 2)},
    }


def label(c):
    many_origins = c["sources_per_target"]["max"] > 1
    many_destinations = c["targets_per_source"]["max"] > 1
    return {(False, False): "one_to_one", (True, False): "many_to_one",
            (False, True): "one_to_many", (True, True): "many_to_many"}[(many_origins, many_destinations)]


def relationship_usage(graph):
    """{relationship: {(from type, to type)}} of the definitive edges of the graph."""
    usage = {}
    for l in graph.cypher("MATCH (a:Entity)-[r]->(b:Entity) WHERE r.load_state IS NULL "
                          "RETURN DISTINCT type(r) AS relationship, a.type AS from, b.type AS to"):
        usage.setdefault(l["relationship"], set()).add((l["from"], l["to"]))
    return usage


def used_between(usage, rel, observed_from, observed_to):
    """The relationship already links some of the observed types, or has no edge yet."""
    pairs = usage.get(rel)
    return not pairs or any((a, b) in pairs for a in observed_from for b in observed_to)


def is_event_log(adapter):
    """A source whose facts have an actor (who did what to which entity) is a log of events. Its entity pairs
    are already in each fact, in Elasticsearch: discovery does not propose them as graph edges, so the
    volume of the log never reaches the graph (openspec/changes/data-access-logs)."""
    return bool(((adapter or {}).get("fact") or {}).get("actor"))


def candidates(source, adapter, mappings, docs, index, model, thresholds, usage=None):
    """Entity pairs with support, direction, observed types and the existing relationship, if any.

    An existing relationship is only chosen if its sides accept the observed types and
    the graph already uses it between those types (or does not use it yet). Type
    compatibility alone is not enough: ACCESSES (`Identity -> Resource`) would accept
    "identity -> the compute that uses it", which is something else."""
    usage = usage or {}
    entities = source_entities(adapter, mappings)
    covered = {frozenset((r["from"], r["to"])) for r in (adapter or {}).get("relationships") or []}
    resolved = []
    for doc in docs:
        r = {}
        for local, field, type_, norm, _ in entities:
            raw = get_path(doc, field)
            if raw is None or isinstance(raw, (dict, list)):
                continue
            ids = index.candidates(raw, norm["value"], norm["key"], type_)
            if len(ids) == 1:
                r[local] = ids[0]
        resolved.append(r)

    out, discarded = [], []
    for i, (la, ca, _, _, pa) in enumerate(entities):
        for lb, cb, _, _, pb in entities[i + 1:]:
            if frozenset((la, lb)) in covered:
                continue
            pairs = [(r[la], r[lb]) for r in resolved if la in r and lb in r]
            if len(pairs) < thresholds["min_support"]:
                discarded.append({"source": source, "pair": [ca, cb], "reason": "support", "support": len(pairs)})
                continue
            c = cardinality(pairs)
            # Direction from the cardinality: from many to one. Tie: declaration order.
            if label(c) == "one_to_many":
                (la, ca, pa), (lb, cb, pb) = (lb, cb, pb), (la, ca, pa)
                pairs = [(b, a) for a, b in pairs]
                c = cardinality(pairs)
            distinct = sorted(set(pairs))
            observed_from = sorted({index.nodes[a]["type"] for a, _ in distinct})
            observed_to = sorted({index.nodes[b]["type"] for _, b in distinct})
            existing = None
            for rel in model.graph_relationships():
                if (accepts(model, observed_from, rel.sources) and accepts(model, observed_to, rel.targets)
                        and used_between(usage, rel.name, observed_from, observed_to)):
                    existing = (rel.name, False)
                    break
                if (accepts(model, observed_to, rel.sources) and accepts(model, observed_from, rel.targets)
                        and used_between(usage, rel.name, observed_to, observed_from)):
                    existing = (rel.name, True)
                    break
            if existing and existing[1]:
                (la, ca, pa), (lb, cb, pb) = (lb, cb, pb), (la, ca, pa)
                distinct = sorted((b, a) for a, b in distinct)
                observed_from, observed_to = observed_to, observed_from
                c = cardinality(distinct)
            out.append({
                "source": source, "from": {"local": la, "field": ca, "proposal": pa},
                "to": {"local": lb, "field": cb, "proposal": pb},
                "support": len(pairs), "pairs": distinct,
                "observed_types": {"from": observed_from, "to": observed_to},
                "from_type": common_ancestor(model, observed_from), "to_type": common_ancestor(model, observed_to),
                "cardinality": {**c, "label": label(c)},
                "existing_relationship": existing[0] if existing else None,
            })
    return out, discarded


def overlap(graph, rel, pairs):
    """How many of the pairs already have the edge in the graph, and from which sources."""
    if not pairs:
        return {"existing": 0, "sources": []}
    rows = graph.cypher(
        f"UNWIND $pairs AS p MATCH (a:Entity {{id: p[0]}})-[r:`{rel}`]->(b:Entity {{id: p[1]}}) "
        "WHERE r.load_state IS NULL RETURN count(DISTINCT p) AS n, collect(DISTINCT r.source) AS sources",
        pairs=[list(p) for p in pairs])
    return {"existing": rows[0]["n"], "sources": sorted(s for s in rows[0]["sources"] if s)}
