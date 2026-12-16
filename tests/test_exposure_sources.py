"""Exposure to the internet from its sources, through the adapters (openspec/changes/exposure-adapters).

The load tests need the stores with the synthetic data; skipped without them.
"""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import yaml

from context import adapt
from context.adapt import EntityIndex
from context.load import load, reload_source
from context.stores import Facts, Graph, StoreError
from ontology import validate

ROOT = Path(__file__).resolve().parent.parent
SOURCE_DIR = ROOT / "data" / "synthetic"
SOURCES = ("cloud_exposure", "cspm_exposure", "kubernetes_exposure")


class Adapters(unittest.TestCase):
    def test_destination_outside_the_graph_is_pending(self):
        model, adapters = validate.load_model(), validate.load_adapters()
        doc = {"finding": {"id": "x", "setting": "public-read"}, "resource": {"id": "arn:aws:s3:::nowhere"},
               "exposure": {"port": "443", "protocol": "tcp"}, "detected_at": "2026-10-02T00:00:00Z"}
        _, edges, pending = adapt.apply(adapters["cspm_exposure"], [doc], EntityIndex([], model), model.version)
        self.assertEqual((edges, pending), ([], {"cspm_exposure:resource.id:unmatched": ["arn:aws:s3:::nowhere"]}))


class OnTheData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph = Graph()
        try:
            n = cls.graph.cypher("MATCH (:Entity:Internet)-[r:EXPOSES]->() RETURN count(r) AS n")[0]["n"]
        except StoreError as error:
            raise unittest.SkipTest(f"stores unavailable: {error}")
        if not n:
            raise unittest.SkipTest("graph without exposure; run python3 -m context.load")
        cls.c = json.loads((SOURCE_DIR / "scenario.json").read_text(encoding="utf-8"))

    def test_every_exposure_edge_comes_from_a_source(self):
        rows = self.graph.cypher("MATCH (:Entity)-[r:EXPOSES|ROUTES_TO]->(:Entity) "
                                 "RETURN type(r) AS r, r.source AS source, r.rule AS rule ORDER BY r, source")
        self.assertEqual(len(rows), 6)
        self.assertTrue(all(r["source"] in SOURCES and r["rule"] for r in rows), rows)
        self.assertEqual(sorted({r["source"] for r in rows}), list(SOURCES))

    def test_entry_point_in_its_account_with_owner(self):
        row = self.graph.cypher(
            "MATCH (e:Entity:EntryPoint {name: 'lb-api-checkout'})-[:LOCATED_IN]->(s:Entity:Scope) "
            "OPTIONAL MATCH (e)-[:BELONGS_TO]->(b) RETURN e.kind AS kind, e.source AS source, s.name AS scope, "
            "collect(b.name) AS units")[0]
        self.assertEqual((row["kind"], row["source"], row["scope"]), ("load_balancer", "kubernetes_exposure",
                                                                     "pagamentos-prod"))
        self.assertTrue(row["units"])


class Reload(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        OnTheData.setUpClass.__func__(cls)
        cls.facts = Facts()

    def test_entry_point_that_left_the_source_is_deleted(self):
        dev = self.c["traps"]["closed_exposure"]["entry"]
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "ontology"
            shutil.copytree(ROOT / "ontology", folder)
            path = folder / "adapters" / "cloud_exposure.yaml"
            ad = yaml.safe_load(path.read_text(encoding="utf-8"))
            # The load balancers no longer resolve: as if they had left the source.
            ad["entities"]["entry_point"]["create"]["attributes"]["kind"]["values"] = {"other": "load_balancer"}
            path.write_text(yaml.safe_dump(ad, allow_unicode=True, sort_keys=False), encoding="utf-8")
            try:
                summary = reload_source("cloud_exposure", self.graph, self.facts, folder)
                self.assertEqual(summary["pending"], {"cloud_exposure:load_balancer.arn:missing_attribute": 1})
                self.assertEqual(self.graph.cypher("MATCH (n:Entity {id: $id}) RETURN count(n) AS n", id=dev)[0]["n"], 0)
                left = self.graph.cypher("MATCH (:Entity:Internet)-[r:EXPOSES]->(t) WHERE r.source = 'cloud_exposure' "
                                         "RETURN t.name AS name")
                self.assertEqual([r["name"] for r in left], ["bastion-pagamentos"])
                self.assertEqual(self.graph.cypher("MATCH (n:Entity:Internet) RETURN count(n) AS n")[0]["n"], 1)
            finally:
                load(str(SOURCE_DIR), self.graph, self.facts)
        self.assertEqual(self.graph.cypher("MATCH (n:Entity {id: $id}) RETURN count(n) AS n", id=dev)[0]["n"], 1)


if __name__ == "__main__":
    unittest.main()
