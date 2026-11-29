"""Carrega os dados no Neo4j e no Elasticsearch.

A carga completa lê o grafo de inventário, a planilha, os incidentes, os riscos
e as fontes brutas. Cada fonte bruta vai para o índice bruto-<fonte>; as que
têm adaptador em ontology/adapters/ viram fatos e arestas pelo adaptador.
A cascata de dono e BU é aplicada e gravada nos dois armazenamentos.
A carga completa substitui o que havia antes.

recarregar_fonte reprocessa uma fonte só, sem apagar as outras (opção --fonte).

Uso: python3 -m context.load [--origem data/synthetic] [--ontologia DIR] [--fonte FONTE]
"""
import argparse
import csv
import json
import sys
from pathlib import Path

from context import cascade as cascata
from context.adapt import IndiceDeEntidades, aplicar
from context.stores import Fatos, Grafo
from ontology import validate as validar

LOTE = 500

MAPEAMENTO_DE_FATOS = {
    "dynamic": True,
    "properties": {
        "@timestamp": {"type": "date"},
        "titulo": {"type": "text"},
        "descricao": {"type": "text"},
        "resolucao": {"type": "text"},
        "tecnica": {"type": "keyword"},
        "severidade": {"type": "keyword"},
        "event": {"properties": {"dataset": {"type": "keyword"}}},
        "vulnerability": {"properties": {"id": {"type": "keyword"}, "severity": {"type": "keyword"}}},
        "cloud": {"properties": {"provider": {"type": "keyword"},
                                 "account": {"properties": {"id": {"type": "keyword"}}}}},
        "contexto": {"properties": {
            "id": {"type": "keyword"}, "tipo": {"type": "keyword"}, "estado": {"type": "keyword"},
            "fonte": {"type": "keyword"}, "estado_carga": {"type": "keyword"},
            "proposta": {"type": "keyword"}, "original": {"type": "keyword"},
            "bu": {"type": "keyword"}, "dono": {"type": "keyword"},
            "nivel_de_origem_bu": {"type": "keyword"}, "nivel_de_origem_dono": {"type": "keyword"},
            "alvo": {"properties": {"id": {"type": "keyword"}, "tipo": {"type": "keyword"},
                                    "nome": {"type": "keyword"}}},
        }},
    },
}


def ler(origem):
    origem = Path(origem)
    dados = {n: json.loads((origem / f"{n}.json").read_text(encoding="utf-8"))
             for n in ("grafo", "incidentes", "riscos")}
    with open(origem / "planilha_bus.csv", encoding="utf-8") as f:
        dados["planilha"] = list(csv.DictReader(f))
    dados["brutos"] = {c.stem: json.loads(c.read_text(encoding="utf-8"))
                       for c in sorted((origem / "brutos").glob("*.json"))}
    return dados


def em_lotes(itens):
    for i in range(0, len(itens), LOTE):
        yield itens[i:i + LOTE]


def indice_bruto(fonte):
    return f"bruto-{fonte}"


def aplicar_cascata(grafo_dados, planilha, tipos):
    """Devolve os resultados da cascata e os nós e arestas de BU e dono que ela cria."""
    escopos = {n["id"]: {"nome": n["props"]["nome"], "nivel": n["props"]["nivel"], "pai": None}
               for n in grafo_dados["nos"] if n["tipo"] == "Escopo"}
    escopo_do_recurso = {}
    for a in grafo_dados["arestas"]:
        if a["rel"] == "FILHO_DE":
            escopos[a["de"]]["pai"] = a["para"]
        elif a["rel"] == "ESTA_EM":
            escopo_do_recurso[a["de"]] = a["para"]
    recursos = [{"id": n["id"], "nome": n["props"]["nome"], "escopo": escopo_do_recurso[n["id"]]}
                for n in grafo_dados["nos"] if "Recurso" in validar.ancestrais(tipos, n["tipo"])]
    resolvidos, pendencias = cascata.resolver(recursos, escopos, planilha)
    executa = [(a["de"], a["para"]) for a in grafo_dados["arestas"] if a["rel"] == "EXECUTA"]
    construida = [(a["de"], a["para"]) for a in grafo_dados["arestas"] if a["rel"] == "CONSTRUIDA_DE"]
    derivados, pendencias_do_codigo = cascata.derivar_por_execucao(resolvidos, executa, construida)
    pendencias.update(pendencias_do_codigo)

    from synthetic.generate import id_bu  # mesma regra de id usada nos riscos
    nos, arestas = {}, []
    for entidade_id, resultado in {**resolvidos, **derivados}.items():
        for atributo, rel, tipo in (("bu", "PERTENCE_A", "BU"), ("dono", "TEM_DONO", "Responsavel")):
            entrada = resultado.get(atributo)
            if not entrada:
                continue
            derivado = entrada["nivel_de_origem"] == "execucao"
            for valor in cascata.valores(entrada):
                alvo = id_bu(valor) if atributo == "bu" else valor
                nos[alvo] = {"id": alvo, "tipo": tipo, "props": {"nome": valor}}
                arestas.append({"de": entidade_id, "rel": rel, "para": alvo, "props": {
                    "fonte": "derivado_da_execucao" if derivado else "planilha",
                    "desde": f"{entrada['atualizado_em']}T00:00:00Z",
                    "ate": None,
                    "nivel_de_origem": entrada["nivel_de_origem"],
                }})
    return resolvidos, derivados, pendencias, list(nos.values()), arestas


