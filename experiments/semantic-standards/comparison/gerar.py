#!/usr/bin/env python3
"""Gera comparacao/ontology.linkml.yaml a partir de comparacao/ontology.yaml (o YAML próprio em inglês).

Serve só para a comparação de leitura: o mesmo conteúdo, nas duas linguagens, com os
mesmos nomes e as mesmas descrições. Uso: ../.venv/bin/python gerar.py
"""
import re
import sys
from pathlib import Path

import yaml

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
sys.path.insert(0, str(AQUI.parent.parent.parent))
import extensao  # noqa: E402
import gerar_linkml_ext  # noqa: E402
from gerar_linkml import classe_rel  # noqa: E402
from ontology import validate as validar  # noqa: E402

BANCO = {"graph": "grafo", "facts": "fatos", "events": "eventos"}
ARESTA = {"source": "fonte", "since": "desde", "until": "ate", "confidence": "confianca"}
ATRIBUTO = {"level": "nivel", "origin_level": "nivel_de_origem"}
TIPO = {"parent": "pai", "abstract": "abstrato", "storage": "armazenamento", "key": "chave", "index": "indice",
        "description": "descricao"}
REL = {"name": "nome", "from": "de", "to": "para", "description": "descricao", "attributes": "atributos",
       "transitive": "transitiva", "storage": "armazenamento"}
SECOES = {"Resource": "Resources", "Identity": "Identities", "Scope": "Organization", "Repository": "Code",
          "NetworkAddress": "Observable network", "Finding": "Facts (Elastic)",
          "Relationship": "Relationships: what every one of them carries",
          "AuthenticatesAs": "Relationships stored in the graph",
          "Affects": "Relationships of facts (the Elastic document keeps the target ID)"}


def um(texto):
    return " ".join(str(texto).split())


def como_hoje(en):
    """O arquivo em inglês no formato de dicionário que o código do projeto usa hoje."""
    h = en["inheritable_attributes"]
    tipos = {n: {TIPO[k]: BANCO.get(v, v) if k == "storage" else v for k, v in s.items()} for n, s in en["types"].items()}
    rels = [{REL[k]: ([ATRIBUTO[a] for a in v] if k == "attributes" else BANCO.get(v, v) if k == "storage" else v)
             for k, v in r.items()} for r in en["relationships"]]
    return {"versao": en["version"], "armazenamentos": {BANCO[k]: v for k, v in en["stores"].items()},
            "propriedades_de_aresta": {ARESTA[k]: v for k, v in en["edge_properties"].items()},
            "escada_de_correlacao": en["correlation_ladder"], "tipos": tipos, "relacoes": rels,
            "atributos_herdaveis": {"niveis_de_origem": h["origin_levels"], "atributos": h["attributes"], "regras": h["rules"]},
            "definicoes": en["definitions"]}


def esquema(onto):
    e = gerar_linkml_ext.esquema(onto)
    c = e["classes"]
    c["Scope"]["attributes"] = {"level": {"range": "ScopeLevel", "required": True}}
    c["Image"]["attributes"] = {"digest": {"required": True}, "tag": {}}
    c["Image"]["unique_keys"] = {"image_key": {"unique_key_slots": ["digest"]}}
    c["Repository"]["attributes"] = {"url": {"required": True}}
    c["Repository"]["unique_keys"] = {"repository_key": {"unique_key_slots": ["url"]}}
    c["NetworkAddress"]["attributes"] = {"network": {"required": True}, "value": {"required": True}}
    c["NetworkAddress"]["unique_keys"] = {"network_address_key": {"unique_key_slots": ["network", "value"]}}
    c["Credential"]["attributes"] = {"credential_type": {}}
    for elemento in list(c.values()) + list(e["slots"].values()) + list(e["enums"]["Storage"]["permissible_values"].values()):
        elemento.pop("title", None)
        if "description" in elemento:
            elemento["description"] = um(elemento["description"])
        for atributo in (elemento.get("attributes") or {}).values():
            atributo.pop("title", None)
    e["enums"]["ScopeLevel"] = {"permissible_values": {v: {} for v in ("organization", "group", "scope")}}
    e["enums"]["AccessLevel"] = {"permissible_values": {v: {} for v in ("read", "write", "admin")}}
    e["enums"]["InheritableAttribute"]["comments"] = [um(r) for r in e["enums"]["InheritableAttribute"]["comments"]]
    c["Relationship"]["rules"][0]["preconditions"]["slot_conditions"]["source"]["equals_string"] = "inferred"
    return e


def texto(onto):
    corpo = yaml.safe_dump(esquema(onto), allow_unicode=True, sort_keys=False, width=100, default_flow_style=None)
    for classe, titulo in SECOES.items():
        corpo = corpo.replace(f"\n  {classe}:", f"\n\n  # --- {titulo} ---\n  {classe}:", 1)
    corpo = corpo.replace("  Container:\n", gerar_linkml_ext.COMENTARIO_DO_MARCADOR + "\n  # --- One export of the graph, used by the validators ---\n  Container:\n", 1)
    for secao in ("annotations", "slots", "enums", "classes"):
        corpo = corpo.replace(f"\n{secao}:\n", f"\n\n{secao}:\n", 1)
    return ("# Security Context Graph ontology, in LinkML with our extension.\n"
            "# What is inside `annotations` is ours and is declared in ../ontologia/extension.linkml.yaml.\n\n" + corpo)


def main():
    en = yaml.safe_load((AQUI / "ontology.yaml").read_text(encoding="utf-8"))
    onto = como_hoje(en)
    saida = AQUI / "ontology.linkml.yaml"
    saida.write_text(texto(onto), encoding="utf-8")
    from linkml.linter.linter import Linter
    erros = [p.message for p in Linter({"extends": "recommended"}).lint(str(saida)) if str(p.level) == "error"]
    lido = yaml.safe_load(saida.read_text(encoding="utf-8"))
    rels = {n for n, x in lido["classes"].items() if (x or {}).get("is_a") in ("GraphRelationship", "FactRelationship")}
    print("validador do projeto sobre o YAML em inglês:", validar.validar_ontologia(onto))
    print("lint recomendado (erros):", erros)
    print("extensão:", extensao.conferir_extensao(saida.read_text(encoding="utf-8")))
    print("tipos:", len(en["types"]), "| relações no YAML:", len(en["relationships"]), "| no LinkML:", len(rels),
          "| mesmas:", rels == {classe_rel(r["nome"]) for r in onto["relacoes"]})
    for nome in ("ontology.yaml", "ontology.linkml.yaml"):
        t = (AQUI / nome).read_text(encoding="utf-8")
        uteis = [l for l in t.split("\n") if l.strip() and not l.strip().startswith("#")]
        print(f"{nome}: {t.count(chr(10))} linhas, {len(uteis)} sem comentário nem linha vazia, {len(t)} caracteres")


if __name__ == "__main__":
    main()
