"""Applies a declarative adapter (ontology/adapters/*.yaml) to raw documents.

There is no per-source code: the adapter says which field carries each entity,
with which normalization (or, for an IP, by which network and instant), how to
build the canonical fact and which entity pairs become edges, one per document
or one per group (summary).
"""
import ipaddress
import re

from cogl import normalizations
from ontology import validate

# Internal address space (RFC 1918, carrier-grade NAT, loopback, link-local, unique local). Not
# ipaddress.is_private, which also counts the documentation ranges (203.0.113.0/24 and others).
INTERNAL = [ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10",
                                              "127.0.0.0/8", "169.254.0.0/16", "fc00::/7", "fe80::/10")]


def ip(value):
    try:
        return ipaddress.ip_address(str(value).strip())
    except ValueError:
        return None


def internal(value):
    address = ip(value)
    return address is not None and any(address in n for n in INTERNAL if n.version == address.version)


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

    def __init__(self, nodes, model, located_in=None, addresses=None):
        """located_in: [(entity id, scope id)] of the LOCATED_IN edges, for the adapters that declare a scope.
        addresses: [(address id, resource id, since, until)] of the HAS_ADDRESS edges, closed ones included,
        for the entities resolved by address and instant."""
        self.model = model
        self.scope_of = {}
        for entity, scope in located_in or ():
            self.scope_of.setdefault(entity, set()).add(scope)
        self.holders = {}
        for address, resource, since, until in addresses or ():
            self.holders.setdefault(address, []).append((resource, since, until))
        self.nodes = {n["id"]: n for n in nodes}
        self.lineage = {n["id"]: set(model.ancestors(n["type"])) for n in nodes if n["type"] in model.types}
        self.known_addresses = {i for i, lineage in self.lineage.items() if "NetworkAddress" in lineage}
        self.external = {}  # nodes created for addresses outside the internal space: {id: {id, type, props}}
        # nodes the adapters created (create) or that a fixed entity needed (fixed): {id: {id, type, props}}
        self.created = {}
        self.touched = {}  # source: IDs its create entities resolved to (new or existing), for the reload
        self.by_key = {c: {} for c in normalizations.KEY}
        for n in nodes:
            self.index_keys(n)

    def index_keys(self, n):
        for name, function in normalizations.KEY.items():
            key = function(n)
            if key:
                self.by_key[name].setdefault(key, set()).add(n["id"])

    def add_node(self, node_id, type_, props):
        """Registers a node made by the load, so that later documents and adapters resolve to it."""
        self.nodes[node_id] = {"id": node_id, "type": type_, "name": props.get("name")}
        self.lineage[node_id] = set(self.model.ancestors(type_)) if type_ in self.model.types else {type_}
        self.index_keys(self.nodes[node_id])
        self.created[node_id] = {"id": node_id, "type": type_, "props": props}

    def fixed(self, type_, node_id):
        """The node of a fixed entity (such as internet), created once when the graph does not have it. It has
        no source: it belongs to no adapter and is never deleted with one."""
        if node_id not in self.nodes:
            self.add_node(node_id, type_, {"name": node_id})
        return node_id

    def create(self, type_, node_id, props, source):
        """The node of an entity created from a document. A node that already exists with that ID (from the
        inventory, or from an earlier document) is used as it is."""
        if node_id not in self.nodes:
            self.add_node(node_id, type_, {**props, "source": source})
        self.touched.setdefault(source, set()).add(node_id)
        return node_id

    @classmethod
    def from_file(cls, nodes, model, edges=None):
        """From nodes and edges in the graph.json format (`{id, type, props}`, `{from, relationship, to}`)."""
        located = [(e["from"], e["to"]) for e in edges or () if e["relationship"] == "LOCATED_IN"]
        addresses = [(e["to"], e["from"], (e.get("props") or {}).get("since"), (e.get("props") or {}).get("until"))
                     for e in edges or () if e["relationship"] == "HAS_ADDRESS"]
        return cls([{"id": n["id"], "type": n["type"], "name": (n.get("props") or {}).get("name")}
                    for n in nodes], model, located, addresses)

    @classmethod
    def from_graph(cls, graph, model):
        rows = graph.cypher("MATCH (n:Entity) RETURN n.id AS id, n.type AS type, n.name AS name")
        located = graph.cypher("MATCH (a:Entity)-[r:LOCATED_IN]->(s:Entity) WHERE r.load_state IS NULL "
                               "RETURN a.id AS entity, s.id AS scope")
        held = graph.cypher("MATCH (res:Entity)-[h:HAS_ADDRESS]->(a:Entity) WHERE h.load_state IS NULL "
                            "RETURN a.id AS address, res.id AS resource, h.since AS since, h.until AS until")
        return cls(rows, model, [(r["entity"], r["scope"]) for r in located],
                   [(r["address"], r["resource"], r["since"], r["until"]) for r in held])

    def holder(self, address, instant, type_=None):
        """ID of the resource that held the address at the instant (since <= instant < until), or None."""
        for resource, since, until in self.holders.get(address, ()):
            if since and since <= instant and (until is None or until > instant) and (
                    not type_ or type_ in self.lineage.get(resource, ())):
                return resource
        return None

    def add_external(self, type_, value, source):
        """The node of an address outside the internal space (external:<ip>), created once."""
        node_id = f"external:{value}"
        if node_id not in self.nodes:
            self.nodes[node_id] = {"id": node_id, "type": type_, "name": value}
            self.lineage[node_id] = set(self.model.ancestors(type_)) if type_ in self.model.types else {type_}
            self.external[node_id] = {"id": node_id, "type": type_,
                                      "props": {"name": value, "value": value, "kind": "ip", "source": source}}
        return node_id

    def by_address(self, raw, network, instant, type_, external=None, source=None):
        """(entity id, None) or (None, reason): the holder of <network>/<ip> at the instant; else no_holder for
        a known or internal address, a node of the external type for an address outside, or unmatched."""
        value = str(raw).strip()
        if network is None or instant is None or ip(value) is None:
            return None, "unmatched"
        address = f"{network}/{value}"
        found = self.holder(address, str(instant), type_)
        if found:
            return found, None
        if address in self.known_addresses or address in self.holders or internal(value):
            return None, "no_holder"
        if external:
            return self.add_external(external, value, source), None
        return None, "unmatched"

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


