"""Applies a declarative adapter (ontology/adapters/*.yaml) to raw documents.

There is no per-source code: the adapter says which field carries each entity,
with which normalization, how to build the canonical fact and which entity
pairs become edges.
"""
from ontology import normalizations, validate


def get_path(doc, path):
    """Value of a field by dotted path ("asset.cloud.instance_id"), or None."""
    if path in doc:
        return doc[path]
    current = doc
    for part in path.split("."):
        if not isinstance(current, dict) or part not in current:
            return None
        current = current[part]
    return current


def set_path(doc, path, value):
    parts = path.split(".")
    for part in parts[:-1]:
        doc = doc.setdefault(part, {})
    doc[parts[-1]] = value


class EntityIndex:
    """Graph entities indexed by each key function of the closed list."""

    def __init__(self, nodes, types):
        self.types = types
        self.nodes = {n["id"]: n for n in nodes}
        self.lineage = {n["id"]: set(validate.ancestors(types, n["tipo"])) for n in nodes if n["tipo"] in types}
        self.by_key = {c: {} for c in normalizations.KEY}
        for n in nodes:
            for name, function in normalizations.KEY.items():
                key = function(n)
                if key:
                    self.by_key[name].setdefault(key, set()).add(n["id"])

    @classmethod
    def from_file(cls, nodes, types):
        """From nodes in the grafo.json format (`{id, tipo, props}`)."""
        return cls([{"id": n["id"], "tipo": n["tipo"], "nome": (n.get("props") or {}).get("nome")}
                    for n in nodes], types)

    @classmethod
    def from_graph(cls, graph, types):
        rows = graph.cypher("MATCH (n:Entidade) RETURN n.id AS id, n.tipo AS tipo, n.nome AS nome")
        return cls(rows, types)

    def candidates(self, raw, value, key, type_=None):
        """IDs of the entities whose key(entity) equals value(raw), of the type or its subtypes."""
        v = normalizations.apply_value(value, raw)
        if v is None:
            return []
        ids = self.by_key[key].get(v, ())
        if type_:
            ids = [i for i in ids if type_ in self.lineage.get(i, ())]
        return sorted(ids)


def resolve_entities(ad, doc, index):
    """{local name: id} of the entities that match exactly one entity, and the failures."""
    resolved, failures = {}, []
    for local, ent in (ad.get("entidades") or {}).items():
        raw = get_path(doc, ent["campo"])
        if raw is None or isinstance(raw, (dict, list)):
            continue
        norm = ent["normalizacao"]
        ids = index.candidates(raw, norm["valor"], norm["chave"], ent["tipo"])
        if len(ids) == 1:
            resolved[local] = ids[0]
        else:
            failures.append((ent["campo"], "ambiguo" if ids else "sem_correspondencia", str(raw)))
    return resolved, failures


def build_fact(ad, doc, resolved, index):
    fact = ad["fato"]
    out = {}
    for destination, origin in (fact.get("campos") or {}).items():
        if isinstance(origin, dict):
            raw = get_path(doc, origin["campo"])
            value = (origin.get("valores") or {}).get(raw, raw) if raw is not None else None
        else:
            value = get_path(doc, origin)
        if value is not None:
            set_path(out, destination, value)
    for destination, value in (fact.get("fixos") or {}).items():
        set_path(out, destination, value)
    set_path(out, "contexto.id", get_path(doc, fact["id"]))
    set_path(out, "contexto.tipo", fact["tipo"])
    set_path(out, "contexto.fonte", ad["fonte"])
    for local in validate.as_list(fact.get("alvo")):
        if local in resolved:
            node = index.nodes[resolved[local]]
            set_path(out, "contexto.alvo", {"id": node["id"], "tipo": node["tipo"], "nome": node.get("nome")})
            break
    return out


def apply(ad, docs, index, version, mark=None):
    """Applies the adapter to the raw documents.

    mark: extra properties for the edges and the facts (used for data under trial).
    Returns (facts, edges, pending). The pending items group by field and reason
    the values that did not match exactly one entity.
    """
    mark = mark or {}
    facts, edges, pending = [], {}, {}
    for doc in docs:
        resolved, failures = resolve_entities(ad, doc, index)
        for field, reason, value in failures:
            pending.setdefault(f"{ad['fonte']}:{field}:{reason}", set()).add(value)
        if ad.get("fato"):
            fact = build_fact(ad, doc, resolved, index)
            if mark:
                fact["contexto"].update({k: v for k, v in mark.items() if k in ("estado_carga", "proposta")})
            facts.append(fact)
        for rule in ad.get("relacoes") or []:
            if rule["de"] not in resolved or rule["para"] not in resolved:
                continue
            key = (resolved[rule["de"]], rule["rel"], resolved[rule["para"]])
            since = get_path(doc, rule.get("desde") or "@timestamp") or get_path(doc, "@timestamp")
            props = {"fonte": ad["fonte"], "desde": since, "ate": None, "regra": rule["id"],
                     "proposta": rule.get("proposta"), "ontologia_versao": version,
                     **{k: v for k, v in mark.items() if k in ("estado", "proposta")}}
            current = edges.get(key)
            if current is None or (since and (current["props"]["desde"] or "") > since):
                edges[key] = {"de": key[0], "rel": key[1], "para": key[2], "props": props}
    return facts, list(edges.values()), {k: sorted(v) for k, v in sorted(pending.items())}
