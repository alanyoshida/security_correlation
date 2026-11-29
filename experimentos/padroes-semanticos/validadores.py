"""Os validadores comparados (V0 a V4) e a conversão do grafo para RDF."""
from datetime import datetime
from urllib.parse import quote

import rdflib
from rdflib import RDF, XSD, Literal, Namespace, URIRef

from nomes import AQUI, NS, prop_en, rel_en, tipo_en

SEC = Namespace(NS)
ONT = AQUI / "ontologia"
ERRO_OWL = URIRef("http://www.daml.org/2002/03/agents/agent-ont#ErrorMessage")


# --- V0: o que o projeto verifica hoje (tests/test_ontologia_e_gerador.py) ----
def _ancestrais(tipos, nome):
    cadeia = []
    while nome:
        cadeia.append(nome)
        nome = (tipos.get(nome) or {}).get("pai")
    return cadeia


def _compativel(tipos, tipo, permitidos):  # igual a ontologia.validar.compativel
    return any(p in _ancestrais(tipos, tipo) or tipo in _ancestrais(tipos, p) for p in permitidos)


def v0(grafo, onto):
    """Cópia fiel das asserções de test_segue_a_ontologia. Uma exceção conta como reprovação."""
    tipos = onto["tipos"]
    relacoes = {r["nome"]: r for r in onto["relacoes"]}
    try:
        tipo_do_no = {n["id"]: n["tipo"] for n in grafo["nos"]}
        for no in grafo["nos"]:
            assert no["tipo"] in tipos
            assert not tipos[no["tipo"]].get("abstrato")
        for a in grafo["arestas"]:
            rel = relacoes[a["rel"]]
            assert _compativel(tipos, tipo_do_no[a["de"]], rel["de"])
            assert _compativel(tipos, tipo_do_no[a["para"]], rel["para"])
            assert "fonte" in a["props"]
            assert "desde" in a["props"]
    except (AssertionError, KeyError):
        return ["reprovado"]
    return []


# --- V1: Python estendido, uma verificação por classe de defeito --------------
def _data(valor):
    try:
        return datetime.strptime(valor, "%Y-%m-%dT%H:%M:%SZ")
    except (TypeError, ValueError):
        return None


def v1(grafo, onto):
    """Devolve os códigos das classes de defeito encontradas."""
    tipos = onto["tipos"]
    relacoes = {r["nome"]: r for r in onto["relacoes"]}
    achados = set()
    tipo_do_no = {n["id"]: n["tipo"] for n in grafo["nos"]}
    aceita = lambda t, permitidos: t in tipos and any(p in _ancestrais(tipos, t) for p in permitidos)
    digests = {}
    for n in grafo["nos"]:
        t, p = n["tipo"], n["props"]
        if t not in tipos:
            achados.add("D01")
            continue
        if tipos[t].get("abstrato"):
            achados.add("D02")
        if (t == "Imagem" and not p.get("digest")) or (t == "EnderecoRede" and not (p.get("rede") and p.get("valor"))):
            achados.add("D11")
        if t == "Imagem" and p.get("digest"):
            digests.setdefault(p["digest"], []).append(n["id"])
        if t == "Escopo" and p.get("nivel") not in ("organizacao", "agrupador", "escopo"):
            achados.add("D16")
    if any(len(v) > 1 for v in digests.values()):
        achados.add("D12")
    com_escopo, enderecos = set(), {}
    for a in grafo["arestas"]:
        rel, p = relacoes.get(a["rel"]), a["props"]
        if rel is None:
            achados.add("D05")
        elif rel.get("armazenamento") == "fatos":
            achados.add("D15")
        elif a["de"] in tipo_do_no and a["para"] in tipo_do_no:
            td, tp = tipo_do_no[a["de"]], tipo_do_no[a["para"]]
            if td in tipos and not aceita(td, rel["de"]):
                achados.add("D03")
            if tp in tipos and not aceita(tp, rel["para"]):
                achados.add("D04")
        if a["de"] not in tipo_do_no or a["para"] not in tipo_do_no:
            achados.add("D10")
        if "fonte" not in p:
            achados.add("D06")
        if "desde" not in p:
            achados.add("D07")
        elif _data(p["desde"]) is None:
            achados.add("D09")
        elif p.get("ate") and _data(p["ate"]) and _data(p["ate"]) <= _data(p["desde"]):
            achados.add("D08")
        if "confianca" in p and not 0 <= p["confianca"] <= 1:
            achados.add("D14")
        elif p.get("fonte") == "inferido" and "confianca" not in p:
            achados.add("D13")
        if a["rel"] == "ACESSA" and p.get("nivel") not in ("leitura", "escrita", "administracao"):
            achados.add("D16")
        if a["rel"] == "ESTA_EM":
            com_escopo.add(a["de"])
        if a["rel"] == "TEM_ENDERECO" and _data(p.get("desde")):
            enderecos.setdefault(a["para"], []).append((a["de"], _data(p["desde"]), _data(p.get("ate"))))
    for n in grafo["nos"]:
        if aceita(n["tipo"], ["Recurso", "Identidade"]) and n["id"] not in com_escopo:
            achados.add("D17")
    for usos in enderecos.values():
        for i, (r1, s1, u1) in enumerate(usos):
            for r2, s2, u2 in usos[i + 1:]:
                if r1 != r2 and (u2 is None or s1 < u2) and (u1 is None or s2 < u1):
                    achados.add("D18")
    return sorted(achados)


