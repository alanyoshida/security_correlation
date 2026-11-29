#!/usr/bin/env python3
"""Roda o experimento inteiro e grava resultados/resultados.json.

Uso: .venv/bin/python rodar.py
Lê dados/grafo_completo.json (exportado do Neo4j só para leitura) e a ontologia do projeto.
Não grava nos bancos nem fora desta pasta.
"""
import importlib.metadata as versoes
import json
import platform
import statistics
import sys
import time

import rdflib
import yaml
from rdflib import OWL, RDF, RDFS

import gerar_ontologia
import mutantes
import validadores as V
from nomes import AQUI, NS, PROJETO, SEMENTE

SEC = rdflib.Namespace(NS)
RES = AQUI / "results"
VALIDADORES = [("V0", V.v0), ("V1", V.v1), ("V2", V.v2), ("V3", V.v3), ("V4a", V.v4a), ("V4b", V.v4b)]


def h1(onto):
    linhas = gerar_ontologia.classificar(onto)

    def parcela(filtro, chave_como_padrao=False):
        sel = [l for l in linhas if filtro(l)]
        total = sum(l["quantidade"] for l in sel)
        padrao = sum(l["quantidade"] for l in sel if l["categoria"] == "padrao"
                     or (chave_como_padrao and l["construcao"] == "tipos: chave"))
        return {"total": total, "padrao": padrao, "parcela": round(padrao / total, 4)}

    por_categoria = {}
    for l in linhas:
        por_categoria[l["categoria"]] = por_categoria.get(l["categoria"], 0) + l["quantidade"]
    return {
        "linhas": linhas, "por_categoria": por_categoria,
        "lidas_pelo_codigo": parcela(lambda l: l["lida_pelo_codigo"]),
        "todas": parcela(lambda l: True),
        "sensibilidade_chave_como_padrao": {
            "lidas_pelo_codigo": parcela(lambda l: l["lida_pelo_codigo"], True),
            "todas": parcela(lambda l: True, True)},
    }


def h2(onto):
    """Lê security.ttl e reconstrói tipos e relações com os nomes originais (rótulo @pt)."""
    g = rdflib.Graph().parse(AQUI / "ontology" / "security.ttl")
    pt = {s: str(o) for s, o in g.subject_objects(RDFS.label) if o.language == "pt"}
    arm = {SEC.Graph: "grafo", SEC.Facts: "fatos", SEC.Events: "eventos"}

    def lado(no):
        if no in pt:
            return [pt[no]]
        return [pt[x] for x in rdflib.collection.Collection(g, g.value(no, OWL.unionOf))]

    tipos = {}
    for c in g.subjects(RDF.type, OWL.Class):
        if c not in pt:
            continue
        spec = {}
        if g.value(c, RDFS.subClassOf):
            spec["pai"] = pt[g.value(c, RDFS.subClassOf)]
        if g.value(c, SEC.abstract):
            spec["abstrato"] = True
        if g.value(c, SEC.storage):
            spec["armazenamento"] = arm[g.value(c, SEC.storage)]
        for prop, chave in ((SEC.keyDescription, "chave"), (SEC["index"], "indice")):
            if g.value(c, prop):
                spec[chave] = str(g.value(c, prop))
        tipos[pt[c]] = spec
    relacoes = {}
    for r in g.subjects(RDF.type, OWL.ObjectProperty):
        spec = {"de": lado(g.value(r, RDFS.domain)), "para": lado(g.value(r, RDFS.range))}
        if arm[g.value(r, SEC.storage)] == "fatos":
            spec["armazenamento"] = "fatos"
        if (r, RDF.type, OWL.TransitiveProperty) in g:
            spec["transitiva"] = True
        relacoes[pt[r]] = spec
    esperado_tipos = {n: {k: v for k, v in (s or {}).items() if k != "descricao"} for n, s in onto["tipos"].items()}
    esperado_rel = {r["nome"]: {k: v for k, v in r.items() if k in ("de", "para", "armazenamento", "transitiva")}
                    for r in onto["relacoes"]}
    dif = [n for n in set(tipos) | set(esperado_tipos) if tipos.get(n) != esperado_tipos.get(n)]
    dif += [n for n in set(relacoes) | set(esperado_rel) if relacoes.get(n) != esperado_rel.get(n)]
    return {"tipos": len(tipos), "relacoes": len(relacoes), "diferencas": sorted(dif),
            "versao_igual": str(g.value(rdflib.URIRef(NS[:-1]), OWL.versionInfo)) == onto["versao"]}


