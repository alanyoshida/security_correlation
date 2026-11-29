"""Proposes links between entities that show up together in the documents of a source.

The candidates are pairs of entities of the same document: the adapter's and
those of pending mapping proposals. If the ontology already has a relationship
that accepts the types of the pair, the proposal is only the adapter rule; if
not, it is a new relationship.
"""
from collections import defaultdict

from context.adapt import get_path
from ontology import validate


def common_ancestor(types, observed):
    """The most specific common ancestor of a set of types."""
    observed = sorted(observed)
    common = set(validate.ancestors(types, observed[0]))
    for t in observed[1:]:
        common &= set(validate.ancestors(types, t))
    for t in validate.ancestors(types, observed[0]):
        if t in common:
            return t
    return None


def accepts(types, observed, allowed):
    """Every observed type is one of the allowed ones or descends from one of them."""
    return all(any(p in validate.ancestors(types, t) for p in allowed) for t in observed)


def source_entities(adapter, mappings):
    """[(local name, field, type, normalization, proposal)] in declaration order."""
    out = []
    for local, ent in ((adapter or {}).get("entidades") or {}).items():
        out.append((local, ent["campo"], ent["tipo"], ent["normalizacao"], None))
    for m in mappings:
        out.append((m["local"], m["campo"], m["tipo"], {"valor": m["valor"], "chave": m["chave"]}, m["id"]))
    return out


def cardinality(pairs):
    by_origin, by_destination = defaultdict(set), defaultdict(set)
    for a, b in pairs:
        by_origin[a].add(b)
        by_destination[b].add(a)
    return {
        "destinos_por_origem": {"max": max(len(v) for v in by_origin.values()),
                                "media": round(sum(len(v) for v in by_origin.values()) / len(by_origin), 2)},
        "origens_por_destino": {"max": max(len(v) for v in by_destination.values()),
                                "media": round(sum(len(v) for v in by_destination.values()) / len(by_destination), 2)},
    }


def label(c):
    many_origins = c["origens_por_destino"]["max"] > 1
    many_destinations = c["destinos_por_origem"]["max"] > 1
    return {(False, False): "um_para_um", (True, False): "muitos_para_um",
            (False, True): "um_para_muitos", (True, True): "muitos_para_muitos"}[(many_origins, many_destinations)]


def relationship_usage(graph):
    """{relationship: {(from type, to type)}} of the definitive edges of the graph."""
    usage = {}
    for l in graph.cypher("MATCH (a:Entidade)-[r]->(b:Entidade) WHERE r.estado IS NULL "
                          "RETURN DISTINCT type(r) AS rel, a.tipo AS de, b.tipo AS para"):
        usage.setdefault(l["rel"], set()).add((l["de"], l["para"]))
    return usage


def used_between(usage, rel, observed_from, observed_to):
    """The relationship already links some of the observed types, or has no edge yet."""
    pairs = usage.get(rel)
    return not pairs or any((a, b) in pairs for a in observed_from for b in observed_to)


def candidates(source, adapter, mappings, docs, index, onto, thresholds, usage=None):
    """Entity pairs with support, direction, observed types and the existing relationship, if any.

    An existing relationship is only chosen if its sides accept the observed types and
    the graph already uses it between those types (or does not use it yet). Type
    compatibility alone is not enough: ACESSA (`Identidade -> Recurso`) would accept
    "identity -> the compute that uses it", which is something else."""
    usage = usage or {}
    types = onto["tipos"]
    entities = source_entities(adapter, mappings)
    covered = {frozenset((r["de"], r["para"])) for r in (adapter or {}).get("relacoes") or []}
    resolved = []
    for doc in docs:
        r = {}
        for local, field, type_, norm, _ in entities:
            raw = get_path(doc, field)
            if raw is None or isinstance(raw, (dict, list)):
                continue
            ids = index.candidates(raw, norm["valor"], norm["chave"], type_)
            if len(ids) == 1:
                r[local] = ids[0]
        resolved.append(r)

    out, discarded = [], []
    for i, (la, ca, _, _, pa) in enumerate(entities):
        for lb, cb, _, _, pb in entities[i + 1:]:
            if frozenset((la, lb)) in covered:
                continue
            pairs = [(r[la], r[lb]) for r in resolved if la in r and lb in r]
            if len(pairs) < thresholds["suporte_min"]:
                discarded.append({"fonte": source, "par": [ca, cb], "motivo": "suporte", "suporte": len(pairs)})
                continue
            c = cardinality(pairs)
            # Direction from the cardinality: from many to one. Tie: declaration order.
            if label(c) == "um_para_muitos":
                (la, ca, pa), (lb, cb, pb) = (lb, cb, pb), (la, ca, pa)
                pairs = [(b, a) for a, b in pairs]
                c = cardinality(pairs)
            distinct = sorted(set(pairs))
            observed_from = sorted({index.nodes[a]["tipo"] for a, _ in distinct})
            observed_to = sorted({index.nodes[b]["tipo"] for _, b in distinct})
            existing = None
            for rel in onto["relacoes"]:
                if rel.get("armazenamento") == "fatos":
                    continue
                if (accepts(types, observed_from, rel["de"]) and accepts(types, observed_to, rel["para"])
                        and used_between(usage, rel["nome"], observed_from, observed_to)):
                    existing = (rel["nome"], False)
                    break
                if (accepts(types, observed_to, rel["de"]) and accepts(types, observed_from, rel["para"])
                        and used_between(usage, rel["nome"], observed_to, observed_from)):
                    existing = (rel["nome"], True)
                    break
            if existing and existing[1]:
                (la, ca, pa), (lb, cb, pb) = (lb, cb, pb), (la, ca, pa)
                distinct = sorted((b, a) for a, b in distinct)
                observed_from, observed_to = observed_to, observed_from
                c = cardinality(distinct)
            out.append({
                "fonte": source, "de": {"local": la, "campo": ca, "proposta": pa},
                "para": {"local": lb, "campo": cb, "proposta": pb},
                "suporte": len(pairs), "pares": distinct,
                "tipos_observados": {"de": observed_from, "para": observed_to},
                "tipo_de": common_ancestor(types, observed_from), "tipo_para": common_ancestor(types, observed_to),
                "cardinalidade": {**c, "rotulo": label(c)},
                "relacao_existente": existing[0] if existing else None,
            })
    return out, discarded


def overlap(graph, rel, pairs):
    """How many of the pairs already have the edge in the graph, and from which sources."""
    if not pairs:
        return {"existentes": 0, "fontes": []}
    rows = graph.cypher(
        f"UNWIND $pares AS p MATCH (a:Entidade {{id: p[0]}})-[r:`{rel}`]->(b:Entidade {{id: p[1]}}) "
        "WHERE r.estado IS NULL RETURN count(DISTINCT p) AS n, collect(DISTINCT r.fonte) AS fontes",
        pares=[list(p) for p in pairs])
    return {"existentes": rows[0]["n"], "fontes": sorted(f for f in rows[0]["fontes"] if f)}
