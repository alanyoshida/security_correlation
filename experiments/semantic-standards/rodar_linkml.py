#!/usr/bin/env python3
"""Segundo teste: a ontologia em LinkML (ver PROTOCOLO-LINKML.md).

Grava resultados/linkml.json. Usa os mesmos dados e os mesmos mutantes do primeiro teste.
Uso: .venv/bin/python rodar_linkml.py
"""
import importlib.metadata as versoes
import json
import statistics
import subprocess
import sys
import time

import rdflib
import yaml
from rdflib import OWL, RDF, RDFS, XSD, Literal, Namespace, URIRef

import gerar_linkml
import gerar_ontologia
import mutantes
import validadores as V
from gerar_linkml import classe_rel, prop
from nomes import AQUI, NS, PROJETO, tipo_en

SEC = Namespace(NS)
ESQUEMA = AQUI / "ontology" / "security.linkml.yaml"
GERADOS = AQUI / "results" / "linkml"
BIN = AQUI / ".venv" / "bin"


# --- conversão do grafo para o que o LinkML espera ----------------------------
def para_json(grafo):
    """O grafo como instância de Container: nós e ligações, com `type` dizendo a classe."""
    nos = [{"id": n["id"], "type": tipo_en(n["tipo"]),
            **{prop(k): v for k, v in n["props"].items() if v is not None}} for n in grafo["nos"]]
    rels = [{"type": classe_rel(a["rel"]), "subject": a["de"], "object": a["para"],
             **{prop(k): v for k, v in a["props"].items() if v is not None}} for a in grafo["arestas"]]
    return {"nodes": nos, "relationships": rels}


def _lit(nome, valor):
    if nome in ("since", "until"):
        return Literal(valor, datatype=XSD.dateTime)
    if nome == "confidence":
        return Literal(str(valor), datatype=XSD.float)
    return Literal(valor)


def para_rdf(grafo):
    """O mesmo conteúdo em RDF, com os IRIs que o gen-shacl usa (classe e slot no prefixo sec:)."""
    g = rdflib.Graph()
    for n in grafo["nos"]:
        s = V.iri(n["id"])
        g.add((s, RDF.type, SEC[tipo_en(n["tipo"])]))
        g.add((s, SEC.id, Literal(n["id"])))
        for k, v in n["props"].items():
            if v is not None:
                g.add((s, SEC[prop(k)], Literal(v)))
    for i, a in enumerate(grafo["arestas"]):
        e = URIRef(f"urn:sec:edge:{i}")
        g.add((e, RDF.type, SEC[classe_rel(a["rel"])]))
        g.add((e, SEC.subject, V.iri(a["de"])))
        g.add((e, SEC.object, V.iri(a["para"])))
        for k, v in a["props"].items():
            if v is not None:
                g.add((e, SEC[prop(k)], _lit(prop(k), v)))
    return g


# --- validadores ---------------------------------------------------------------
_cache = {}


def v6(grafo, onto=None):
    """Validador nativo do LinkML."""
    from linkml.validator import validate
    relatorio = validate(para_json(grafo), str(ESQUEMA), "Container")
    return sorted({r.message[:90] for r in relatorio.results})[:5]


def v7(grafo, onto=None):
    """SHACL gerado pelo gen-shacl, sem regra escrita à mão, executado pelo pySHACL."""
    import pyshacl
    if "shacl" not in _cache:
        _cache["shacl"] = rdflib.Graph().parse(GERADOS / "saida.shacl", format="turtle")
        _cache["owl"] = rdflib.Graph().parse(GERADOS / "saida.owl", format="turtle")
    conforme, rel, _ = pyshacl.validate(para_rdf(grafo), shacl_graph=_cache["shacl"],
                                        ont_graph=_cache["owl"], inference="none")
    if conforme:
        return []
    SH = Namespace("http://www.w3.org/ns/shacl#")
    return sorted({str(o).split("#")[-1] for o in rel.objects(None, SH.sourceConstraintComponent)})