def read_value(doc, origin):
    """A raw field, or a raw field through a value map (a value outside the map is None)."""
    if isinstance(origin, dict):
        raw = get_path(doc, origin["field"])
        return None if raw is None else (origin.get("values") or {}).get(str(raw))
    value = get_path(doc, origin)
    return None if isinstance(value, (dict, list)) else value


def created_props(ent, doc, model):
    """(attributes, missing required attributes) of an entity created from the document."""
    props = {name: v for name, origin in ent["create"]["attributes"].items()
             if (v := read_value(doc, origin)) is not None and v != ""}
    spec = model.types[ent["type"]].attributes if ent["type"] in model.types else {}
    return props, [n for n, s in spec.items() if (s or {}).get("required") and n not in props]


def resolve_entities(ad, doc, index):
    """{local name: id} of the entities that match exactly one entity, and the failures."""
    resolved, failures = {}, []
    for local, ent in (ad.get("entities") or {}).items():
        if ent.get("fixed") is not None:
            resolved[local] = index.fixed(ent["type"], ent["fixed"])
            continue
        raw = get_path(doc, ent["field"])
        if raw is None or isinstance(raw, (dict, list)) or raw == "":
            continue
        if ent.get("create"):
            props, missing = created_props(ent, doc, index.model)
            if missing:
                failures.append((ent["field"], "missing_attribute", f"{raw} ({', '.join(missing)})"))
            else:
                resolved[local] = index.create(ent["type"], str(raw), props, ad.get("source"))
            continue
        address = ent.get("address")
        if address:
            found, reason = index.by_address(raw, get_path(doc, address["network"]), get_path(doc, address["at"]),
                                             ent["type"], address.get("external"), ad.get("source"))
            if found:
                resolved[local] = found
            else:
                failures.append((ent["field"], reason, str(raw)))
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


TITLE_FIELD = re.compile(r"\{([^{}]+)\}")


