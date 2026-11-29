"""Reprocessing of a single source. Needs the stores loaded; skipped without them."""
import shutil
import tempfile
import unittest
from pathlib import Path

import yaml

from context.stores import StoreError, Facts, Graph
from context.load import reload_source

ONTOLOGY_DIR = Path(__file__).resolve().parent.parent / "ontology"


def counts(graph, facts):
    by_source = {l["fonte"]: l["n"] for l in graph.cypher(
        "MATCH ()-[r]->() RETURN coalesce(r.fonte, '-') AS fonte, count(r) AS n")}
    findings = facts.call("POST", "achados/_search", {"size": 0, "aggs": {
        "f": {"terms": {"field": "contexto.fonte", "size": 50}}}})["aggregations"]["f"]["buckets"]
    return by_source, {b["key"]: b["doc_count"] for b in findings}


class ReloadSource(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph, cls.facts = Graph(), Facts()
        try:
            n = cls.graph.cypher("MATCH ()-[r {regra: 'usa_identidade'}]->() RETURN count(r) AS n")[0]["n"]
            cls.facts.call("GET", "bruto-inventario_computacao/_count")
        except StoreError as error:
            raise unittest.SkipTest(f"stores unavailable: {error}")
        if not n:
            raise unittest.SkipTest("graph without adapter edges; run python3 -m context.load")

    def test_remove_rule_and_reprocess(self):
        graph_before, facts_before = counts(self.graph, self.facts)
        with tempfile.TemporaryDirectory() as tmp:
            copy_dir = Path(tmp) / "ontology"
            shutil.copytree(ONTOLOGY_DIR, copy_dir)
            path = copy_dir / "adapters" / "inventario_computacao.yaml"
            ad = yaml.safe_load(path.read_text(encoding="utf-8"))
            ad["relacoes"] = []
            path.write_text(yaml.safe_dump(ad, allow_unicode=True, sort_keys=False), encoding="utf-8")
            try:
                summary = reload_source("inventario_computacao", self.graph, self.facts, copy_dir)
                self.assertEqual(summary["edges"], 0)
                n = self.graph.cypher("MATCH ()-[r {regra: 'usa_identidade'}]->() RETURN count(r) AS n")[0]["n"]
                self.assertEqual(n, 0)
                graph_after, facts_after = counts(self.graph, self.facts)
                self.assertEqual({k: v for k, v in graph_after.items() if k != "inventario_computacao"},
                                 {k: v for k, v in graph_before.items() if k != "inventario_computacao"})
                self.assertEqual(facts_after, facts_before)
            finally:
                reload_source("inventario_computacao", self.graph, self.facts)
        self.assertEqual(counts(self.graph, self.facts), (graph_before, facts_before))

    def test_reprocessing_facts_source_keeps_count_and_bu(self):
        before = counts(self.graph, self.facts)
        summary = reload_source("snyk", self.graph, self.facts)
        self.assertEqual(summary["facts"], before[1]["snyk"])
        self.assertEqual(counts(self.graph, self.facts), before)
        doc = self.facts.search("achados", {"size": 1, "query": {"term": {"contexto.id": "ACH-SYNT-00001"}}})
        ctx = doc["hits"]["hits"][0]["_source"]["contexto"]
        self.assertEqual((ctx["bu"], ctx["nivel_de_origem_bu"]), ("Pagamentos", "execucao"))


if __name__ == "__main__":
    unittest.main()
