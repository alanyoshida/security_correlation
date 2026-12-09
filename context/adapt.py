"""Applies a declarative adapter (ontology/adapters/*.yaml) to raw documents.

There is no per-source code: the adapter says which field carries each entity,
with which normalization, how to build the canonical fact and which entity
pairs become edges.
"""
from cogl import normalizations
from ontology import validate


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
    """Graph entities indexed by each key function of the closed list.

    nodes: [{"id", "type", "name"}]; model: the resolved ontology (ontology.model)."""

    def __init__(self, nodes, model, located_in=None):
        """located_in: [(entity id, scope id)] of the LOCATED_IN edges, for the adapters that declare a scope."""
        self.model = model
        self.scope_of = {}
        for entity, scope in located_in or ():
            self.scope_of.setdefault(entity, set()).add(scope)
        self.nodes = {n["id"]: n for n in nodes}
        self.lineage = {n["id"]: set(model.ancestors(n["type"])) for n in nodes if n["type"] in model.types}
        self.by_key = {c: {} for c in normalizations.KEY}
        for n in nodes:
            for name, function in normalizations.KEY.items():
                key = function(n)
                if key:
                    self.by_key[name].setdefault(key, set()).add(n["id"])

    @classmethod
    def from_file(cls, nodes, model, edges=None):
        """From nodes and edges in the graph.json format (`{id, type, props}`, `{from, relationship, to}`)."""
        located = [(e["from"], e["to"]) for e in edges or () if e["relationship"] == "LOCATED_IN"]
        return cls([{"id": n["id"], "type": n["type"], "name": (n.get("props") or {}).get("name")}
                    for n in nodes], model, located)

    @classmethod
    def from_graph(cls, graph, model):
        rows = graph.cypher("MATCH (n:Entity) RETURN n.id AS id, n.type AS type, n.name AS name")
        located = graph.cypher("MATCH (a:Entity)-[r:LOCATED_IN]->(s:Entity) WHERE r.load_state IS NULL "
                               "RETURN a.id AS entity, s.id AS scope")
        return cls(rows, model, [(r["entity"], r["scope"]) for r in located])

    def scopes_matching(self, raw, value, key):
        """IDs of the Scope entities whose key equals the normalized raw value."""
        return set(self.candidates(raw, value, key, "Scope"))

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
    for local, ent in (ad.get("entities") or {}).items():
        raw = get_path(doc, ent["field"])
        if raw is None or isinstance(raw, (dict, list)):
            continue
        norm = ent["normalization"]
        ids = index.candidates(raw, norm["value"], norm["key"], ent["type"])
        scope = ent.get("scope")
        scope_raw = get_path(doc, scope["field"]) if scope else None
        if scope and ids and scope_raw is not None and not isinstance(scope_raw, (dict, list)):
            # Only the candidates located in the document's account or project count (the same name can
            # exist in two projects); a single candidate elsewhere is not a match either.
            scopes = index.scopes_matching(scope_raw, scope["value"], scope["key"])
            in_scope = [i for i in ids if index.scope_of.get(i, set()) & scopes]
            if not in_scope:
                failures.append((ent["field"], "out_of_scope", f"{raw} (scope {scope_raw})"))
                continue
            ids = in_scope
        if len(ids) == 1:
            resolved[local] = ids[0]
        else:
            failures.append((ent["field"], "ambiguous" if ids else "unmatched", str(raw)))
    return resolved, failures


def build_fact(ad, doc, resolved, index):
    fact = ad["fact"]
    out = {}
    for destination, origin in (fact.get("fields") or {}).items():
        if isinstance(origin, dict):
            raw = get_path(doc, origin["field"])
            value = (origin.get("values") or {}).get(raw, raw) if raw is not None else None
        else:
            value = get_path(doc, origin)
        if value is not None:
            set_path(out, destination, value)
    for destination, value in (fact.get("fixed") or {}).items():
        set_path(out, destination, value)
    set_path(out, "context.id", get_path(doc, fact["id"]))
    set_path(out, "context.type", fact["type"])
    set_path(out, "context.source", ad["source"])
    for local in validate.as_list(fact.get("target")):
        if local in resolved:
            node = index.nodes[resolved[local]]
            set_path(out, "context.target", {"id": node["id"], "type": node["type"], "name": node.get("name")})
            break
    actor = fact.get("actor")
    if actor in resolved:  # the entity that acted, such as the identity of a data access
        node = index.nodes[resolved[actor]]
        set_path(out, "context.actor", {"id": node["id"], "type": node["type"], "name": node.get("name")})
    return out


def apply(ad, docs, index, version, mark=None):
    """Applies the adapter to the raw documents.

    mark: extra properties for the edges and the facts (used for data under trial):
          load_state and proposal.
    Returns (facts, edges, pending). The pending items group by field and reason
    the values that did not match exactly one entity.
    """
    mark = mark or {}
    facts, edges, pending = [], {}, {}
    for doc in docs:
        resolved, failures = resolve_entities(ad, doc, index)
        # Two entities may read the same field with different types (the target of a management call is an
        # identity or a resource): when one of them matched, the other's miss is not pending.
        matched = {(ad["entities"][local]["field"]) for local in resolved}
        failures = [f for f in failures if f[0] not in matched]
        for field, reason, value in failures:
            pending.setdefault(f"{ad['source']}:{field}:{reason}", set()).add(value)
        if ad.get("fact"):
            fact = build_fact(ad, doc, resolved, index)
            if mark:
                fact["context"].update({k: v for k, v in mark.items() if k in ("load_state", "proposal")})
            facts.append(fact)
        for rule in ad.get("relationships") or []:
            if rule["from"] not in resolved or rule["to"] not in resolved:
                continue
            key = (resolved[rule["from"]], rule["relationship"], resolved[rule["to"]])
            since = get_path(doc, rule.get("since") or "@timestamp") or get_path(doc, "@timestamp")
            props = {"source": ad["source"], "since": since, "until": None, "rule": rule["id"],
                     "proposal": rule.get("proposal"), "ontology_version": version,
                     **{k: v for k, v in mark.items() if k in ("load_state", "proposal")}}
            current = edges.get(key)
            if current is None or (since and (current["props"]["since"] or "") > since):
                edges[key] = {"from": key[0], "relationship": key[1], "to": key[2], "props": props}
    return facts, list(edges.values()), {k: sorted(v) for k, v in sorted(pending.items())}