# --- hipóteses ------------------------------------------------------------------
def l1(onto):
    proprias = {"armazenamentos", "escada_de_correlacao", "tipos: armazenamento", "tipos: indice",
                "relacoes: transitiva", "relacoes: armazenamento fatos", "herança: atributos"}
    texto = {"herança: regras", "definicoes"}
    nativo = {"versao": "version", "propriedades_de_aresta": "slots da classe Relationship",
              "tipos: existência": "classes", "tipos: pai": "is_a", "tipos: abstrato": "abstract",
              "tipos: chave": "identifier e unique_keys", "tipos: descricao": "description",
              "relacoes: existência": "classe de associação", "relacoes: de": "slot_usage de subject, com any_of",
              "relacoes: para": "slot_usage de object, com any_of", "relacoes: atributos": "attributes da classe",
              "relacoes: descricao": "description", "herança: niveis_de_origem": "enum"}
    linhas = []
    for l in gerar_ontologia.classificar(onto):
        c = l["construcao"]
        cat = "propria" if c in proprias else "texto" if c in texto else "nativo"
        linhas.append({**l, "categoria": cat, "equivalente": nativo.get(c, "annotations")})

    def parcela(filtro, chave_nativa=True):
        sel = [l for l in linhas if filtro(l)]
        total = sum(l["quantidade"] for l in sel)
        nat = sum(l["quantidade"] for l in sel if l["categoria"] == "nativo"
                  and (chave_nativa or l["construcao"] != "tipos: chave"))
        return {"total": total, "nativo": nat, "parcela": round(nat / total, 4)}

    intrinsecas = sum(l["quantidade"] for l in linhas if l["lida_pelo_codigo"]
                      and l["construcao"] in ("tipos: armazenamento", "tipos: indice", "relacoes: armazenamento fatos"))
    return {"linhas": linhas, "lidas_pelo_codigo": parcela(lambda l: l["lida_pelo_codigo"]),
            "todas": parcela(lambda l: True),
            "sensibilidade_chave_como_propria": {"lidas_pelo_codigo": parcela(lambda l: l["lida_pelo_codigo"], False),
                                                 "todas": parcela(lambda l: True, False)},
            "lidas_sem_equivalente_em_nenhuma_linguagem": intrinsecas}


def l2(onto):
    """Lê o esquema com a biblioteca do LinkML e reconstrói tipos e relações com os nomes originais."""
    from linkml_runtime.utils.schemaview import SchemaView
    sv = SchemaView(str(ESQUEMA))
    arm = {"Graph": "grafo", "Facts": "fatos", "Events": "eventos"}
    pt = {nome: c.title for nome, c in sv.all_classes().items() if c.title}
    anot = lambda c, k: c.annotations[k].value if k in c.annotations else None
    tipos, relacoes = {}, {}
    for nome, c in sv.all_classes().items():
        if nome not in pt:
            continue
        if c.is_a in ("GraphRelationship", "FactRelationship"):
            def lado(slot):
                u = c.slot_usage[slot]
                return [pt[u.range]] if u.range else [pt[x.range] for x in u.any_of]
            spec = {"de": lado("subject"), "para": lado("object")}
            if anot(c, "storage") == "Facts":
                spec["armazenamento"] = "fatos"
            if anot(c, "transitive"):
                spec["transitiva"] = True
            relacoes[pt[nome]] = spec
        else:
            spec = {}
            if c.is_a and c.is_a != "Entity":
                spec["pai"] = pt[c.is_a]
            if c.abstract:
                spec["abstrato"] = True
            if anot(c, "storage"):
                spec["armazenamento"] = arm[anot(c, "storage")]
            for k, destino in (("key_description", "chave"), ("index", "indice")):
                if anot(c, k):
                    spec[destino] = anot(c, k)
            tipos[pt[nome]] = spec
    esp_t = {n: {k: v for k, v in (s or {}).items() if k != "descricao"} for n, s in onto["tipos"].items()}
    esp_r = {r["nome"]: {k: v for k, v in r.items() if k in ("de", "para", "armazenamento", "transitiva")}
             for r in onto["relacoes"]}
    dif = [n for n in set(tipos) | set(esp_t) if tipos.get(n) != esp_t.get(n)]
    dif += [n for n in set(relacoes) | set(esp_r) if relacoes.get(n) != esp_r.get(n)]
    return {"tipos": len(tipos), "relacoes": len(relacoes), "diferencas": sorted(dif),
            "versao_igual": str(sv.schema.version) == onto["versao"]}


def l3(lote):
    matriz, tempos, motivos = {}, {"V6": 0.0, "V7": 0.0}, {}
    for classe, _, grafo in lote:
        for nome, fn in (("V6", v6), ("V7", v7)):
            t = time.perf_counter()
            saida = fn(grafo)
            tempos[nome] += time.perf_counter() - t
            cel = matriz.setdefault(classe, {}).setdefault(nome, {"reprovados": 0, "total": 0})
            cel["total"] += 1
            cel["reprovados"] += bool(saida)
            if saida:
                motivos.setdefault(classe, {}).setdefault(nome, set()).update(saida[:2])
    resumo = {}
    for nome in ("V6", "V7"):
        classes = [c for c in matriz if c.startswith("D")]
        resumo[nome] = {
            "classes_detectadas_por_completo": sum(matriz[c][nome]["reprovados"] == matriz[c][nome]["total"] for c in classes),
            "classes_detectadas_em_parte": sum(0 < matriz[c][nome]["reprovados"] < matriz[c][nome]["total"] for c in classes),
            "mutantes_detectados": sum(matriz[c][nome]["reprovados"] for c in classes),
            "mutantes": sum(matriz[c][nome]["total"] for c in classes),
            "alarmes_falsos": sum(matriz[c][nome]["reprovados"] for c in matriz if c.startswith("N")),
            "controles": sum(matriz[c][nome]["total"] for c in matriz if c.startswith("N")),
            "segundos_no_lote": round(tempos[nome], 1)}
    uniao = sum(all(matriz[c]["V6"]["reprovados"] == matriz[c]["V6"]["total"]
                    or matriz[c]["V7"]["reprovados"] == matriz[c]["V7"]["total"] for _ in [0])
                for c in matriz if c.startswith("D"))
    return {"matriz": matriz, "resumo": resumo, "classes_detectadas_por_V6_ou_V7": uniao,
            "motivos": {c: {n: sorted(v) for n, v in d.items()} for c, d in motivos.items()}}


