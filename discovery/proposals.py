"""Formato das propostas, ID estável, aplicação do diff em memória e validação.

Uma proposta é um arquivo YAML em propostas/<estado>/<id>.yaml. O ID vem do
conteúdo (fonte, campos, tipos, normalização): a mesma descoberta sobre os mesmos
dados produz o mesmo ID e o mesmo arquivo.
"""
import copy
import hashlib
import json

from ontology import validate as validar

ESPECIES = ("mapeamento", "regra", "relacao_nova")


def hash_curto(*partes):
    return hashlib.sha1(json.dumps(partes, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:10]


def nome_local(campo):
    return campo.replace(".", "_").replace("@", "")


def sugerir_nome(tipo_de, tipo_para):
    """Nome provisório de relação nova. Ponto de extensão: um LLM pode sugerir nome e descrição aqui.
    O nome final é sempre decidido por uma pessoa na aprovação."""
    return f"LIGA_{tipo_de.upper()}_{tipo_para.upper()}"


def relacao_de_fato(onto, tipo_do_fato):
    """A relação de fatos (AFETA, ENVOLVE...) que parte do tipo do fato."""
    linhagem = validar.ancestrais(onto["tipos"], tipo_do_fato)
    for rel in onto["relacoes"]:
        if rel.get("armazenamento") == "fatos" and any(t in linhagem for t in rel["de"]):
            return rel
    return None


def de_mapeamento(fonte, adaptador, classificacao, onto, limites):
    m = classificacao["medida"]
    campo = classificacao["campo"]
    local = nome_local(campo)
    entidade = {"campo": campo, "tipo": m["tipo"], "normalizacao": {"valor": m["valor"], "chave": m["chave"]}}
    vira_alvo = False
    if (adaptador or {}).get("fato"):
        rel = relacao_de_fato(onto, adaptador["fato"]["tipo"])
        vira_alvo = bool(rel) and any(p in validar.ancestrais(onto["tipos"], m["tipo"]) for p in rel["para"])
    n = limites["amostras"]
    acertos = sorted(m["acertos"].items())
    id_ = "map-" + hash_curto(fonte, campo, m["tipo"], m["valor"], m["chave"])
    return {
        "id": id_, "especie": "mapeamento", "fonte": fonte, "estado": "pendente",
        "resumo": f"{fonte}.{campo} identifica {m['tipo']} ({m['valor']} -> {m['chave']})",
        "campo": campo, "local": local, "tipo": m["tipo"], "valor": m["valor"], "chave": m["chave"],
        "diff": {"adaptador": {"entidades": {local: {**entidade, "proposta": id_}}, "vira_alvo_do_fato": vira_alvo}},
        "evidencia": {
            "taxa": m["taxa"], "taxa_unica": m["taxa_unica"], "distintos": classificacao["distintos"],
            "forma": classificacao["forma"], "normalizacao": f"{m['valor']} -> {m['chave']}",
            "outras_taxas": classificacao.get("taxas", {}),
            "amostras": [f"{v} -> {i}" for v, i in acertos[:n]],
            "contraexemplos": (m["falhas"] + m["ambiguos"])[:n],
        },
        "depende_de": [],
        "impacto": {},
        "julgamentos": [],
        "teste": None,
        "decisao": None,
    }


def de_relacao(candidato, datas, onto, limites, sobreposicao):
    c = candidato
    nova = c["relacao_existente"] is None
    rel = sugerir_nome(c["tipo_de"], c["tipo_para"]) if nova else c["relacao_existente"]
    especie = "relacao_nova" if nova else "regra"
    chave = (c["fonte"], c["de"]["campo"], c["para"]["campo"], c["tipo_de"], c["tipo_para"]) if nova \
        else (c["fonte"], c["de"]["campo"], c["para"]["campo"], rel)
    id_ = ("rel-" if nova else "reg-") + hash_curto(*chave)
    regra = {"id": f"{c['de']['local']}_{rel.lower()}_{c['para']['local']}", "de": c["de"]["local"],
             "rel": rel, "para": c["para"]["local"], "desde": datas[0] if datas else None, "proposta": id_}
    diff = {"adaptador": {"relacoes": [regra]}}
    if nova:
        diff["ontologia"] = {"relacao": {
            "nome": rel, "de": [c["tipo_de"]], "para": [c["tipo_para"]],
            "descricao": f"Proposta pela descoberta: {c['fonte']}.{c['de']['campo']} -> {c['fonte']}.{c['para']['campo']}."}}
    novas = len(c["pares"]) - sobreposicao["existentes"]
    return {
        "id": id_, "especie": especie, "fonte": c["fonte"], "estado": "pendente",
        "resumo": (f"relação nova {c['tipo_de']} -> {c['tipo_para']} ({c['fonte']}: {c['de']['campo']} -> {c['para']['campo']})"
                   if nova else f"regra {rel} na fonte {c['fonte']}: {c['de']['campo']} -> {c['para']['campo']}"),
        "relacao": rel, "nome_provisorio": nova,
        "de": {"campo": c["de"]["campo"], "tipo": c["tipo_de"]},
        "para": {"campo": c["para"]["campo"], "tipo": c["tipo_para"]},
        "diff": diff,
        "evidencia": {
            "suporte": c["suporte"], "tipos_observados": c["tipos_observados"],
            "cardinalidade": c["cardinalidade"],
            "amostras": [f"{a} -> {b}" for a, b in c["pares"][: limites["amostras"]]],
            "sobreposicao": sobreposicao,
        },
        "depende_de": sorted(p for p in (c["de"]["proposta"], c["para"]["proposta"]) if p),
        "impacto": {"arestas": len(c["pares"]), "arestas_novas": novas},
        "julgamentos": [],
        "teste": None,
        "decisao": None,
    }


def assinatura(p):
    e = p["evidencia"]
    base = {k: (round(e[k], 2) if isinstance(e.get(k), float) else e.get(k))
            for k in ("taxa", "taxa_unica", "distintos", "suporte")}
    return hash_curto(p["id"], base)


def chave_de_ordem(p):
    i = p.get("impacto") or {}
    return (-i.get("achados_que_ganham_bu", 0), -i.get("fatos_que_ganham_alvo", 0),
            -i.get("arestas_novas", 0), -i.get("valores_resolvidos", 0), p["id"])


def adaptador_vazio(fonte):
    return {"fonte": fonte, "indice": f"bruto-{fonte}",
            "descricao": "Criado por proposta aprovada da descoberta.", "entidades": {}, "relacoes": []}


def aplicar_diff(onto, adaptadores, proposta, por_id=None, aplicadas=None):
    """Devolve cópias da ontologia e dos adaptadores com o diff (e o das dependências pendentes)."""
    onto, adaptadores = copy.deepcopy(onto), copy.deepcopy(adaptadores)
    aplicadas = set() if aplicadas is None else aplicadas
    _aplicar(onto, adaptadores, proposta, por_id or {}, aplicadas)
    return onto, adaptadores


def _aplicar(onto, adaptadores, p, por_id, aplicadas):
    if p["id"] in aplicadas:
        return
    for dep in p.get("depende_de") or []:
        if dep in por_id and por_id[dep].get("estado") != "aprovada":
            _aplicar(onto, adaptadores, por_id[dep], por_id, aplicadas)
    aplicadas.add(p["id"])
    ad = adaptadores.setdefault(p["fonte"], adaptador_vazio(p["fonte"]))
    diff = p["diff"]
    for local, ent in (diff["adaptador"].get("entidades") or {}).items():
        ad.setdefault("entidades", {})[local] = copy.deepcopy(ent)
        if diff["adaptador"].get("vira_alvo_do_fato") and ad.get("fato"):
            alvos = validar.lista(ad["fato"].get("alvo"))
            if local not in alvos:
                ad["fato"]["alvo"] = alvos + [local]
    for regra in diff["adaptador"].get("relacoes") or []:
        regras = ad.setdefault("relacoes", [])
        if not any(r["id"] == regra["id"] for r in regras):
            regras.append(copy.deepcopy(regra))
    if diff.get("ontologia"):
        onto["relacoes"].append(copy.deepcopy(diff["ontologia"]["relacao"]))


def renomear_relacao(proposta, nome):
    """Troca o nome provisório pelo nome final em todo o diff."""
    p = copy.deepcopy(proposta)
    antigo = p["relacao"]
    p["relacao"] = nome
    p["nome_provisorio"] = False
    p["diff"]["ontologia"]["relacao"]["nome"] = nome
    for regra in p["diff"]["adaptador"]["relacoes"]:
        if regra["rel"] == antigo:
            regra["rel"] = nome
            regra["id"] = regra["id"].replace(antigo.lower(), nome.lower())
    return p


def validar_diff(onto, adaptadores, proposta, por_id=None):
    """Erros do validador com o diff aplicado; lista vazia quando a proposta é válida."""
    o, ads = aplicar_diff(onto, adaptadores, proposta, por_id)
    erros = validar.validar_ontologia(o)
    if erros:
        return erros
    return validar.validar_adaptador(o, ads[proposta["fonte"]], f"adapters/{proposta['fonte']}.yaml")
