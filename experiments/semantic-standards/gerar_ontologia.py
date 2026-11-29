#!/usr/bin/env python3
"""Lê ontologia/ontologia.yaml do projeto e escreve a mesma ontologia em padrões W3C.

Saídas em ontologia/:
  security.ttl      vocabulário em RDFS e OWL (classes, relações, anotações próprias)
  disjoint.ttl      classes disjuntas, usadas só no teste de inferência OWL
  shapes-core.ttl   regras em SHACL Core
As regras que precisam de SPARQL ficam em shapes-sparql.ttl, escrito à mão.

Também classifica cada construção do YAML para a hipótese H1.
"""
import json

import yaml

from nomes import AQUI, ARMAZENAMENTOS, NS, PROJETO, prop_en, rel_en, tipo_en

SAIDA = AQUI / "ontology"
PREFIXOS = f"""@prefix sec:  <{NS}> .
@prefix owl:  <http://www.w3.org/2002/07/owl#> .
@prefix rdf:  <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix sh:   <http://www.w3.org/ns/shacl#> .
@prefix xsd:  <http://www.w3.org/2001/XMLSchema#> .
"""
NIVEIS_DE_ESCOPO = ["organizacao", "agrupador", "escopo"]
NIVEIS_DE_ACESSO = ["leitura", "escrita", "administracao"]
CHAVES_DE_NO = {"Imagem": ["digest"], "EnderecoRede": ["rede", "valor"], "Repo": ["url"]}


def texto(valor):
    return json.dumps(" ".join(str(valor).split()), ensure_ascii=False)


def carregar():
    return yaml.safe_load((AQUI / "ontology" / "project-ontology-0.1.0.yaml").read_text(encoding="utf-8"))


def uniao(tipos):
    if len(tipos) == 1:
        return f"sec:{tipo_en(tipos[0])}"
    return "[ a owl:Class ; owl:unionOf ( " + " ".join(f"sec:{tipo_en(t)}" for t in tipos) + " ) ]"


def vocabulario(onto):
    l = [PREFIXOS, "# Security Context Graph ontology. Generated from ontologia/ontologia.yaml.",
         "", f"<{NS[:-1]}> a owl:Ontology ;", f'    owl:versionInfo "{onto["versao"]}" .', "",
         "# --- Annotations with no W3C equivalent -------------------------------",
         "sec:abstract       a owl:AnnotationProperty .   # class cannot have direct instances",
         "sec:storage        a owl:AnnotationProperty .   # where instances live",
         "sec:keyDescription a owl:AnnotationProperty .   # what the canonical key is made of",
         "sec:index          a owl:AnnotationProperty .   # Elasticsearch index of a fact type",
         "sec:edgeAttribute  a owl:AnnotationProperty .   # extra attribute carried by a relationship",
         "sec:correlationLadder a owl:AnnotationProperty .",
         "sec:inheritable    a owl:AnnotationProperty .", ""]
    for pt, descricao in onto["armazenamentos"].items():
        l.append(f"sec:{ARMAZENAMENTOS[pt]} a sec:Store ; rdfs:comment {texto(descricao)}@pt .")
    l += ["", "# --- Metadata carried by every relationship ---------------------------"]
    for pt, descricao in onto["propriedades_de_aresta"].items():
        l.append(f"sec:{prop_en(pt)} a owl:DatatypeProperty ; rdfs:domain rdf:Statement ;")
        l.append(f"    rdfs:label \"{prop_en(pt)}\"@en, \"{pt}\"@pt ; rdfs:comment {texto(descricao)}@pt .")
    l += ["", "# --- Classes ---------------------------------------------------------"]
    for pt, spec in onto["tipos"].items():
        spec = spec or {}
        partes = ["a owl:Class", f'rdfs:label "{tipo_en(pt)}"@en, "{pt}"@pt']
        if spec.get("pai"):
            partes.append(f"rdfs:subClassOf sec:{tipo_en(spec['pai'])}")
        if spec.get("abstrato"):
            partes.append("sec:abstract true")
        if spec.get("armazenamento"):
            partes.append(f"sec:storage sec:{ARMAZENAMENTOS[spec['armazenamento']]}")
        if spec.get("chave"):
            partes.append(f'sec:keyDescription "{spec["chave"]}"')
        if spec.get("indice"):
            partes.append(f'sec:index "{spec["indice"]}"')
        if spec.get("descricao"):
            partes.append(f"rdfs:comment {texto(spec['descricao'])}@pt")
        l.append(f"sec:{tipo_en(pt)} " + " ;\n    ".join(partes) + " .")
    l += ["", "# --- Relationships ---------------------------------------------------"]
    for rel in onto["relacoes"]:
        tipos_owl = "owl:ObjectProperty" + (", owl:TransitiveProperty" if rel.get("transitiva") else "")
        partes = [f"a {tipos_owl}", f'rdfs:label "{rel_en(rel["nome"])}"@en, "{rel["nome"]}"@pt',
                  f"rdfs:domain {uniao(rel['de'])}", f"rdfs:range {uniao(rel['para'])}"]
        partes.append(f"sec:storage sec:{ARMAZENAMENTOS[rel.get('armazenamento', 'grafo')]}")
        for atributo in rel.get("atributos") or []:
            partes.append(f"sec:edgeAttribute sec:{prop_en(atributo)}")
        if rel.get("descricao"):
            partes.append(f"rdfs:comment {texto(rel['descricao'])}@pt")
        l.append(f"sec:{rel_en(rel['nome'])} " + " ;\n    ".join(partes) + " .")
    l += ["", "# --- Rules kept as text or as project-specific annotations -----------",
          f"<{NS[:-1]}> sec:correlationLadder ( "
          + " ".join(f'"{d}"' for d in onto["escada_de_correlacao"]) + " ) ;",
          "    sec:inheritable " + ", ".join(f'"{a}"' for a in onto["atributos_herdaveis"]["atributos"]) + " ;"]
    for regra in onto["atributos_herdaveis"]["regras"]:
        l.append(f"    rdfs:comment {texto(regra)}@pt ;")
    l[-1] = l[-1][:-2] + " ."
    return "\n".join(l) + "\n"