def criar_arestas(grafo, arestas):
    por_rel = {}
    for a in arestas:
        por_rel.setdefault(a["rel"], []).append(a)
    for rel, linhas in por_rel.items():
        for lote in em_lotes(linhas):
            grafo.cypher(
                "UNWIND $linhas AS l MATCH (a:Entidade {id: l.de}), (b:Entidade {id: l.para}) "
                f"CREATE (a)-[r:`{rel}`]->(b) SET r = l.props", linhas=lote)


def carregar_grafo(grafo, nos, arestas, tipos):
    grafo.cypher("MATCH (n:Entidade) DETACH DELETE n")
    grafo.cypher("CREATE CONSTRAINT entidade_id IF NOT EXISTS FOR (n:Entidade) REQUIRE n.id IS UNIQUE")
    grafo.cypher("CREATE INDEX endereco_valor IF NOT EXISTS FOR (n:EnderecoRede) ON (n.valor)")
    por_tipo = {}
    for no in nos:
        por_tipo.setdefault(no["tipo"], []).append({"id": no["id"], "props": {**no["props"], "tipo": no["tipo"]}})
    for tipo, linhas in por_tipo.items():
        # Cada nó recebe o rótulo do seu tipo e os de todos os ancestrais, para que
        # um padrão possa pedir "Recurso" e encontrar um Workload.
        rotulos = ":".join(f"`{t}`" for t in validar.ancestrais(tipos, tipo))
        for lote in em_lotes(linhas):
            grafo.cypher(f"UNWIND $linhas AS l MERGE (n:Entidade {{id: l.id}}) SET n += l.props SET n:{rotulos}",
                         linhas=lote)
    criar_arestas(grafo, arestas)


def carregar_brutos(fatos, brutos):
    contagem = {}
    for fonte, docs in brutos.items():
        indice = indice_bruto(fonte)
        fatos.chamar("DELETE", f"{indice}?ignore_unavailable=true")
        # carga.ordem é metadado da carga (não é campo da fonte): dá a ordem de leitura.
        fatos.chamar("PUT", indice, {"mappings": {"dynamic": True, "properties": {
            "carga": {"properties": {"ordem": {"type": "long"}}}}}})
        numerados = [{**d, "carga": {"ordem": i}} for i, d in enumerate(docs)]
        contagem[indice] = fatos.gravar_em_lote(
            indice, numerados, lambda d: f"{d['carga']['ordem']:06d}") if docs else 0
    return contagem


def ler_indice(fatos, indice, consulta=None, lote=1000):
    """Todos os documentos de um índice, em ordem de inserção."""
    docs, depois = [], None
    while True:
        corpo = {"size": lote, "sort": [{"carga.ordem": "asc"}], "query": consulta or {"match_all": {}}}
        if depois:
            corpo["search_after"] = depois
        hits = fatos.chamar("POST", f"{indice}/_search", corpo)["hits"]["hits"]
        docs += [{k: v for k, v in h["_source"].items() if k != "carga"} for h in hits]
        if len(hits) < lote:
            return docs
        depois = hits[-1]["sort"]


def indice_do_fato(onto, tipo):
    return onto["tipos"][validar.ancestrais(onto["tipos"], tipo)[-1]]["indice"]


