"""Reprocessing of a single source. Needs the stores loaded; skipped without them."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import yaml

from context.stores import StoreError, Facts, Graph
from context.load import load, reload_source
from synthetic import generate

ONTOLOGY_DIR = Path(__file__).resolve().parent.parent / "ontology"
SOURCE_DIR = Path(__file__).resolve().parent.parent / "data" / "synthetic"


def counts(graph, facts):
    by_source = {l["source"]: l["n"] for l in graph.cypher(
        "MATCH (:Entity)-[r]->(:Entity) RETURN coalesce(r.source, '-') AS source, count(r) AS n")}
    findings = facts.call("POST", "findings/_search", {"size": 0, "aggs": {
        "f": {"terms": {"field": "context.source", "size": 50}}}})["aggregations"]["f"]["buckets"]
    return by_source, {b["key"]: b["doc_count"] for b in findings}


class ReloadSource(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph, cls.facts = Graph(), Facts()
        try:
            n = cls.graph.cypher("MATCH ()-[r:USES_IDENTITY {rule: 'compute_uses_identity_identity'}]->() RETURN count(r) AS n")[0]["n"]
            cls.facts.call("GET", "raw-compute_inventory/_count")
        except StoreError as error:
            raise unittest.SkipTest(f"stores unavailable: {error}")
        if not n:
            raise unittest.SkipTest("graph without adapter edges; run python3 -m context.load")

    def test_remove_rule_and_reprocess(self):
        graph_before, facts_before = counts(self.graph, self.facts)
        with tempfile.TemporaryDirectory() as tmp:
            copy_dir = Path(tmp) / "ontology"
            shutil.copytree(ONTOLOGY_DIR, copy_dir)
            path = copy_dir / "adapters" / "compute_inventory.yaml"
            ad = yaml.safe_load(path.read_text(encoding="utf-8"))
            ad["relationships"] = []
            path.write_text(yaml.safe_dump(ad, allow_unicode=True, sort_keys=False), encoding="utf-8")
            try:
                summary = reload_source("compute_inventory", self.graph, self.facts, copy_dir)
                self.assertEqual(summary["edges"], 0)
                n = self.graph.cypher("MATCH ()-[r:USES_IDENTITY {rule: 'compute_uses_identity_identity'}]->() RETURN count(r) AS n")[0]["n"]
                self.assertEqual(n, 0)
                graph_after, facts_after = counts(self.graph, self.facts)
                self.assertEqual({k: v for k, v in graph_after.items() if k != "compute_inventory"},
                                 {k: v for k, v in graph_before.items() if k != "compute_inventory"})
                self.assertEqual(facts_after, facts_before)
            finally:
                reload_source("compute_inventory", self.graph, self.facts)
        self.assertEqual(counts(self.graph, self.facts), (graph_before, facts_before))

    def test_reprocessing_facts_source_keeps_count_and_bu(self):
        before = counts(self.graph, self.facts)
        summary = reload_source("snyk", self.graph, self.facts)
        self.assertEqual(summary["facts"], before[1]["snyk"])
        self.assertEqual(counts(self.graph, self.facts), before)
        doc = self.facts.search("findings", {"size": 1, "query": {"term": {"context.id": "ACH-SYNT-00001"}}})
        ctx = doc["hits"]["hits"][0]["_source"]["context"]
        self.assertEqual((ctx["business_unit"], ctx["business_unit_origin_level"]), ("Pagamentos", "execution"))



class LoadWithDefect(unittest.TestCase):
    """The load runs the graph verifier at the end, counts the defects by class and keeps the data."""

    @classmethod
    def setUpClass(cls):
        cls.graph, cls.facts = Graph(), Facts()
        try:
            cls.graph.cypher("RETURN 1")
            cls.facts.call("GET", "_cluster/health")
        except StoreError as error:
            raise unittest.SkipTest(f"stores unavailable: {error}")
        if not (SOURCE_DIR / "graph.json").exists():
            raise unittest.SkipTest("synthetic data not generated")

    def test_defect_is_counted_and_the_load_is_kept(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)
            generate.generate(dest)
            data = json.loads((dest / "graph.json").read_text(encoding="utf-8"))
            image = next(n for n in data["nodes"] if n["type"] == "Image")
            del image["props"]["digest"]  # Image declares digest as required
            (dest / "graph.json").write_text(json.dumps(data), encoding="utf-8")
            try:
                summary = load(dest, self.graph, self.facts)
                self.assertEqual(summary["defects"], {"D11": 1})
                self.assertTrue(summary["consistent"])
                rows = self.graph.cypher("MATCH (n:Entity:Image {id: $id}) RETURN n.digest AS digest", id=image["id"])
                self.assertEqual(rows, [{"digest": None}])
            finally:
                restored = load(SOURCE_DIR, self.graph, self.facts)
        self.assertEqual(restored["defects"], {})
        self.assertTrue(restored["consistent"])


if __name__ == "__main__":
    unittest.main()
