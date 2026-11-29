"""Teste isolado de uma proposta: grava o que ela criaria, marcado como em_teste.

As ferramentas de investigação só enxergam esses dados quando recebem o ID da
proposta (ver contexto/ferramentas.visivel e filtro_de_teste).
"""
import copy

from context import adapt
from context.adapt import EntityIndex
from context.load import (bu_and_owner_from_graph, create_edges, enrich, fact_id, raw_index,
                            fact_index, read_index)
from discovery import proposals as propostas
from discovery.workspace import Espaco, gravar_yaml
from ontology import validate

MARCA = {"estado": "em_teste", "estado_carga": "em_teste"}


def _pendentes(espaco):
    return {p["id"]: p for p in espaco.todas("pendentes")}


def descartar(id_, espaco=None, grafo=None, fatos=None, atualizar_arquivo=True):
    from context.stores import Facts, Graph
    espaco, grafo, fatos = espaco or Espaco(), grafo or Graph(), fatos or Facts()
    n = grafo.cypher("MATCH ()-[r]->() WHERE r.proposta = $p AND r.estado = 'em_teste' "
                     "DELETE r RETURN count(*) AS n", p=id_)[0]["n"]
    onto = validate.load_ontology(espaco.ontologia)
    removidos = 0
    for indice in sorted({t["indice"] for t in onto["tipos"].values() if (t or {}).get("indice")}):
        r = fatos.call("POST", f"{indice}/_delete_by_query?refresh=true&ignore_unavailable=true", {"query": {
            "bool": {"filter": [{"term": {"contexto.proposta": id_}}, {"term": {"contexto.estado_carga": "em_teste"}}]}}})
        removidos += r.get("deleted", 0)
    estado, caminho = espaco.onde_esta(id_)
    if atualizar_arquivo and estado == "pendentes":
        p = espaco.ler(id_)
        p["teste"] = None
        gravar_yaml(caminho, p)
    return {"arestas": n, "fatos": removidos}


def preparar(id_, espaco=None, grafo=None, fatos=None, nome_relacao=None):
    """Grava as arestas e os fatos que a proposta criaria, marcados como em_teste.

    nome_relacao: para relação nova, testa já com o nome final pretendido em vez do provisório.
    """
    from context.stores import Facts, Graph
    espaco, grafo, fatos = espaco or Espaco(), grafo or Graph(), fatos or Facts()
    estado, caminho = espaco.onde_esta(id_)
    if estado != "pendentes":
        raise ValueError(f"só uma proposta pendente pode ser testada; {id_} está em {estado}")
    p = espaco.ler(id_)
    if p["especie"] == "relacao_nova" and nome_relacao:
        p = propostas.renomear_relacao(p, nome_relacao)
    por_id = _pendentes(espaco)
    por_id[id_] = p
    onto = validate.load_ontology(espaco.ontologia)
    adaptadores = validate.load_adapters(espaco.ontologia)
    erros = propostas.validar_diff(onto, adaptadores, p, por_id)
    if erros:
        raise ValueError(f"proposta inválida: {erros}")
    novo_onto, novos = propostas.aplicar_diff(onto, adaptadores, p, por_id)
    ad_novo = novos[p["fonte"]]
    ad_atual = adaptadores.get(p["fonte"])

    descartar(id_, espaco, grafo, fatos, atualizar_arquivo=False)
    docs = read_index(fatos, raw_index(p["fonte"]))
    indice = EntityIndex.from_graph(grafo, onto["tipos"])
    marca = {**MARCA, "proposta": id_}

    # Arestas: só as regras que esta proposta (ou uma dependência pendente) acrescenta.
    deps = {id_, *(d for d in p.get("depende_de") or [] if d in por_id)}
    so_novas = copy.deepcopy(ad_novo)
    so_novas["relacoes"] = [r for r in ad_novo.get("relacoes") or [] if r.get("proposta") in deps]
    so_novas.pop("fato", None)
    _, arestas, _ = adapt.apply(so_novas, docs, indice, novo_onto["versao"], marca)
    create_edges(grafo, arestas)

    # Facts: cópias em teste dos que mudam de alvo com a proposta.
    copias = []
    if ad_novo.get("fato"):
        antes = adapt.apply(ad_atual, docs, indice, onto["versao"])[0] if ad_atual else [None] * len(docs)
        depois = adapt.apply(ad_novo, docs, indice, novo_onto["versao"], marca)[0]
        for a, d in zip(antes, depois):
            if (a or {}).get("contexto", {}).get("alvo") != d["contexto"].get("alvo"):
                d["contexto"]["original"] = d["contexto"]["id"]
                copias.append(d)
        if copias:
            alvos = {d["contexto"]["alvo"]["id"] for d in copias if d["contexto"].get("alvo")}
            enrich(copias, bu_and_owner_from_graph(grafo, alvos))
            fatos.bulk_write(fact_index(onto, ad_novo["fato"]["tipo"]), copias, fact_id)

    resumo = {"ativo": True, "arestas": len(arestas), "fatos": len(copias),
              "relacao": p.get("relacao"), "ontologia_versao": onto["versao"]}
    original = espaco.ler(id_)
    original["teste"] = resumo
    gravar_yaml(caminho, original)
    return resumo