def aplicar_adaptadores(onto, adaptadores, brutos, indice, marca=None):
    """Fatos por índice, arestas e pendências de todas as fontes com adaptador."""
    por_indice, arestas, pendencias = {}, [], {}
    for fonte, ad in sorted(adaptadores.items()):
        docs = brutos.get(fonte, [])
        fatos_, arestas_, pend = aplicar(ad, docs, indice, onto["versao"], marca)
        if ad.get("fato"):
            por_indice.setdefault(indice_do_fato(onto, ad["fato"]["tipo"]), []).extend(fatos_)
        arestas += arestas_
        pendencias.update(pend)
    return por_indice, arestas, pendencias


def enriquecer(docs, resolvidos):
    """Grava dono e BU (e o nível de onde vieram) em cada fato, pelo ID do alvo."""
    for doc in docs:
        alvo = (doc["contexto"].get("alvo") or {}).get("id")
        resultado = resolvidos.get(alvo, {}) if isinstance(alvo, str) else {}
        for atributo in cascata.ATRIBUTOS:
            if atributo in resultado:
                lista = cascata.valores(resultado[atributo])
                doc["contexto"][atributo] = lista[0] if len(lista) == 1 else lista
                doc["contexto"][f"nivel_de_origem_{atributo}"] = resultado[atributo]["nivel_de_origem"]
    return docs


def id_do_fato(doc):
    c = doc["contexto"]
    return f"{c['id']}~{c['proposta']}" if c.get("estado_carga") == "em_teste" else c["id"]


def carregar_fatos(fatos, por_indice, onto):
    contagem = {}
    for raiz in ("Achado", "Incidente", "Risco"):
        indice = onto["tipos"][raiz]["indice"]
        fatos.chamar("DELETE", f"{indice}?ignore_unavailable=true")
        fatos.chamar("PUT", indice, {"mappings": MAPEAMENTO_DE_FATOS})
        docs = por_indice.get(indice, [])
        contagem[indice] = fatos.gravar_em_lote(indice, docs, id_do_fato) if docs else 0
    return contagem