# --- Conversão para RDF -------------------------------------------------------
def iri(ident):
    return URIRef("urn:sec:" + quote(str(ident), safe=""))


def _literal(nome, valor):
    if nome in ("desde", "ate"):
        return Literal(valor, datatype=XSD.dateTime)
    if nome == "confianca":
        return Literal(str(valor), datatype=XSD.decimal)
    return Literal(valor)


def _nos(g, grafo):
    for n in grafo["nos"]:
        s = iri(n["id"])
        g.add((s, RDF.type, SEC[tipo_en(n["tipo"])]))
        g.add((s, SEC.id, Literal(n["id"])))
        for k, v in n["props"].items():
            if v is not None:
                g.add((s, SEC[prop_en(k)], Literal(v)))


def para_rdf(grafo, forma="reificacao"):
    """forma: "reificacao" (tripla direta + rdf:Statement), "naria" (a ligação vira nó,
    sem tripla direta) ou "direta" (só a tripla, sem metadados)."""
    g = rdflib.Graph()
    g.bind("sec", SEC)
    _nos(g, grafo)
    for i, a in enumerate(grafo["arestas"]):
        s, p, o = iri(a["de"]), SEC[rel_en(a["rel"])], iri(a["para"])
        e = URIRef(f"urn:sec:edge:{i}")
        if forma != "naria":
            g.add((s, p, o))
        if forma == "direta":
            continue
        if forma == "reificacao":
            g.add((e, RDF.type, RDF.Statement))
            g.add((e, RDF.subject, s))
            g.add((e, RDF.predicate, p))
            g.add((e, RDF.object, o))
        else:
            g.add((e, RDF.type, SEC.Relationship))
            g.add((e, SEC["from"], s))
            g.add((e, SEC.relType, p))
            g.add((e, SEC.to, o))
        for k, v in a["props"].items():
            if v is not None:
                g.add((e, SEC[prop_en(k)], _literal(k, v)))
    return g


def para_turtle12(grafo):
    """Turtle do RDF 1.2: cada ligação é uma tripla anotada por um reificador."""
    g = rdflib.Graph()
    _nos(g, grafo)
    linhas = [g.serialize(format="nt")]
    for i, a in enumerate(grafo["arestas"]):
        s, p, o = iri(a["de"]), SEC[rel_en(a["rel"])], iri(a["para"])
        anot = " ; ".join(f"<{SEC[prop_en(k)]}> {_literal(k, v).n3()}" for k, v in a["props"].items() if v is not None)
        linhas.append(f"<{s}> <{p}> <{o}> ~ <urn:sec:edge:{i}> {{| {anot} |}} .")
    return "\n".join(linhas) + "\n"


# --- V2 e V3: SHACL -----------------------------------------------------------
_cache = {}


def _grafo_ttl(*nomes):
    if nomes not in _cache:
        g = rdflib.Graph()
        for nome in nomes:
            g.parse(ONT / f"{nome}.ttl")
        _cache[nomes] = g
    return _cache[nomes]


def shacl(grafo, com_sparql):
    import pyshacl
    regras = _grafo_ttl("shapes-core", "shapes-sparql") if com_sparql else _grafo_ttl("shapes-core")
    conforme, relatorio, _ = pyshacl.validate(
        para_rdf(grafo), shacl_graph=regras, ont_graph=_grafo_ttl("security"), inference="none")
    if conforme:
        return []
    SH = Namespace("http://www.w3.org/ns/shacl#")
    return sorted({str(o).split("#")[-1] for o in relatorio.objects(None, SH.sourceConstraintComponent)})


def v2(grafo, onto):
    return shacl(grafo, com_sparql=False)


def v3(grafo, onto):
    return shacl(grafo, com_sparql=True)


# --- V4: inferência OWL -------------------------------------------------------
def owl(grafo, com_disjuntas):
    """Fecho OWL RL. Devolve (mensagens de inconsistência, grafo inferido)."""
    import owlrl
    g = para_rdf(grafo, "direta")
    for t in _grafo_ttl("security", "disjoint") if com_disjuntas else _grafo_ttl("security"):
        g.add(t)
    owlrl.DeductiveClosure(owlrl.OWLRL_Semantics).expand(g)
    erros = [str(g.value(e, URIRef(str(ERRO_OWL).replace("ErrorMessage", "error")))) for e in g.subjects(RDF.type, ERRO_OWL)]
    return erros, g


def v4a(grafo, onto):
    return owl(grafo, False)[0]


def v4b(grafo, onto):
    return owl(grafo, True)[0]
