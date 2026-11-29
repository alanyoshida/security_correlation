#!/usr/bin/env python3
"""V5: validação SHACL dentro do Neo4j com o plugin neosemantics (n10s).

Usa um Neo4j separado e temporário (contêiner experimento-n10s, porta 17474), nunca o do
projeto. Para cada mutante: apaga o grafo do contêiner, carrega o mutante com rótulos e
nomes em inglês e chama n10s.validation.shacl.validate().

Uso: .venv/bin/python rodar_n10s.py
"""
import json
import sys
import time

sys.path.insert(0, str(__import__("nomes").PROJETO))

import gerar_ontologia  # noqa: E402
import mutantes  # noqa: E402
from contexto.armazenamentos import Grafo  # noqa: E402
from nomes import AQUI, NS, prop_en, rel_en, tipo_en  # noqa: E402

URL = "http://127.0.0.1:17474"


def _ancestrais(tipos, nome):
    cadeia = []
    while nome:
        cadeia.append(nome)
        nome = (tipos.get(nome) or {}).get("pai")
    return cadeia


def carregar(db, grafo, tipos):
    db.cypher("MATCH (n) WHERE NOT n:_n10sValidatorConfig AND NOT n:_GraphConfig AND NOT n:_NsPrefDef DETACH DELETE n")
    por_rotulos = {}
    for n in grafo["nos"]:
        rotulos = ":".join(f"`{tipo_en(t)}`" for t in _ancestrais(tipos, n["tipo"])) if n["tipo"] in tipos \
            else f"`{n['tipo']}`"
        props = {prop_en(k): v for k, v in n["props"].items() if v is not None}
        por_rotulos.setdefault(rotulos, []).append({"id": n["id"], "props": props})
    for rotulos, linhas in por_rotulos.items():
        db.cypher(f"UNWIND $l AS l CREATE (n:Entity:{rotulos}) SET n = l.props, n.id = l.id", l=linhas)
    por_rel = {}
    for a in grafo["arestas"]:
        props = {prop_en(k): v for k, v in a["props"].items() if v is not None}
        por_rel.setdefault(rel_en(a["rel"]), []).append({"de": a["de"], "para": a["para"], "props": props})
    for rel, linhas in por_rel.items():
        db.cypher("UNWIND $l AS l MATCH (a:Entity {id: l.de}), (b:Entity {id: l.para}) "
                  f"CREATE (a)-[r:`{rel}`]->(b) SET r = l.props", l=linhas)


def main():
    db = Grafo(URL, "neo4j", (AQUI / "dados/senha-n10s.txt").read_text().strip())
    onto = gerar_ontologia.carregar()
    grafo = json.loads((AQUI / "dados/grafo_completo.json").read_text(encoding="utf-8"))
    info = {"neo4j": db.cypher("CALL dbms.components() YIELD versions, edition RETURN versions[0] AS v, edition")[0],
            "procedimentos_n10s": db.cypher(
                "SHOW PROCEDURES YIELD name WHERE name STARTS WITH 'n10s' RETURN count(*) AS n")[0]["n"]}
    db.cypher("CREATE INDEX entity_id IF NOT EXISTS FOR (n:Entity) ON (n.id)")
    # Num grafo que não veio de RDF, o plugin recusa o namespace da ontologia e exige este.
    local = lambda t: t.replace(NS, "neo4j://graph.schema#")
    regras = local((AQUI / "ontologia/shapes-n10s.ttl").read_text(encoding="utf-8"))
    importadas = db.cypher("CALL n10s.validation.shacl.import.inline($ttl, 'Turtle') YIELD target, propertyOrRelationshipPath, param "
                           "RETURN count(*) AS n", ttl=regras)[0]["n"]
    info["restricoes_importadas"] = importadas
    # As regras completas (com sh:or, sh:lessThan, sh:sparql e rdf:Statement) para ver o que o plugin aceita.
    completas = local((AQUI / "ontologia/shapes-core.ttl").read_text(encoding="utf-8"))
    matriz, exemplos, t0 = {}, {}, time.perf_counter()
    for classe, k, g in mutantes.gerar(grafo, onto):
        carregar(db, g, onto["tipos"])
        linhas = db.cypher("CALL n10s.validation.shacl.validate() YIELD focusNode, nodeType, shapeId, propertyShape, "
                           "offendingValue, resultPath, severity, resultMessage "
                           "RETURN nodeType, propertyShape, resultPath, resultMessage LIMIT 5")
        celula = matriz.setdefault(classe, {"reprovados": 0, "total": 0})
        celula["total"] += 1
        celula["reprovados"] += bool(linhas)
        if linhas and classe not in exemplos:
            exemplos[classe] = linhas[0]
    info["segundos_no_lote"] = round(time.perf_counter() - t0, 1)
    carregar(db, grafo, onto["tipos"])
    info["arestas_carregadas_no_controle"] = db.cypher("MATCH ()-[r]->() RETURN count(r) AS n")[0]["n"]
    try:
        n = db.cypher("CALL n10s.validation.shacl.import.inline($ttl, 'Turtle') YIELD target RETURN count(*) AS n",
                      ttl=completas)[0]["n"]
        aceitas = db.cypher("CALL n10s.validation.shacl.listShapes() YIELD target, propertyOrRelationshipPath, param, value "
                            "RETURN target, propertyOrRelationshipPath AS caminho, param, toString(value) AS valor")
        info["regras_completas"] = {"restricoes_aceitas": n, "alvos": sorted({l["target"] for l in aceitas}),
                                    "parametros": sorted({l["param"] for l in aceitas})}
    except Exception as e:  # noqa: BLE001 - o erro é o resultado
        info["regras_completas"] = {"erro": str(e)[:300]}
    classes = [c for c in matriz if c.startswith("D")]
    resumo = {"classes_detectadas_por_completo": sum(matriz[c]["reprovados"] == matriz[c]["total"] for c in classes),
              "classes_detectadas_em_parte": sum(0 < matriz[c]["reprovados"] < matriz[c]["total"] for c in classes),
              "classes": len(classes),
              "mutantes_detectados": sum(matriz[c]["reprovados"] for c in classes),
              "mutantes": sum(matriz[c]["total"] for c in classes),
              "alarmes_falsos": sum(matriz[c]["reprovados"] for c in matriz if c.startswith("N")),
              "controles": sum(matriz[c]["total"] for c in matriz if c.startswith("N"))}
    saida = {"ambiente": info, "matriz": matriz, "resumo": resumo, "exemplos": exemplos}
    (AQUI / "resultados/n10s.json").write_text(json.dumps(saida, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"ambiente": info, "resumo": resumo}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