def h3(lote, onto):
    matriz, tempos, motivos = {}, {n: 0.0 for n, _ in VALIDADORES}, {}
    for classe, k, grafo in lote:
        for nome, fn in VALIDADORES:
            t = time.perf_counter()
            saida = fn(grafo, onto)
            tempos[nome] += time.perf_counter() - t
            celula = matriz.setdefault(classe, {}).setdefault(nome, {"reprovados": 0, "total": 0})
            celula["total"] += 1
            celula["reprovados"] += bool(saida)
            if saida and nome in ("V2", "V3", "V1"):
                motivos.setdefault(classe, {}).setdefault(nome, set()).update(saida)
    pureza = [f"{c}#{k}" for c, k, g in lote
              if V.v1(g, onto) != ([c] if c.startswith("D") else [])]
    resumo = {}
    for nome, _ in VALIDADORES:
        classes = [c for c in matriz if c.startswith("D")]
        resumo[nome] = {
            "classes_detectadas_por_completo": sum(matriz[c][nome]["reprovados"] == matriz[c][nome]["total"] for c in classes),
            "classes_detectadas_em_parte": sum(0 < matriz[c][nome]["reprovados"] < matriz[c][nome]["total"] for c in classes),
            "classes": len(classes),
            "mutantes_detectados": sum(matriz[c][nome]["reprovados"] for c in classes),
            "mutantes": sum(matriz[c][nome]["total"] for c in classes),
            "alarmes_falsos": sum(matriz[c][nome]["reprovados"] for c in matriz if c.startswith("N")),
            "controles": sum(matriz[c][nome]["total"] for c in matriz if c.startswith("N")),
            "segundos_no_lote": round(tempos[nome], 2),
        }
    return {"matriz": matriz, "resumo": resumo, "mutantes_impuros_segundo_V1": pureza,
            "motivos": {c: {n: sorted(v) for n, v in d.items()} for c, d in motivos.items()}}


def h4(lote, onto):
    """Num mutante D03, o que a inferência OWL conclui sobre o nó de tipo errado."""
    exemplos = []
    originais = {(a["de"], a["rel"], a["para"]) for a in lote[0][2]["arestas"]}
    for classe, k, grafo in lote:
        if classe != "D03" or len(exemplos) == 3:
            continue
        nova = next(a for a in grafo["arestas"] if (a["de"], a["rel"], a["para"]) not in originais)
        tipo_no = next(n["tipo"] for n in grafo["nos"] if n["id"] == nova["de"])
        antes = {str(t).split("#")[-1] for t in V.para_rdf(grafo, "direta").objects(V.iri(nova["de"]), RDF.type)}
        erros, inferido = V.owl(grafo, False)
        depois = {str(t).split("#")[-1] for t in inferido.objects(V.iri(nova["de"]), RDF.type) if str(t).startswith(NS)}
        erros_disj, _ = V.owl(grafo, True)
        exemplos.append({"relacao": nova["rel"], "tipo_do_no": tipo_no, "tipos_antes": sorted(antes),
                         "tipos_inferidos": sorted(depois - antes), "erros_sem_disjuntas": len(erros),
                         "erros_com_disjuntas": len(erros_disj), "mensagem": (erros_disj or [""])[0][:300]})
    return exemplos