def l4():
    def medida(texto):
        return {"linhas": texto.count("\n"), "caracteres": len(texto)}
    yml = (AQUI / "ontology/project-ontology-0.1.0.yaml").read_text(encoding="utf-8")
    lk = ESQUEMA.read_text(encoding="utf-8")
    compacto = yaml.safe_dump(yaml.safe_load(lk), allow_unicode=True, sort_keys=False, width=110,
                              default_flow_style=None)
    r = {"yaml": medida(yml), "linkml": medida(lk), "linkml_estilo_compacto": medida(compacto)}
    for k in ("linkml", "linkml_estilo_compacto"):
        r[k]["razao_linhas"] = round(r[k]["linhas"] / r["yaml"]["linhas"], 2)
        r[k]["razao_caracteres"] = round(r[k]["caracteres"] / r["yaml"]["caracteres"], 2)
    return r


def l5(onto):
    GERADOS.mkdir(parents=True, exist_ok=True)
    saida = {}
    for gerador in ("owl", "shacl", "json-schema"):
        p = subprocess.run([str(BIN / f"gen-{gerador}"), str(ESQUEMA)], capture_output=True, text=True)
        (GERADOS / f"saida.{gerador}").write_text(p.stdout, encoding="utf-8")
        saida[gerador] = {"codigo_de_saida": p.returncode, "linhas": p.stdout.count("\n"),
                          "linhas_de_aviso": p.stderr.count("\n")}
    g = rdflib.Graph().parse(GERADOS / "saida.owl", format="turtle")
    classes = {str(c).split("#")[-1] for c in g.subjects(RDF.type, OWL.Class) if str(c).startswith(NS)}
    pais = {str(s).split("#")[-1]: str(o).split("#")[-1] for s, o in g.subject_objects(RDFS.subClassOf)
            if str(s).startswith(NS) and str(o).startswith(NS)}
    esperado = {tipo_en(n): tipo_en((s or {}).get("pai")) for n, s in onto["tipos"].items() if (s or {}).get("pai")}
    faltam = sorted(tipo_en(n) for n in onto["tipos"] if tipo_en(n) not in classes)
    saida["owl_classes_da_ontologia"] = len(onto["tipos"]) - len(faltam)
    saida["owl_classes_faltando"] = faltam
    saida["owl_hierarquia_divergente"] = sorted(k for k, v in esperado.items() if pais.get(k) != v)
    return saida


def l6(grafo):
    tempos = {}
    for nome, fn in (("V6", v6), ("V7", v7)):
        amostras = []
        for _ in range(5):
            t = time.perf_counter()
            fn(grafo)
            amostras.append(time.perf_counter() - t)
        tempos[nome] = {"mediana_s": round(statistics.median(amostras), 3), "min_s": round(min(amostras), 3),
                        "max_s": round(max(amostras), 3)}
    return tempos


def main():
    gerar_linkml.main()
    onto = gerar_ontologia.carregar()
    grafo = json.loads((AQUI / "data/grafo_completo.json").read_text(encoding="utf-8"))
    lote = mutantes.gerar(grafo, onto)
    caminho = AQUI / "results/linkml.json"
    so = set(sys.argv[1:])
    r = json.loads(caminho.read_text(encoding="utf-8")) if so else {}
    r["ambiente"] = {"bibliotecas": {p: versoes.version(p) for p in ("linkml", "linkml-runtime", "pyshacl", "rdflib", "jsonschema")},
                     "mutantes": len(lote), "refeitas_depois": sorted(so)}
    for nome, fn in (("L5", lambda: l5(onto)), ("L1", lambda: l1(onto)), ("L2", lambda: l2(onto)),
                     ("L4", l4), ("L6", lambda: l6(grafo)), ("L3", lambda: l3(lote))):
        if so and nome not in so:
            continue
        t = time.perf_counter()
        r[nome] = fn()
        print(f"{nome} pronto em {time.perf_counter() - t:.1f}s", flush=True)
        caminho.write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("gravado em", caminho)


if __name__ == "__main__":
    main()
