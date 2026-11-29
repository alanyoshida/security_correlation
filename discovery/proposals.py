"""Proposal format, stable ID, in-memory application of the diff and validation.

A proposal is a YAML file in proposals/<state>/<id>.yaml, in the form of
discovery/grammar/proposal.schema.yaml. The ID comes from the content (source,
fields, types, normalization), computed as ontology/migrate.py computes it: the
same discovery over the same data produces the same ID and the same file.
"""
import copy
import hashlib
import json

from cogl import language, model as ontology_model

from ontology import validate

KINDS = ("mapping", "rule", "new_relationship")
PROVISIONAL_PREFIX = "LINKS"


def short_hash(*parts):
    return hashlib.sha1(json.dumps(parts, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:10]


def local_name(field):
    return field.replace(".", "_").replace("@", "")


def suggest_name(from_type, to_type):
    """Provisional name of a new relationship. Extension point: an LLM may suggest name and description here.
    The final name is always decided by a person at approval."""
    return f"{PROVISIONAL_PREFIX}_{from_type.upper()}_{to_type.upper()}"


def fact_relationship(model, fact_type):
    """The facts relationship (AFFECTS, INVOLVES...) that starts from the fact type."""
    for rel in model.relationships.values():
        if rel.storage == "facts" and model.accepts(rel.sources, fact_type):
            return rel
    return None


def from_mapping(source, adapter, classification, model, thresholds):
    m = classification["measure"]
    field = classification["field"]
    local = local_name(field)
    entity = {"field": field, "type": m["type"], "normalization": {"value": m["value"], "key": m["key"]}}
    becomes_target = False
    if (adapter or {}).get("fact"):
        rel = fact_relationship(model, adapter["fact"]["type"])
        becomes_target = bool(rel) and model.accepts(rel.targets, m["type"])
    n = thresholds["samples"]
    hits = sorted(m["hits"].items())
    id_ = "map-" + short_hash(source, field, m["type"], m["value"], m["key"])
    return {
        "id": id_, "kind": "mapping", "source": source, "state": "pending",
        "summary": f"{source}.{field} identifies {m['type']} ({m['value']} -> {m['key']})",
        "field": field, "local_name": local, "type": m["type"], "value": m["value"], "key": m["key"],
        "diff": {"adapter": {"entities": {local: {**entity, "proposal": id_}}, "becomes_fact_target": becomes_target}},
        "evidence": {
            "rate": m["rate"], "unique_rate": m["unique_rate"], "distinct": classification["distinct"],
            "shape": classification["shape"], "normalization": f"{m['value']} -> {m['key']}",
            "other_rates": classification.get("rates", {}),
            "samples": [f"{v} -> {i}" for v, i in hits[:n]],
            "counterexamples": (m["failures"] + m["ambiguous"])[:n],
        },
        "depends_on": [],
        "impact": {},
        "judgments": [],
        "trial": None,
        "decision": None,
    }


def from_relationship(candidate, dates, model, thresholds, overlap):
    c = candidate
    new = c["existing_relationship"] is None
    rel = suggest_name(c["from_type"], c["to_type"]) if new else c["existing_relationship"]
    kind = "new_relationship" if new else "rule"
    key = (c["source"], c["from"]["field"], c["to"]["field"], c["from_type"], c["to_type"]) if new \
        else (c["source"], c["from"]["field"], c["to"]["field"], rel)
    id_ = ("rel-" if new else "reg-") + short_hash(*key)
    rule = {"id": f"{c['from']['local']}_{rel.lower()}_{c['to']['local']}", "from": c["from"]["local"],
            "relationship": rel, "to": c["to"]["local"], "since": dates[0] if dates else None, "proposal": id_}
    diff = {"adapter": {"relationships": [rule]}}
    if new:
        diff["ontology"] = {"relationship": {
            "name": rel, "from": [c["from_type"]], "to": [c["to_type"]],
            "description": f"Proposed by discovery: {c['source']}.{c['from']['field']} -> {c['source']}.{c['to']['field']}."}}
    new_edges = len(c["pairs"]) - overlap["existing"]
    return {
        "id": id_, "kind": kind, "source": c["source"], "state": "pending",
        "summary": (f"new relationship {c['from_type']} -> {c['to_type']} "
                    f"({c['source']}: {c['from']['field']} -> {c['to']['field']})"
                    if new else f"rule {rel} in source {c['source']}: {c['from']['field']} -> {c['to']['field']}"),
        "relationship": rel, "provisional_name": new,
        "from": {"field": c["from"]["field"], "type": c["from_type"]},
        "to": {"field": c["to"]["field"], "type": c["to_type"]},
        "diff": diff,
        "evidence": {
            "support": c["support"], "observed_types": c["observed_types"],
            "cardinality": c["cardinality"],
            "samples": [f"{a} -> {b}" for a, b in c["pairs"][: thresholds["samples"]]],
            "overlap": overlap,
        },
        "depends_on": sorted(p for p in (c["from"]["proposal"], c["to"]["proposal"]) if p),
        "impact": {"edges": len(c["pairs"]), "new_edges": new_edges},
        "judgments": [],
        "trial": None,
        "decision": None,
    }


def signature(p):
    e = p["evidence"]
    base = {k: (round(e[k], 2) if isinstance(e.get(k), float) else e.get(k))
            for k in ("rate", "unique_rate", "distinct", "support")}
    return short_hash(p["id"], base)


def sort_key(p):
    i = p.get("impact") or {}
    return (-i.get("findings_gaining_business_unit", 0), -i.get("facts_gaining_target", 0),
            -i.get("new_edges", 0), -i.get("resolved_values", 0), p["id"])


def shape_errors(p):
    """Grammar errors of a proposal (discovery/grammar/proposal.schema.yaml)."""
    return language.check_shape(p, "proposal")


def empty_adapter(source):
    return {"source": source, "index": f"raw-{source}",
            "description": "Created by an approved discovery proposal.", "entities": {}, "relationships": []}


def apply_diff(model, adapters, proposal, by_id=None, applied=None):
    """Returns the model and copies of the adapters with the diff (and that of the pending dependencies)."""
    data, adapters = copy.deepcopy(model.data), copy.deepcopy(adapters)
    applied = set() if applied is None else applied
    changed = _apply(data, adapters, proposal, by_id or {}, applied)
    return (ontology_model.build(data) if changed else model), adapters


def _apply(data, adapters, p, by_id, applied):
    """Applies p and its pending dependencies; True if the ontology changed."""
    if p["id"] in applied:
        return False
    changed = False
    for dep in p.get("depends_on") or []:
        if dep in by_id and by_id[dep].get("state") != "approved":
            changed |= _apply(data, adapters, by_id[dep], by_id, applied)
    applied.add(p["id"])
    ad = adapters.setdefault(p["source"], empty_adapter(p["source"]))
    diff = p["diff"]
    for local, ent in (diff["adapter"].get("entities") or {}).items():
        ad.setdefault("entities", {})[local] = copy.deepcopy(ent)
        if diff["adapter"].get("becomes_fact_target") and ad.get("fact"):
            targets = validate.as_list(ad["fact"].get("target"))
            if local not in targets:
                ad["fact"]["target"] = targets + [local]
    for rule in diff["adapter"].get("relationships") or []:
        rules = ad.setdefault("relationships", [])
        if not any(r["id"] == rule["id"] for r in rules):
            rules.append(copy.deepcopy(rule))
    if diff.get("ontology"):
        data["relationships"].append(copy.deepcopy(diff["ontology"]["relationship"]))
        changed = True
    return changed


def rename_relationship(proposal, name):
    """Replaces the provisional name with the final name throughout the diff."""
    p = copy.deepcopy(proposal)
    old = p["relationship"]
    p["relationship"] = name
    p["provisional_name"] = False
    p["diff"]["ontology"]["relationship"]["name"] = name
    for rule in p["diff"]["adapter"]["relationships"]:
        if rule["relationship"] == old:
            rule["relationship"] = name
            rule["id"] = rule["id"].replace(old.lower(), name.lower())
    return p


def validate_diff(model, adapters, proposal, by_id=None):
    """Validator errors with the diff applied; an empty list when the proposal is valid."""
    data = copy.deepcopy(model.data)
    ads = copy.deepcopy(adapters)
    _apply(data, ads, proposal, by_id or {}, set())
    errors = language.check_shape(data, "ontology") or language.check_meaning(data)
    if errors:
        return [f"ontology.yaml: {e}" for e in errors]
    return validate.validate_adapter(ontology_model.build(data), ads[proposal["source"]],
                                     f"adapters/{proposal['source']}.yaml")