CONSULTAS = {
    "reificacao": """SELECT ?r WHERE { ?e rdf:subject ?r ; rdf:predicate sec:hasAddress ; rdf:object ?a ; sec:since ?s .
        ?a sec:network ?rede ; sec:value ?ip . OPTIONAL { ?e sec:until ?u }
        FILTER (?s <= ?t && (!BOUND(?u) || ?u > ?t)) }""",
    "naria": """SELECT ?r WHERE { ?e sec:from ?r ; sec:relType sec:hasAddress ; sec:to ?a ; sec:since ?s .
        ?a sec:network ?rede ; sec:value ?ip . OPTIONAL { ?e sec:until ?u }
        FILTER (?s <= ?t && (!BOUND(?u) || ?u > ?t)) }""",
    "direta": """SELECT ?r WHERE { ?r sec:hasAddress ?a . ?a sec:network ?rede ; sec:value ?ip . }""",
    "rdf12": """SELECT ?r WHERE { ?e rdf:reifies <<( ?r sec:hasAddress ?a )>> ; sec:since ?s .
        ?a sec:network ?rede ; sec:value ?ip . OPTIONAL { ?e sec:until ?u }
        FILTER (?s <= ?t && (!BOUND(?u) || ?u > ?t)) }""",
}
PREFIXOS = f"PREFIX sec: <{NS}> PREFIX rdf: <{RDF}> PREFIX xsd: <http://www.w3.org/2001/XMLSchema#> "


def h5(grafo, lote):
    import pyoxigraph as ox
    import pyshacl
    cen = json.loads((PROJETO / "data/synthetic/cenario.json").read_text(encoding="utf-8"))
    rede, ip = cen["esperado"]["rede"], cen["ip"]
    perguntas = [("alerta", cen["quando"], [cen["esperado"]["recurso"]]),
                 ("antes", cen["armadilhas"]["antes"]["quando"], [cen["armadilhas"]["antes"]["recurso"]]),
                 ("depois", cen["armadilhas"]["depois"]["quando"], [cen["armadilhas"]["depois"]["recurso"]]),
                 ("intervalo_sem_dono", cen["armadilhas"]["intervalo_sem_dono"], [])]
    duplicado = next(g for c, _, g in lote if c == "N3")
    sem_fonte = next(g for c, _, g in lote if c == "D06")
    saida = {}
    for forma in ("reificacao", "naria", "direta"):
        g = V.para_rdf(grafo, forma)
        respostas = {}
        for nome, quando, esperado in perguntas:
            q = PREFIXOS + CONSULTAS[forma].replace("?rede", f'"{rede}"').replace("?ip", f'"{ip}"') \
                .replace("?t", f'"{quando}"^^xsd:dateTime')
            obtido = sorted(str(l.r) for l in g.query(q))
            respostas[nome] = obtido == sorted(str(V.iri(x)) for x in esperado)
        gd = V.para_rdf(duplicado, forma)
        contagem = {"reificacao": len(set(gd.subjects(RDF.type, RDF.Statement))),
                    "naria": len(set(gd.subjects(RDF.type, SEC.Relationship))),
                    "direta": sum(1 for s, p, o in gd if str(p).startswith(NS) and isinstance(o, rdflib.URIRef)
                                  and (o, SEC.id, None) in gd)}[forma]
        saida[forma] = {"triplas": len(g), "lida_por_rdflib": True, "consulta_temporal": respostas,
                        "ligacoes_recuperadas_de_237": contagem}
    saida["reificacao"]["shacl_core_pega_ligacao_sem_fonte"] = bool(V.v2(sem_fonte, None))
    regras_n = rdflib.Graph().parse(AQUI / "ontology" / "shapes-nary.ttl")
    saida["naria"]["shacl_core_pega_ligacao_sem_fonte"] = not pyshacl.validate(
        V.para_rdf(sem_fonte, "naria"), shacl_graph=regras_n)[0]
    saida["naria"]["shacl_core_aprova_controle"] = pyshacl.validate(V.para_rdf(grafo, "naria"), shacl_graph=regras_n)[0]
    saida["direta"]["shacl_core_pega_ligacao_sem_fonte"] = False  # não há onde guardar a fonte

    texto = V.para_turtle12(grafo)
    (RES / "grafo-rdf12.ttl").write_text(texto, encoding="utf-8")
    r12 = {"bytes": len(texto.encode())}
    try:
        rdflib.Graph().parse(data=texto, format="turtle")
        r12["lida_por_rdflib"] = True
    except Exception as e:  # noqa: BLE001 - o tipo do erro é o resultado
        r12["lida_por_rdflib"] = False
        r12["erro_rdflib"] = f"{type(e).__name__}: {str(e)[:160]}"
    try:
        loja = ox.Store()
        loja.load(texto.encode(), format=ox.RdfFormat.TURTLE)
        r12["lida_por_pyoxigraph"] = True
        r12["triplas"] = len(loja)
        respostas = {}
        for nome, quando, esperado in perguntas:
            q = PREFIXOS + CONSULTAS["rdf12"].replace("?rede", f'"{rede}"').replace("?ip", f'"{ip}"') \
                .replace("?t", f'"{quando}"^^xsd:dateTime')
            obtido = sorted(s["r"].value for s in loja.query(q))
            respostas[nome] = obtido == sorted(str(V.iri(x)) for x in esperado)
        r12["consulta_temporal"] = respostas
        loja2 = ox.Store()
        loja2.load(V.para_turtle12(duplicado).encode(), format=ox.RdfFormat.TURTLE)
        r12["ligacoes_recuperadas_de_237"] = len(list(loja2.query(
            PREFIXOS + "SELECT ?e WHERE { ?e rdf:reifies ?t }")))
    except Exception as e:  # noqa: BLE001
        r12["lida_por_pyoxigraph"] = False
        r12["erro_pyoxigraph"] = f"{type(e).__name__}: {str(e)[:200]}"
    try:
        pyshacl.validate(texto, data_graph_format="turtle", shacl_graph=V._grafo_ttl("shapes-core"))
        r12["validada_por_pyshacl"] = True
    except Exception as e:  # noqa: BLE001
        r12["validada_por_pyshacl"] = False
        r12["erro_pyshacl"] = f"{type(e).__name__}: {str(e)[:160]}"
    saida["rdf12"] = r12
    return saida


