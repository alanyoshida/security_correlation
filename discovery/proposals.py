"""Proposal format, stable ID, in-memory application of the diff and validation.

A proposal is a YAML file in proposals/<state>/<id>.yaml. The ID comes from
the content (source, fields, types, normalization): the same discovery over the
same data produces the same ID and the same file.
"""
import copy
import hashlib
import json

from ontology import validate

KINDS = ("mapeamento", "regra", "relacao_nova")


def short_hash(*parts):
    return hashlib.sha1(json.dumps(parts, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:10]


def local_name(field):
    return field.replace(".", "_").replace("@", "")


def suggest_name(from_type, to_type):
    """Provisional name of a new relationship. Extension point: an LLM may suggest name and description here.
    The final name is always decided by a person at approval."""
    return f"LIGA_{from_type.upper()}_{to_type.upper()}"


def fact_relationship(onto, fact_type):
    """The facts relationship (AFETA, ENVOLVE...) that starts from the fact type."""
    lineage = validate.ancestors(onto["tipos"], fact_type)
    for rel in onto["relacoes"]:
        if rel.get("armazenamento") == "fatos" and any(t in lineage for t in rel["de"]):
            return rel
    return None


def from_mapping(source, adapter, classification, onto, thresholds):
    m = classification["medida"]
    field = classification["campo"]
    local = local_name(field)
    entity = {"campo": field, "tipo": m["tipo"], "normalizacao": {"valor": m["valor"], "chave": m["chave"]}}
    becomes_target = False
    if (adapter or {}).get("fato"):
        rel = fact_relationship(onto, adapter["fato"]["tipo"])
        becomes_target = bool(rel) and any(p in validate.ancestors(onto["tipos"], m["tipo"]) for p in rel["para"])
    n = thresholds["amostras"]
    hits = sorted(m["acertos"].items())
    id_ = "map-" + short_hash(source, field, m["tipo"], m["valor"], m["chave"])
    return {
        "id": id_, "especie": "mapeamento", "fonte": source, "estado": "pendente",
        "resumo": f"{source}.{field} identifica {m['tipo']} ({m['valor']} -> {m['chave']})",
        "campo": field, "local": local, "tipo": m["tipo"], "valor": m["valor"], "chave": m["chave"],
        "diff": {"adaptador": {"entidades": {local: {**entity, "proposta": id_}}, "vira_alvo_do_fato": becomes_target}},
        "evidencia": {
            "taxa": m["taxa"], "taxa_unica": m["taxa_unica"], "distintos": classification["distintos"],
            "forma": classification["forma"], "normalizacao": f"{m['valor']} -> {m['chave']}",
            "outras_taxas": classification.get("taxas", {}),
            "amostras": [f"{v} -> {i}" for v, i in hits[:n]],
            "contraexemplos": (m["falhas"] + m["ambiguos"])[:n],
        },
        "depende_de": [],
        "impacto": {},
        "julgamentos": [],
        "teste": None,
        "decisao": None,
    }


def from_relationship(candidate, dates, onto, thresholds, overlap):
    c = candidate
    new = c["relacao_existente"] is None
    rel = suggest_name(c["tipo_de"], c["tipo_para"]) if new else c["relacao_existente"]
    kind = "relacao_nova" if new else "regra"
    key = (c["fonte"], c["de"]["campo"], c["para"]["campo"], c["tipo_de"], c["tipo_para"]) if new \
        else (c["fonte"], c["de"]["campo"], c["para"]["campo"], rel)
    id_ = ("rel-" if new else "reg-") + short_hash(*key)
    rule = {"id": f"{c['de']['local']}_{rel.lower()}_{c['para']['local']}", "de": c["de"]["local"],
            "rel": rel, "para": c["para"]["local"], "desde": dates[0] if dates else None, "proposta": id_}
    diff = {"adaptador": {"relacoes": [rule]}}
    if new:
        diff["ontologia"] = {"relacao": {
            "nome": rel, "de": [c["tipo_de"]], "para": [c["tipo_para"]],
            "descricao": f"Proposta pela descoberta: {c['fonte']}.{c['de']['campo']} -> {c['fonte']}.{c['para']['campo']}."}}
    new_edges = len(c["pares"]) - overlap["existentes"]
    return {
        "id": id_, "especie": kind, "fonte": c["fonte"], "estado": "pendente",
        "resumo": (f"relação nova {c['tipo_de']} -> {c['tipo_para']} ({c['fonte']}: {c['de']['campo']} -> {c['para']['campo']})"
                   if new else f"regra {rel} na fonte {c['fonte']}: {c['de']['campo']} -> {c['para']['campo']}"),
        "relacao": rel, "nome_provisorio": new,
        "de": {"campo": c["de"]["campo"], "tipo": c["tipo_de"]},
        "para": {"campo": c["para"]["campo"], "tipo": c["tipo_para"]},
        "diff": diff,
        "evidencia": {
            "suporte": c["suporte"], "tipos_observados": c["tipos_observados"],
            "cardinalidade": c["cardinalidade"],
            "amostras": [f"{a} -> {b}" for a, b in c["pares"][: thresholds["amostras"]]],
            "sobreposicao": overlap,
        },
        "depende_de": sorted(p for p in (c["de"]["proposta"], c["para"]["proposta"]) if p),
        "impacto": {"arestas": len(c["pares"]), "arestas_novas": new_edges},
        "julgamentos": [],
        "teste": None,
        "decisao": None,
    }


def signature(p):
    e = p["evidencia"]
    base = {k: (round(e[k], 2) if isinstance(e.get(k), float) else e.get(k))
            for k in ("taxa", "taxa_unica", "distintos", "suporte")}
    return short_hash(p["id"], base)


def sort_key(p):
    i = p.get("impacto") or {}
    return (-i.get("achados_que_ganham_bu", 0), -i.get("fatos_que_ganham_alvo", 0),
            -i.get("arestas_novas", 0), -i.get("valores_resolvidos", 0), p["id"])


def empty_adapter(source):
    return {"fonte": source, "indice": f"bruto-{source}",
            "descricao": "Criado por proposta aprovada da descoberta.", "entidades": {}, "relacoes": []}


def apply_diff(onto, adapters, proposal, by_id=None, applied=None):
    """Returns copies of the ontology and the adapters with the diff (and that of the pending dependencies)."""
    onto, adapters = copy.deepcopy(onto), copy.deepcopy(adapters)
    applied = set() if applied is None else applied
    _apply(onto, adapters, proposal, by_id or {}, applied)
    return onto, adapters


def _apply(onto, adapters, p, by_id, applied):
    if p["id"] in applied:
        return
    for dep in p.get("depende_de") or []:
        if dep in by_id and by_id[dep].get("estado") != "aprovada":
            _apply(onto, adapters, by_id[dep], by_id, applied)
    applied.add(p["id"])
    ad = adapters.setdefault(p["fonte"], empty_adapter(p["fonte"]))
    diff = p["diff"]
    for local, ent in (diff["adaptador"].get("entidades") or {}).items():
        ad.setdefault("entidades", {})[local] = copy.deepcopy(ent)
        if diff["adaptador"].get("vira_alvo_do_fato") and ad.get("fato"):
            targets = validate.as_list(ad["fato"].get("alvo"))
            if local not in targets:
                ad["fato"]["alvo"] = targets + [local]
    for rule in diff["adaptador"].get("relacoes") or []:
        rules = ad.setdefault("relacoes", [])
        if not any(r["id"] == rule["id"] for r in rules):
            rules.append(copy.deepcopy(rule))
    if diff.get("ontologia"):
        onto["relacoes"].append(copy.deepcopy(diff["ontologia"]["relacao"]))


def rename_relationship(proposal, name):
    """Replaces the provisional name with the final name throughout the diff."""
    p = copy.deepcopy(proposal)
    old = p["relacao"]
    p["relacao"] = name
    p["nome_provisorio"] = False
    p["diff"]["ontologia"]["relacao"]["nome"] = name
    for rule in p["diff"]["adaptador"]["relacoes"]:
        if rule["rel"] == old:
            rule["rel"] = name
            rule["id"] = rule["id"].replace(old.lower(), name.lower())
    return p


def validate_diff(onto, adapters, proposal, by_id=None):
    """Validator errors with the diff applied; an empty list when the proposal is valid."""
    o, ads = apply_diff(onto, adapters, proposal, by_id)
    errors = validate.validate_ontology(o)
    if errors:
        return errors
    return validate.validate_adapter(o, ads[proposal["fonte"]], f"adapters/{proposal['fonte']}.yaml")