def carregar(origem="data/synthetic", grafo=None, fatos=None, ontologia=None):
    onto = validar.carregar_ontologia(ontologia)
    adaptadores = validar.carregar_adaptadores(ontologia)
    tipos = onto["tipos"]
    dados = ler(origem)
    grafo, fatos = grafo or Grafo(), fatos or Fatos()

    resolvidos, derivados, pendencias, nos_extra, arestas_extra = aplicar_cascata(
        dados["grafo"], dados["planilha"], tipos)
    nos = dados["grafo"]["nos"] + nos_extra
    indice = IndiceDeEntidades.de_arquivo(nos, tipos)
    por_indice, arestas_ad, pendencias_ad = aplicar_adaptadores(onto, adaptadores, dados["brutos"], indice)
    pendencias.update(pendencias_ad)
    por_indice.setdefault(onto["tipos"]["Incidente"]["indice"], []).extend(dados["incidentes"])
    por_indice.setdefault(onto["tipos"]["Risco"]["indice"], []).extend(dados["riscos"])
    for docs in por_indice.values():
        enriquecer(docs, {**resolvidos, **derivados})

    carregar_grafo(grafo, nos, dados["grafo"]["arestas"] + arestas_extra + arestas_ad, tipos)
    contagem_brutos = carregar_brutos(fatos, dados["brutos"])
    contagem_fatos = carregar_fatos(fatos, por_indice, onto)
    Path(origem, "pendencias.json").write_text(
        json.dumps(pendencias, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    no_banco = grafo.cypher(
        "MATCH (n:Entidade) WITH count(n) AS nos MATCH ()-[r]->() RETURN nos, count(r) AS arestas")[0]
    resumo = {
        "ontologia_versao": onto["versao"],
        "arquivos": {"nos": len(dados["grafo"]["nos"]), "arestas": len(dados["grafo"]["arestas"])},
        "derivados_da_planilha": {"nos": len(nos_extra), "arestas": len(arestas_extra)},
        "arestas_de_adaptadores": len(arestas_ad),
        "neo4j": no_banco,
        "elasticsearch": {i: fatos.chamar("GET", f"{i}/_count")["count"]
                          for i in {**contagem_fatos, **contagem_brutos}},
        "arquivos_de_fatos": contagem_fatos,
        "brutos": contagem_brutos,
        "cascata": {a: cascata.resumo_por_nivel(resolvidos, a) for a in cascata.ATRIBUTOS},
        "derivado_da_execucao": {a: sum(1 for r in derivados.values() if a in r) for a in cascata.ATRIBUTOS},
        "pendencias": {k: len(v) for k, v in pendencias.items()},
    }
    esperado = {"nos": len(nos), "arestas": len(dados["grafo"]["arestas"]) + len(arestas_extra) + len(arestas_ad)}
    resumo["confere"] = no_banco == esperado and resumo["elasticsearch"] == {**contagem_fatos, **contagem_brutos}
    return resumo


def bu_e_dono_do_grafo(grafo, ids):
    """Resultado da cascata lido das arestas definitivas do grafo, no formato de cascata.resolver."""
    linhas = grafo.cypher(
        "MATCH (n:Entidade)-[r:PERTENCE_A|TEM_DONO]->(b:Entidade) WHERE n.id IN $ids AND r.estado IS NULL "
        "RETURN n.id AS id, type(r) AS rel, b.nome AS valor, r.nivel_de_origem AS nivel ORDER BY valor",
        ids=sorted(ids))
    resultado = {}
    for l in linhas:
        atributo = "bu" if l["rel"] == "PERTENCE_A" else "dono"
        entrada = resultado.setdefault(l["id"], {}).setdefault(
            atributo, {"valores": [], "nivel_de_origem": l["nivel"]})
        entrada["valores"].append(l["valor"])
    return resultado


def recarregar_fonte(fonte, grafo=None, fatos=None, ontologia=None, proposta=None):
    """Reprocessa só uma fonte: apaga as arestas e os fatos dela e reaplica o adaptador vigente.

    Os dados de outras fontes não são tocados. Dados em teste de outras propostas
    da mesma fonte também ficam; os da proposta informada são substituídos.
    """
    onto = validar.carregar_ontologia(ontologia)
    ad = validar.carregar_adaptadores(ontologia).get(fonte)
    grafo, fatos = grafo or Grafo(), fatos or Fatos()
    grafo.cypher("MATCH ()-[r]->() WHERE r.fonte = $fonte AND (r.estado IS NULL OR r.proposta = $p) DELETE r",
                 fonte=fonte, p=proposta)
    filtro = {"bool": {"filter": [{"term": {"contexto.fonte": fonte}}], "should": [
        {"bool": {"must_not": {"exists": {"field": "contexto.estado_carga"}}}},
        {"term": {"contexto.proposta": proposta or "-"}}], "minimum_should_match": 1}}
    indices = sorted({t["indice"] for t in onto["tipos"].values() if (t or {}).get("indice")})
    for indice in indices:
        fatos.chamar("POST", f"{indice}/_delete_by_query?refresh=true&ignore_unavailable=true",
                     {"query": filtro})
    if not ad:
        return {"fonte": fonte, "arestas": 0, "fatos": 0}
    docs = ler_indice(fatos, indice_bruto(fonte))
    indice = IndiceDeEntidades.do_grafo(grafo, onto["tipos"])
    novos, arestas, pendencias = aplicar(ad, docs, indice, onto["versao"])
    criar_arestas(grafo, arestas)
    if novos:
        alvos = {f["contexto"]["alvo"]["id"] for f in novos if f["contexto"].get("alvo")}
        enriquecer(novos, bu_e_dono_do_grafo(grafo, alvos))
        fatos.gravar_em_lote(indice_do_fato(onto, ad["fato"]["tipo"]), novos, id_do_fato)
    return {"fonte": fonte, "arestas": len(arestas), "fatos": len(novos),
            "pendencias": {k: len(v) for k, v in pendencias.items()}}


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--origem", default="data/synthetic")
    p.add_argument("--ontologia", default=None, help="diretório da ontologia (padrão: ontologia/)")
    p.add_argument("--fonte", default=None, help="reprocessa só esta fonte")
    args = p.parse_args()
    if args.fonte:
        print(json.dumps(recarregar_fonte(args.fonte, ontologia=args.ontologia), ensure_ascii=False, indent=1))
        return 0
    resumo = carregar(args.origem, ontologia=args.ontologia)
    print(json.dumps(resumo, ensure_ascii=False, indent=1))
    return 0 if resumo["confere"] else 1


if __name__ == "__main__":
    sys.exit(main())