def h6():
    def medida(*caminhos):
        textos = [p.read_text(encoding="utf-8") for p in caminhos]
        return {"linhas": sum(t.count("\n") for t in textos), "caracteres": sum(len(t) for t in textos)}

    o = AQUI / "ontology"
    yaml_ = medida(AQUI / "ontology/project-ontology-0.1.0.yaml")
    partes = {"yaml": yaml_, "turtle_vocabulario": medida(o / "security.ttl"),
              "shacl_core": medida(o / "shapes-core.ttl"), "shacl_sparql": medida(o / "shapes-sparql.ttl"),
              "turtle_mais_shacl": medida(o / "security.ttl", o / "shapes-core.ttl", o / "shapes-sparql.ttl")}
    for nome in ("turtle_vocabulario", "turtle_mais_shacl"):
        partes[nome]["razao_linhas"] = round(partes[nome]["linhas"] / yaml_["linhas"], 2)
        partes[nome]["razao_caracteres"] = round(partes[nome]["caracteres"] / yaml_["caracteres"], 2)
    fonte = (AQUI / "validadores.py").read_text(encoding="utf-8")
    corpo = fonte.split("def v1(")[1].split("# --- Conversão")[0]
    partes["python_estendido_v1"] = {"linhas": corpo.count("\n") + 1, "caracteres": len(corpo)}
    return partes


def h7(grafo, onto):
    tempos = {}
    for nome, fn in (("V1", V.v1), ("V2", V.v2), ("V3", V.v3)):
        amostras = []
        for _ in range(5):
            t = time.perf_counter()
            fn(grafo, onto)
            amostras.append(time.perf_counter() - t)
        tempos[nome] = {"mediana_s": round(statistics.median(amostras), 4), "min_s": round(min(amostras), 4),
                        "max_s": round(max(amostras), 4)}
    return tempos


