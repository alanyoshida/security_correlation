"""Reprocessamento de uma fonte só. Precisa dos armazenamentos carregados; é pulado sem eles."""
import shutil
import tempfile
import unittest
from pathlib import Path

import yaml

from contexto.armazenamentos import ErroDeArmazenamento, Fatos, Grafo
from contexto.carga import recarregar_fonte

ONTOLOGIA = Path(__file__).resolve().parent.parent / "ontologia"


def contagens(grafo, fatos):
    por_fonte = {l["fonte"]: l["n"] for l in grafo.cypher(
        "MATCH ()-[r]->() RETURN coalesce(r.fonte, '-') AS fonte, count(r) AS n")}
    achados = fatos.chamar("POST", "achados/_search", {"size": 0, "aggs": {
        "f": {"terms": {"field": "contexto.fonte", "size": 50}}}})["aggregations"]["f"]["buckets"]
    return por_fonte, {b["key"]: b["doc_count"] for b in achados}


class RecarregarFonte(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.grafo, cls.fatos = Grafo(), Fatos()
        try:
            n = cls.grafo.cypher("MATCH ()-[r {regra: 'usa_identidade'}]->() RETURN count(r) AS n")[0]["n"]
            cls.fatos.chamar("GET", "bruto-inventario_computacao/_count")
        except ErroDeArmazenamento as erro:
            raise unittest.SkipTest(f"armazenamentos indisponíveis: {erro}")
        if not n:
            raise unittest.SkipTest("grafo sem arestas de adaptador; rode python3 -m contexto.carga")

    def test_retirar_regra_e_reprocessar(self):
        antes_grafo, antes_fatos = contagens(self.grafo, self.fatos)
        with tempfile.TemporaryDirectory() as tmp:
            copia = Path(tmp) / "ontologia"
            shutil.copytree(ONTOLOGIA, copia)
            caminho = copia / "adaptadores" / "inventario_computacao.yaml"
            ad = yaml.safe_load(caminho.read_text(encoding="utf-8"))
            ad["relacoes"] = []
            caminho.write_text(yaml.safe_dump(ad, allow_unicode=True, sort_keys=False), encoding="utf-8")
            try:
                resumo = recarregar_fonte("inventario_computacao", self.grafo, self.fatos, copia)
                self.assertEqual(resumo["arestas"], 0)
                n = self.grafo.cypher("MATCH ()-[r {regra: 'usa_identidade'}]->() RETURN count(r) AS n")[0]["n"]
                self.assertEqual(n, 0)
                depois_grafo, depois_fatos = contagens(self.grafo, self.fatos)
                self.assertEqual({k: v for k, v in depois_grafo.items() if k != "inventario_computacao"},
                                 {k: v for k, v in antes_grafo.items() if k != "inventario_computacao"})
                self.assertEqual(depois_fatos, antes_fatos)
            finally:
                recarregar_fonte("inventario_computacao", self.grafo, self.fatos)
        self.assertEqual(contagens(self.grafo, self.fatos), (antes_grafo, antes_fatos))

    def test_reprocessar_fonte_de_fatos_mantem_contagem_e_bu(self):
        antes = contagens(self.grafo, self.fatos)
        resumo = recarregar_fonte("snyk", self.grafo, self.fatos)
        self.assertEqual(resumo["fatos"], antes[1]["snyk"])
        self.assertEqual(contagens(self.grafo, self.fatos), antes)
        doc = self.fatos.buscar("achados", {"size": 1, "query": {"term": {"contexto.id": "ACH-SYNT-00001"}}})
        contexto = doc["hits"]["hits"][0]["_source"]["contexto"]
        self.assertEqual((contexto["bu"], contexto["nivel_de_origem_bu"]), ("Pagamentos", "execucao"))


if __name__ == "__main__":
    unittest.main()