def disjuntas(onto):
    raizes = [t for t, s in onto["tipos"].items()
              if not (s or {}).get("pai") and (s or {}).get("armazenamento") == "grafo"]
    return (PREFIXOS + "\n# Root classes of the graph share no instances. Not in the YAML: added for the OWL test.\n"
            "[] a owl:AllDisjointClasses ;\n    owl:members ( "
            + " ".join(f"sec:{tipo_en(t)}" for t in raizes) + " ) .\n")


def lado(tipos):
    if len(tipos) == 1:
        return f"sh:class sec:{tipo_en(tipos[0])}"
    return "sh:or ( " + " ".join(f"[ sh:class sec:{tipo_en(t)} ]" for t in tipos) + " )"


def lista(valores):
    return "( " + " ".join(f'"{v}"' for v in valores) + " )"


def regras_core(onto):
    tipos = onto["tipos"]
    concretos = [t for t, s in tipos.items()
                 if not (s or {}).get("abstrato") and _raiz(tipos, t).get("armazenamento") == "grafo"]
    do_grafo = [r for r in onto["relacoes"] if r.get("armazenamento") != "fatos"]
    l = [PREFIXOS, "# SHACL Core shapes for the property graph exported as RDF.",
         "# Each relationship is a direct triple plus an rdf:Statement that carries its metadata.", "",
         "# Every node has a known, concrete type.",
         "sec:NodeShape a sh:NodeShape ;", "    sh:targetSubjectsOf sec:id ;",
         "    sh:property [ sh:path rdf:type ; sh:minCount 1 ;",
         "        sh:in ( " + " ".join(f"sec:{tipo_en(t)}" for t in concretos) + " ) ] .", "",
         "# Every relationship is declared, lives in the graph and carries its metadata.",
         "sec:EdgeShape a sh:NodeShape ;", "    sh:targetClass rdf:Statement ;",
         "    sh:property [ sh:path rdf:predicate ; sh:minCount 1 ; sh:maxCount 1 ;",
         "        sh:in ( " + " ".join(f"sec:{rel_en(r['nome'])}" for r in do_grafo) + " ) ] ;",
         "    sh:property [ sh:path ( rdf:subject sec:id ) ; sh:minCount 1 ] ;",
         "    sh:property [ sh:path ( rdf:object sec:id ) ; sh:minCount 1 ] ;",
         "    sh:property [ sh:path sec:source ; sh:minCount 1 ; sh:maxCount 1 ; sh:datatype xsd:string ] ;",
         "    sh:property [ sh:path sec:since ; sh:minCount 1 ; sh:maxCount 1 ; sh:datatype xsd:dateTime ;",
         "        sh:lessThan sec:until ] ;",
         "    sh:property [ sh:path sec:until ; sh:maxCount 1 ; sh:datatype xsd:dateTime ] ;",
         "    sh:property [ sh:path sec:confidence ; sh:maxCount 1 ; sh:datatype xsd:decimal ;",
         "        sh:minInclusive 0 ; sh:maxInclusive 1 ] ;",
         "    # an inferred relationship must say how confident it is",
         '    sh:or ( [ sh:not [ sh:property [ sh:path sec:source ; sh:hasValue "inferido" ] ] ]',
         "            [ sh:property [ sh:path sec:confidence ; sh:minCount 1 ] ] ) ;",
         "    # access level is a closed list",
         "    sh:or ( [ sh:not [ sh:property [ sh:path rdf:predicate ; sh:hasValue sec:accesses ] ] ]",
         f"            [ sh:property [ sh:path sec:level ; sh:minCount 1 ; sh:in {lista(NIVEIS_DE_ACESSO)} ] ] ) .",
         "", "# Domain and range of each relationship."]
    for rel in do_grafo:
        nome = rel_en(rel["nome"])
        l.append(f"sec:{nome}-domain a sh:NodeShape ; sh:targetSubjectsOf sec:{nome} ; {lado(rel['de'])} .")
        l.append(f"sec:{nome}-range  a sh:NodeShape ; sh:targetObjectsOf  sec:{nome} ; {lado(rel['para'])} .")
    l += ["", "# Key properties."]
    for pt, props in CHAVES_DE_NO.items():
        l.append(f"sec:{tipo_en(pt)}-key a sh:NodeShape ; sh:targetClass sec:{tipo_en(pt)} ;")
        l.append("    " + " ;\n    ".join(
            f"sh:property [ sh:path sec:{prop_en(p)} ; sh:minCount 1 ; sh:maxCount 1 ]" for p in props) + " .")
    l += ["", "# Closed lists and cardinality.",
          "sec:Scope-level a sh:NodeShape ; sh:targetClass sec:Scope ;",
          f"    sh:property [ sh:path sec:level ; sh:minCount 1 ; sh:in {lista(NIVEIS_DE_ESCOPO)} ] .",
          "sec:Resource-scope a sh:NodeShape ; sh:targetClass sec:Resource, sec:Identity ;",
          "    sh:property [ sh:path sec:locatedIn ; sh:minCount 1 ] ."]
    return "\n".join(l) + "\n"