def title_of(template, doc):
    """The title template with each {raw.field} replaced by its value in the document (empty when missing)."""
    def value(m):
        v = get_path(doc, m.group(1).strip())
        return "" if v is None or isinstance(v, (dict, list)) else str(v)
    return TITLE_FIELD.sub(value, template)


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
    if fact.get("title"):
        set_path(out, "title", title_of(fact["title"], doc))
    for destination, local in (fact.get("links") or {}).items():
        if local in resolved:  # another entity of the document, such as the destination of a flow
            node = index.nodes[resolved[local]]
            set_path(out, destination, {"id": node["id"], "type": node["type"]})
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
        matched = {ad["entities"][local].get("field") for local in resolved}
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
            since = get_path(doc, rule.get("since") or "@timestamp") or get_path(doc, "@timestamp")
            props = {"source": ad["source"], "since": since, "until": None, "rule": rule["id"],
                     "proposal": rule.get("proposal"), "ontology_version": version,
                     **{k: v for k, v in mark.items() if k in ("load_state", "proposal")}}
            edge = {"from": resolved[rule["from"]], "relationship": rule["relationship"], "to": resolved[rule["to"]],
                    "props": props}
            if rule.get("until"):
                until = get_path(doc, rule["until"])
                props["until"] = until if until not in ("", None) else None
                edge["group"] = [since]  # the same exposure opened twice is two edges
            props.update(edge_attributes(rule, doc, index.model))
            if rule.get("summary"):
                edge.update(summary_of(rule["summary"], doc))
            merge_edge(edges, edge)
    return facts, list(edges.values()), {k: sorted(v) for k, v in sorted(pending.items())}


def edge_attributes(rule, doc, model):
    """The attributes of the edge read from raw fields: numbers for numeric ranges, text otherwise."""
    rel = model.relationships.get(rule["relationship"])
    out = {}
    for name, field in (rule.get("attributes") or {}).items():
        value = read_value(doc, field)
        if value is None or value == "":
            continue
        range_ = ((rel.attributes.get(name) if rel else None) or {}).get("range")
        out[name] = value if range_ in ("integer", "float") else str(value)
    return out


def summary_of(summary, doc):
    """The group of a document under a summary rule ({group, summary}) and its share of the edge props."""
    by = {name: (None if (v := get_path(doc, field)) is None else str(v)) for name, field in summary["by"].items()}
    sums = {name: v if isinstance(v := get_path(doc, field), (int, float)) and not isinstance(v, bool) else 0
            for name, field in (summary.get("sum") or {}).items()}
    until = get_path(doc, summary["until"]) if summary.get("until") else None
    return {"group": [by[name] for name in summary["by"]], "summary": summary,
            "share": {**by, summary["count"]: 1, **sums, **({"until": until} if until is not None else {})}}


def edge_key(edge):
    """An edge per (from, relationship, to), or per group of a summary rule."""
    return (edge["from"], edge["relationship"], edge["to"], *(edge.get("group") or ()))


def merge_edge(edges, edge):
    """Adds an edge to {key: edge}. A plain edge keeps the earliest since; a summary edge adds the count and the
    sums of its group and keeps the earliest since and the latest until. Used inside a batch and between batches."""
    if "share" in edge:  # first sight of a summary edge from a document: its share becomes props
        edge = {**edge, "props": {**edge["props"], **edge["share"]}}
        edge.pop("share")
    key = edge_key(edge)
    current = edges.get(key)
    if current is None:
        edges[key] = edge
        return
    a, b = current["props"], edge["props"]
    if edge.get("summary"):
        s = edge["summary"]
        merged = {**a, s["count"]: a.get(s["count"], 0) + b.get(s["count"], 0)}
        for name in s.get("sum") or {}:
            merged[name] = a.get(name, 0) + b.get(name, 0)
        merged["since"] = min((x for x in (a["since"], b["since"]) if x), default=None)
        merged["until"] = max((x for x in (a.get("until"), b.get("until")) if x), default=None)
        edges[key] = {**current, "props": merged}
    elif b["since"] and (a["since"] or "") > b["since"]:
        edges[key] = edge
