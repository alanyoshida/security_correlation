"""Roda a descoberta sobre todos os índices bruto-* e grava as propostas.

Lê do Elasticsearch e do Neo4j; não grava nada nos armazenamentos. Escreve só em
propostas/ (e o relatório em proposals/report.yaml).
"""
import time
import tracemalloc

from context import adapt as adaptar
from context.adapt import IndiceDeEntidades
from context.load import bu_e_dono_do_grafo, indice_bruto, ler_indice
from discovery import mappings as mapeamentos, profile as perfil, proposals as propostas, relationships as relacoes
from discovery.workspace import Espaco, gravar_yaml, limites as ler_limites
from ontology import validate as validar


def fontes_brutas(fatos):
    try:
        return sorted(i.removeprefix("bruto-") for i in fatos.chamar("GET", "bruto-*/_mapping"))
    except Exception:  # nenhum índice bruto
        return []


def impacto_de_mapeamento(p, adaptador, docs, indice, onto, grafo):
    """Quantos fatos ganham alvo, quantos achados abertos ganham BU e quantos valores resolvem."""
    impacto = {}
    _, ads = propostas.aplicar_diff(onto, {p["fonte"]: adaptador} if adaptador else {}, p)
    novo = ads[p["fonte"]]
    impacto["valores_resolvidos"] = round(p["evidencia"]["taxa_unica"] * p["evidencia"]["distintos"])
    if not (adaptador or {}).get("fato") or not p["diff"]["adaptador"]["vira_alvo_do_fato"]:
        return {**impacto, "fatos_que_ganham_alvo": 0, "achados_que_ganham_bu": 0}
    antes = adaptar.aplicar(adaptador, docs, indice, onto["versao"])[0]
    depois = adaptar.aplicar(novo, docs, indice, onto["versao"])[0]
    ganharam = [d for a, d in zip(antes, depois) if not a["contexto"].get("alvo") and d["contexto"].get("alvo")]
    com_bu = bu_e_dono_do_grafo(grafo, {d["contexto"]["alvo"]["id"] for d in ganharam})
    abertos = [d for d in ganharam if d["contexto"].get("estado") == "aberto"
               and "bu" in com_bu.get(d["contexto"]["alvo"]["id"], {})]
    return {**impacto, "fatos_que_ganham_alvo": len(ganharam), "achados_que_ganham_bu": len(abertos)}


def descobrir(espaco=None, grafo=None, fatos=None, gravar=True):
    """Devolve (relatório, propostas). Com gravar=True, atualiza os arquivos em propostas/."""
    from context.stores import Fatos, Grafo
    espaco = espaco or Espaco()
    grafo, fatos = grafo or Grafo(), fatos or Fatos()
    inicio = time.perf_counter()
    tracemalloc.start()
    onto = validar.carregar_ontologia(espaco.ontologia)
    adaptadores = validar.carregar_adaptadores(espaco.ontologia)
    limites = ler_limites()
    indice = IndiceDeEntidades.do_grafo(grafo, onto["tipos"])
    uso = relacoes.uso_das_relacoes(grafo)

    relatorio, geradas = {"fontes": {}}, []
    for fonte in fontes_brutas(fatos):
        ad = adaptadores.get(fonte)
        perfis, datas = perfil.perfilar(fatos, indice_bruto(fonte), limites)
        ja = {e["campo"] for e in ((ad or {}).get("entidades") or {}).values()}
        campos, maps = [], []
        for campo, pf in perfis.items():
            r = mapeamentos.classificar(pf, indice, onto["tipos"], limites, ja)
            linha = {"campo": campo, "classe": r["classe"], "distintos": pf["distintos"], "forma": pf["forma"]}
            if r.get("medida"):
                linha.update({"tipo": r["medida"]["tipo"], "taxa": r["medida"]["taxa"],
                              "taxa_unica": r["medida"]["taxa_unica"]})
            for k in ("tipos", "motivo"):
                if r.get(k):
                    linha[k] = r[k]
            campos.append(linha)
            if r["classe"] == mapeamentos.PROPOSTA:
                maps.append(propostas.de_mapeamento(fonte, ad, r, onto, limites))
        docs = ler_indice(fatos, indice_bruto(fonte))
        for p in maps:
            p["impacto"] = impacto_de_mapeamento(p, ad, docs, indice, onto, grafo)
        cands, descartados = relacoes.candidatos(fonte, ad, maps, docs, indice, onto, limites, uso)
        rels = []
        for c in cands:
            sobre = relacoes.sobreposicao(grafo, c["relacao_existente"], c["pares"]) if c["relacao_existente"] \
                else {"existentes": 0, "fontes": []}
            rels.append(propostas.de_relacao(c, datas, onto, limites, sobre))
        relatorio["fontes"][fonte] = {
            "adaptador": bool(ad), "campos": campos,
            "pares": [{"de": c["de"]["campo"], "para": c["para"]["campo"], "suporte": c["suporte"],
                       "relacao_existente": c["relacao_existente"]} for c in cands],
            "pares_descartados": descartados,
        }
        geradas += maps + rels

    por_id = {p["id"]: p for p in geradas}
    for p in geradas:
        erros = propostas.validar_diff(onto, adaptadores, p, por_id)
        if erros:
            p["estado"], p["erros"] = "invalida", erros
        p["assinatura"] = propostas.assinatura(p)
    geradas.sort(key=propostas.chave_de_ordem)
    _, pico = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    relatorio["medidas"] = {"segundos": round(time.perf_counter() - inicio, 2), "memoria_pico_mb": round(pico / 2**20, 1)}
    if gravar:
        geradas = gravar_propostas(espaco, geradas)
        gravar_yaml(espaco.propostas / "report.yaml",
                    {k: v for k, v in relatorio.items() if k != "medidas"})
    relatorio["propostas"] = [p["id"] for p in geradas]
    return relatorio, geradas


def gravar_propostas(espaco, geradas):
    """Grava as novas propostas, mantém julgamentos e testes das pendentes e respeita as decisões.

    Uma proposta aprovada não volta. Uma rejeitada só volta se a assinatura da evidência mudar.
    Pendentes que a descoberta não gerou de novo são retiradas, a não ser que estejam em teste.
    """
    mantidas = []
    vistas = set()
    for p in geradas:
        estado, _ = espaco.onde_esta(p["id"])
        if estado == "aprovadas":
            continue
        if estado == "rejeitadas" and espaco.ler(p["id"]).get("assinatura") == p["assinatura"]:
            continue
        if estado in ("pendentes", "invalidas"):
            anterior = espaco.ler(p["id"])
            p["julgamentos"] = anterior.get("julgamentos") or []
            p["teste"] = anterior.get("teste")
        for outro in ("pendentes", "invalidas"):
            caminho = espaco.propostas / outro / f"{p['id']}.yaml"
            if caminho.exists():
                caminho.unlink()
        destino = "invalidas" if p["estado"] == "invalida" else "pendentes"
        gravar_yaml(espaco.pasta(destino) / f"{p['id']}.yaml", p)
        vistas.add(p["id"])
        mantidas.append(p)
    for estado in ("pendentes", "invalidas"):
        for caminho in sorted((espaco.propostas / estado).glob("*.yaml")) if (espaco.propostas / estado).exists() else []:
            if caminho.stem not in vistas and not (espaco.ler(caminho.stem).get("teste") or {}).get("ativo"):
                caminho.unlink()
    return mantidas
