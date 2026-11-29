#!/usr/bin/env python3
"""Teste exploratório, fora do protocolo: algum validador em Python já valida metadados
de ligação guardados como termos de tripla do RDF 1.2?

Testa o rudof (pyrudof) de duas formas:
  A. regra do SHACL 1.2: sh:reifierShape e sh:reificationRequired na propriedade;
  B. regra do SHACL de 2017 apontada para os reificadores (sh:targetSubjectsOf rdf:reifies).
Em cada forma: o grafo original deve passar e um grafo com uma ligação sem fonte deve falhar.
"""
import json

import pyrudof

import gerar_ontologia
import mutantes
import validadores as V
from nomes import AQUI, NS

PREFIXOS = f"""@prefix sec: <{NS}> .
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
"""
META = """sec:EdgeMeta a sh:NodeShape ;
    sh:property [ sh:path sec:source ; sh:minCount 1 ; sh:maxCount 1 ] ;
    sh:property [ sh:path sec:since ; sh:minCount 1 ; sh:datatype xsd:dateTime ] .
"""
REGRAS = {
    "A_shacl12_reifierShape": PREFIXOS + META + """
sec:HasAddress a sh:NodeShape ; sh:targetSubjectsOf sec:hasAddress ;
    sh:property [ sh:path sec:hasAddress ; sh:reifierShape sec:EdgeMeta ; sh:reificationRequired true ] .
""",
    "B_shacl2017_alvo_no_reificador": PREFIXOS + META.replace(
        "a sh:NodeShape ;", "a sh:NodeShape ; sh:targetSubjectsOf rdf:reifies ;"),
}


def validar(dados, regras):
    try:
        r = pyrudof.Rudof(pyrudof.RudofConfig())
        r.read_data(dados, format=pyrudof.RDFFormat.Turtle)
        r.read_shacl(regras, format=pyrudof.ShaclFormat.Turtle)
        rel = r.validate_shacl()
        return {"conforme": rel.conforms, "violacoes": len(rel.violations)}
    except Exception as e:  # noqa: BLE001 - o erro é o resultado
        return {"erro": f"{type(e).__name__}: {str(e)[:300]}"}


def main():
    onto = gerar_ontologia.carregar()
    grafo = json.loads((AQUI / "dados/grafo_completo.json").read_text(encoding="utf-8"))
    lote = mutantes.gerar(grafo, onto)
    # ligação de endereço sem fonte
    defeituoso = json.loads(json.dumps(grafo))
    alvo = next(a for a in defeituoso["arestas"] if a["rel"] == "TEM_ENDERECO")
    alvo["props"].pop("fonte")
    # ligação de endereço sem nenhum metadado (nenhum reificador)
    saida = {"pyrudof": pyrudof.Rudof(pyrudof.RudofConfig()).get_version()}
    for nome, regras in REGRAS.items():
        saida[nome] = {"controle": validar(V.para_turtle12(grafo), regras),
                       "ligacao_sem_fonte": validar(V.para_turtle12(defeituoso), regras)}
    saida["D06_dez_mutantes_forma_B"] = sum(
        1 for c, _, g in lote if c == "D06"
        and validar(V.para_turtle12(g), REGRAS["B_shacl2017_alvo_no_reificador"]).get("conforme") is False)
    (AQUI / "resultados/rudof.json").write_text(json.dumps(saida, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(saida, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