def h8():
    comentarios = lambda t: sum(1 for l in t.splitlines() if l.strip().startswith("#"))
    ttl = (AQUI / "ontology/security.ttl").read_text(encoding="utf-8")
    yml = (AQUI / "ontology/project-ontology-0.1.0.yaml").read_text(encoding="utf-8")
    g = rdflib.Graph().parse(data=ttl, format="turtle")
    g.add((SEC.linksComputeDatabase, RDF.type, OWL.ObjectProperty))
    ttl_lib = g.serialize(format="turtle")
    dados = yaml.safe_load(yml)
    dados["relacoes"].append({"nome": "LIGA_COMPUTACAO_BANCO", "de": ["Computacao"], "para": ["Banco"]})
    yml_lib = yaml.safe_dump(dados, allow_unicode=True, sort_keys=False)
    ttl_txt = ttl + "\nsec:linksComputeDatabase a owl:ObjectProperty ;\n    rdfs:domain sec:Compute ;\n    rdfs:range sec:Database .\n"
    marcador = "  # --- Aprovadas por proposta ---"
    yml_txt = yml.replace(marcador, marcador + "\n  - nome: LIGA_COMPUTACAO_BANCO\n    de: [Computacao]\n    para: [Banco]", 1)
    rdflib.Graph().parse(data=ttl_txt, format="turtle")
    yaml.safe_load(yml_txt)
    mesmas = lambda a, b: sum(1 for l in a.splitlines() if l in set(b.splitlines()))
    return {
        "turtle": {"comentarios_antes": comentarios(ttl), "apos_biblioteca_rdflib": comentarios(ttl_lib),
                   "apos_acrescimo_textual": comentarios(ttl_txt),
                   "linhas_originais_preservadas_pela_biblioteca": f"{mesmas(ttl, ttl_lib)} de {len(ttl.splitlines())}"},
        "yaml": {"comentarios_antes": comentarios(yml), "apos_biblioteca_pyyaml": comentarios(yml_lib),
                 "apos_acrescimo_textual": comentarios(yml_txt),
                 "linhas_originais_preservadas_pela_biblioteca": f"{mesmas(yml, yml_lib)} de {len(yml.splitlines())}"},
    }


def main():
    RES.mkdir(exist_ok=True)
    gerar_ontologia.main()
    onto = gerar_ontologia.carregar()
    grafo = json.loads((AQUI / "data/grafo_completo.json").read_text(encoding="utf-8"))
    lote = mutantes.gerar(grafo, onto)
    r = {
        "ambiente": {"python": platform.python_version(), "semente": SEMENTE,
                     "bibliotecas": {p: versoes.version(p) for p in ("rdflib", "pyshacl", "owlrl", "pyoxigraph", "PyYAML")},
                     "grafo": {"nos": len(grafo["nos"]), "arestas": len(grafo["arestas"])},
                     "ontologia_versao": onto["versao"], "mutantes": len(lote)},
    }
    so = set(sys.argv[1:])  # ex.: rodar.py H2 H4 refaz só essas e mantém o resto do arquivo
    if so:
        r = json.loads((RES / "resultados.json").read_text(encoding="utf-8"))
        r.setdefault("ambiente", {})["refeitas_depois"] = sorted(set(r["ambiente"].get("refeitas_depois", [])) | so)
    for nome, fn in (("H1", lambda: h1(onto)), ("H2", lambda: h2(onto)), ("H3", lambda: h3(lote, onto)),
                     ("H4", lambda: h4(lote, onto)), ("H5", lambda: h5(grafo, lote)), ("H6", h6),
                     ("H7", lambda: h7(grafo, onto)), ("H8", h8)):
        if so and nome not in so:
            continue
        t = time.perf_counter()
        r[nome] = fn()
        print(f"{nome} pronto em {time.perf_counter() - t:.1f}s", flush=True)
    (RES / "resultados.json").write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("gravado em", RES / "resultados.json")


if __name__ == "__main__":
    main()