def _raiz(tipos, nome):
    while (tipos[nome] or {}).get("pai"):
        nome = tipos[nome]["pai"]
    return tipos[nome] or {}


def classificar(onto):
    """H1: cada construção do YAML e a categoria do seu equivalente. Tabela fixa.

    categorias: padrao | propria | texto | sem_equivalente
    lida: o código do projeto lê essa construção hoje.
    """
    tipos, relacoes = onto["tipos"], onto["relacoes"]
    conta = lambda chave, itens: sum(1 for s in itens if (s or {}).get(chave))
    linhas = [
        ("versao", 1, "padrao", "owl:versionInfo", True),
        ("armazenamentos", len(onto["armazenamentos"]), "propria", "indivíduos sec:Store", False),
        ("propriedades_de_aresta", len(onto["propriedades_de_aresta"]), "padrao",
         "owl:DatatypeProperty sobre rdf:Statement, exigidas por SHACL", False),
        ("escada_de_correlacao", len(onto["escada_de_correlacao"]), "propria", "lista em anotação", False),
        ("tipos: existência", len(tipos), "padrao", "owl:Class", True),
        ("tipos: pai", conta("pai", tipos.values()), "padrao", "rdfs:subClassOf", True),
        ("tipos: abstrato", conta("abstrato", tipos.values()), "propria", "sec:abstract (OWL não tem classe abstrata)", False),
        ("tipos: armazenamento", conta("armazenamento", tipos.values()), "propria", "sec:storage", True),
        ("tipos: chave", conta("chave", tipos.values()), "propria", "sec:keyDescription (ver análise de sensibilidade)", True),
        ("tipos: indice", conta("indice", tipos.values()), "propria", "sec:index", True),
        ("tipos: descricao", conta("descricao", tipos.values()), "padrao", "rdfs:comment", True),
        ("relacoes: existência", len(relacoes), "padrao", "owl:ObjectProperty", True),
        ("relacoes: de", len(relacoes), "padrao", "rdfs:domain, com owl:unionOf", True),
        ("relacoes: para", len(relacoes), "padrao", "rdfs:range, com owl:unionOf", True),
        ("relacoes: transitiva", conta("transitiva", relacoes), "padrao", "owl:TransitiveProperty", False),
        ("relacoes: armazenamento fatos", conta("armazenamento", relacoes), "propria", "sec:storage", True),
        ("relacoes: atributos", sum(len(r.get("atributos") or []) for r in relacoes), "propria", "sec:edgeAttribute", False),
        ("relacoes: descricao", conta("descricao", relacoes), "padrao", "rdfs:comment", True),
        ("herança: niveis_de_origem", len(onto["atributos_herdaveis"]["niveis_de_origem"]), "padrao", "sh:in", False),
        ("herança: atributos", len(onto["atributos_herdaveis"]["atributos"]), "propria", "sec:inheritable", False),
        ("herança: regras", len(onto["atributos_herdaveis"]["regras"]), "texto", "rdfs:comment; no YAML também é só texto", False),
        ("definicoes", len(onto["definicoes"]), "texto", "rdfs:comment; no YAML também é só texto", False),
    ]
    return [{"construcao": c, "quantidade": n, "categoria": cat, "equivalente": eq, "lida_pelo_codigo": lida}
            for c, n, cat, eq, lida in linhas]


def main():
    onto = carregar()
    SAIDA.mkdir(exist_ok=True)
    (SAIDA / "security.ttl").write_text(vocabulario(onto), encoding="utf-8")
    (SAIDA / "disjoint.ttl").write_text(disjuntas(onto), encoding="utf-8")
    (SAIDA / "shapes-core.ttl").write_text(regras_core(onto), encoding="utf-8")
    print("ontologia escrita em", SAIDA)


if __name__ == "__main__":
    main()
