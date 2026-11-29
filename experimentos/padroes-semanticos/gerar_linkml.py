#!/usr/bin/env python3
"""Escreve a ontologia do projeto em LinkML (ontologia/security.linkml.yaml).

Cada tipo vira uma classe. Cada relação vira uma classe de associação, que é a forma
que o LinkML oferece para ligação com propriedades. O que não tem termo no LinkML vai
em annotations.
"""
import re

import yaml

import gerar_ontologia
from nomes import AQUI, ARMAZENAMENTOS, NS, prop_en, rel_en, tipo_en

SAIDA = AQUI / "ontologia" / "security.linkml.yaml"


def snake(nome):
    return re.sub(r"(?<!^)(?=[A-Z])", "_", nome).lower()


def classe_rel(nome):
    en = rel_en(nome)
    return en[0].upper() + en[1:]


def prop(pt):
    return snake(prop_en(pt))


def um(texto):
    return " ".join(str(texto).split())


def lado(tipos):
    if len(tipos) == 1:
        return {"range": tipo_en(tipos[0])}
    return {"any_of": [{"range": tipo_en(t)} for t in tipos]}


def esquema(onto):
    tipos = onto["tipos"]
    classes = {
        "Entity": {"abstract": True, "description": "Anything stored as a node of the graph.",
                   "slots": ["id", "type", "name", "environment", "cloud_provider", "scope_name", "synthetic"]},
    }
    proprias = {
        "Escopo": {"level": {"range": "ScopeLevel", "required": True}},
        "Imagem": {"digest": {"required": True}, "tag": {}},
        "Repo": {"url": {"required": True}},
        "EnderecoRede": {"network": {"required": True}, "value": {"required": True}},
        "Credencial": {"credential_type": {}},
    }
    unicas = {"Imagem": ["digest"], "Repo": ["url"], "EnderecoRede": ["network", "value"]}
    for pt, spec in tipos.items():
        spec = spec or {}
        c = {}
        raiz_do_grafo = not spec.get("pai") and spec.get("armazenamento") == "grafo"
        if spec.get("pai"):
            c["is_a"] = tipo_en(spec["pai"])
        elif raiz_do_grafo:
            c["is_a"] = "Entity"
        if spec.get("abstrato"):
            c["abstract"] = True
        c["title"] = pt
        if spec.get("descricao"):
            c["description"] = um(spec["descricao"])
        anot = {}
        if spec.get("armazenamento"):
            anot["storage"] = ARMAZENAMENTOS[spec["armazenamento"]]
        if spec.get("chave"):
            anot["key_description"] = spec["chave"]
        if spec.get("indice"):
            anot["index"] = spec["indice"]
        if anot:
            c["annotations"] = anot
        if pt in proprias:
            c["attributes"] = proprias[pt]
        if pt in unicas:
            c["unique_keys"] = {f"{snake(tipo_en(pt))}_key": {"unique_key_slots": unicas[pt]}}
        classes[tipo_en(pt)] = c

    classes["Relationship"] = {
        "abstract": True, "represents_relationship": True, "description": "A link between two entities. Nothing is deleted: what stops being true gets an end date.",
        "slots": ["type", "subject", "object", "source", "since", "until", "confidence",
                  "origin_level", "pod", "rule", "ontology_version"],
        "rules": [{"description": "An inferred relationship must say how confident it is.",
                   "preconditions": {"slot_conditions": {"source": {"equals_string": "inferido"}}},
                   "postconditions": {"slot_conditions": {"confidence": {"required": True}}}}],
    }
    classes["GraphRelationship"] = {"is_a": "Relationship", "abstract": True, "description": "Stored as an edge in Neo4j."}
    classes["FactRelationship"] = {"is_a": "Relationship", "abstract": True,
                                   "description": "Stored as the target ID inside the Elasticsearch document."}
    for rel in onto["relacoes"]:
        fatos = rel.get("armazenamento") == "fatos"
        c = {"is_a": "FactRelationship" if fatos else "GraphRelationship", "title": rel["nome"]}
        if rel.get("descricao"):
            c["description"] = um(rel["descricao"])
        c["slot_usage"] = {"subject": lado(rel["de"]), "object": lado(rel["para"])}
        anot = {"storage": "Facts" if fatos else "Graph"}
        if rel.get("transitiva"):
            anot["transitive"] = True
        c["annotations"] = anot
        for atributo in rel.get("atributos") or []:
            if atributo == "nivel":
                c["attributes"] = {"level": {"range": "AccessLevel", "required": True}}
            else:
                c.setdefault("slot_usage", {})[prop(atributo)] = {"required": True}
        classes[classe_rel(rel["nome"])] = c
    classes["Container"] = {
        "tree_root": True, "description": "One export of the graph.",
        "attributes": {
            "nodes": {"range": "Entity", "multivalued": True, "inlined_as_list": True},
            "relationships": {"range": "GraphRelationship", "multivalued": True, "inlined_as_list": True},
        },
    }
    arestas = onto["propriedades_de_aresta"]
    return {
        "id": NS[:-1], "name": "security", "title": "Security Context Graph ontology",
        "version": onto["versao"],
        "prefixes": {"sec": NS, "linkml": "https://w3id.org/linkml/"},
        "default_prefix": "sec", "default_range": "string", "imports": ["linkml:types"],
        "annotations": {
            "stores": "; ".join(f"{ARMAZENAMENTOS[k]}: {um(v)}" for k, v in onto["armazenamentos"].items()),
            "correlation_ladder": ", ".join(onto["escada_de_correlacao"]),
            "inheritable": ", ".join(onto["atributos_herdaveis"]["atributos"]),
            "inheritance_rules": " | ".join(um(r) for r in onto["atributos_herdaveis"]["regras"]),
            "definitions": ", ".join(f"{k}: {v}" for k, v in onto["definicoes"].items()),
        },
        "slots": {
            "id": {"identifier": True, "description": "Canonical ID. For cloud resources, the provider's native ID."},
            "type": {"designates_type": True, "range": "string"},
            "name": {}, "environment": {}, "cloud_provider": {}, "scope_name": {},
            "synthetic": {"range": "boolean"},
            "subject": {"range": "Entity", "required": True, "relational_role": "SUBJECT"},
            "object": {"range": "Entity", "required": True, "relational_role": "OBJECT"},
            "source": {"required": True, "title": "fonte", "description": um(arestas["fonte"])},
            "since": {"range": "datetime", "required": True, "title": "desde", "description": um(arestas["desde"])},
            "until": {"range": "datetime", "title": "ate", "description": um(arestas["ate"])},
            "confidence": {"range": "float", "minimum_value": 0, "maximum_value": 1, "title": "confianca",
                           "description": um(arestas["confianca"])},
            "origin_level": {"range": "OriginLevel"},
            "pod": {}, "rule": {}, "ontology_version": {},
        },
        "enums": {
            "ScopeLevel": {"permissible_values": {v: {} for v in gerar_ontologia.NIVEIS_DE_ESCOPO}},
            "AccessLevel": {"permissible_values": {v: {} for v in gerar_ontologia.NIVEIS_DE_ACESSO}},
            "OriginLevel": {"permissible_values": {v: {} for v in onto["atributos_herdaveis"]["niveis_de_origem"]}},
        },
        "classes": classes,
    }


def main():
    onto = gerar_ontologia.carregar()
    texto = "# Security Context Graph ontology in LinkML. Generated from ontologia/ontologia.yaml.\n" + \
        yaml.safe_dump(esquema(onto), allow_unicode=True, sort_keys=False, width=110)
    SAIDA.write_text(texto, encoding="utf-8")
    print("escrito", SAIDA)


if __name__ == "__main__":
    main()
