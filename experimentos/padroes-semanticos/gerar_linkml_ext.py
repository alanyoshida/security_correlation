#!/usr/bin/env python3
"""Terceiro teste: a ontologia em LinkML com a extensão própria (ontologia/security-ext.linkml.yaml).

Parte do mesmo modelo do segundo teste (gerar_linkml.py) e troca o que estava achatado em
texto por estrutura: listas de valores viram enums nativos, e o que é só nosso vira anotação
com vocabulário declarado em ontologia/extension.linkml.yaml. Os textos são mantidos exatos,
para que a leitura de volta dê o mesmo dicionário que o YAML do projeto dá.
"""
import yaml

import gerar_linkml
import gerar_ontologia
from gerar_linkml import classe_rel
from nomes import AQUI, ARMAZENAMENTOS, tipo_en

SAIDA = AQUI / "ontologia" / "security-ext.linkml.yaml"
MARCADOR = "  # --- Approved by proposal ---"
CABECALHO = """# Security Context Graph ontology, in LinkML with our extension.
# Generated from ontologia/ontologia.yaml. The extension vocabulary (the annotations
# used here) is declared in extension.linkml.yaml.
"""
COMENTARIO_DO_MARCADOR = f"""{MARCADOR}
  # Relationships added by approving discovery proposals.
  # The tool adds each one right below this line.
"""


def esquema(onto):
    e = gerar_linkml.esquema(onto)
    h = onto["atributos_herdaveis"]
    e["annotations"] = {"definitions": {"value": dict(onto["definicoes"])}}
    e["enums"]["Storage"] = {"permissible_values": {
        ARMAZENAMENTOS[k]: {"title": k, "description": v} for k, v in onto["armazenamentos"].items()}}
    e["enums"]["CorrelationStep"] = {
        "description": "How an observable value becomes an entity. One step at a time, in this order.",
        "permissible_values": {v: {} for v in onto["escada_de_correlacao"]}}
    e["enums"]["InheritableAttribute"] = {
        "description": "Attributes resolved in cascade: resource, scope, group, organization.",
        "comments": list(h["regras"]), "permissible_values": {v: {} for v in h["atributos"]}}
    for pt, descricao in onto["propriedades_de_aresta"].items():
        slot = next(s for s in e["slots"].values() if s.get("title") == pt)
        slot.update({"description": descricao, "annotations": {"every_edge": True}})
    e["slots"]["origin_level"]["title"] = "nivel_de_origem"
    for pt, spec in onto["tipos"].items():
        c = e["classes"][tipo_en(pt)]
        if (spec or {}).get("descricao"):
            c["description"] = spec["descricao"]
    for rel in onto["relacoes"]:
        c = e["classes"][classe_rel(rel["nome"])]
        if rel.get("descricao"):
            c["description"] = rel["descricao"]
        if "level" in c.get("attributes", {}):
            c["attributes"]["level"]["title"] = "nivel"
        if rel.get("proposta"):
            c["annotations"]["proposal"] = rel["proposta"]
    return e


def texto(onto):
    corpo = yaml.safe_dump(esquema(onto), allow_unicode=True, sort_keys=False, width=110, default_flow_style=None)
    return CABECALHO + corpo.replace("  Container:\n", COMENTARIO_DO_MARCADOR + "\n  Container:\n", 1)


def main():
    SAIDA.write_text(texto(gerar_ontologia.carregar()), encoding="utf-8")
    print("escrito", SAIDA)


if __name__ == "__main__":
    main()
