"""Configuration history of the resources, loaded (openspec/changes/resource-config).

Needs the stores with the synthetic data; skipped without them.
"""
import json
import unittest
from pathlib import Path

from context import adapt, config_history
from context.adapt import EntityIndex
from context.toolbox import Toolbox
from context.tools import search_facts, traverse
from context.stores import Facts, Graph, StoreError
from ontology import validate

ROOT = Path(__file__).resolve().parent.parent
SOURCE_DIR = ROOT / "data" / "synthetic"
CONFIG_SOURCES = ("aws_config", "config_inventory")


class OnTheData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph, cls.facts = Graph(), Facts()
        try:
            n = cls.facts.call("GET", "config_changes/_count")["count"]
        except StoreError as error:
            raise unittest.SkipTest(f"stores unavailable: {error}")
        if not n:
            raise unittest.SkipTest("no configuration changes; run python3 -m context.load")
        cls.c = json.loads((SOURCE_DIR / "scenario.json").read_text(encoding="utf-8"))["configuration"]

    def changes(self, query):
        return [h["_source"] for h in self.facts.search("config_changes", {"size": 50, "query": query})["hits"]["hits"]]

    def test_every_change_loaded_with_a_target(self):
        by_source = {"query": {"term": {"context.source": "aws_config"}}}
        self.assertEqual(self.facts.call("POST", "config_changes/_count", by_source)["count"], self.c["changes"])
        without = self.facts.search("config_changes", {"size": 0, "query": {"bool": {"must_not": {
            "exists": {"field": "context.target.id"}}}}})["hits"]["total"]["value"]
        self.assertEqual(without, 0)
        pending = json.loads((SOURCE_DIR / "pending.json").read_text(encoding="utf-8"))
        self.assertFalse([k for k in pending if k.split(":")[0] in CONFIG_SOURCES + ("cloud_exposure",)], pending)

    def test_logs_turned_off(self):
        expected = self.c["logs_turned_off"]
        [doc] = self.changes({"bool": {"filter": [{"term": {"change.setting": "logging"}},
                                                  {"term": {"@timestamp": expected["at"]}}]}})
        self.assertEqual((doc["context"]["target"]["id"], doc["change"]["before"], doc["change"]["after"]),
                         (expected["target"], expected["before"], expected["after"]))
        self.assertEqual(doc["context"]["target"]["type"], "Bucket")
        self.assertNotIn("actor", doc["context"])

    def test_snapshot_shared_and_backup_deleted(self):
        rows = {r["id"]: r for r in self.graph.cypher(
            "MATCH (s:Entity)-[r:SNAPSHOT_OF|BACKUP_OF]->(d:Entity) RETURN s.id AS id, labels(s) AS labels, "
            "type(r) AS r, d.id AS of, r.until AS until, r.source AS source")}
        snapshot, backup = rows[self.c["snapshot"]["id"]], rows[self.c["backup"]["id"]]
        self.assertEqual((snapshot["r"], snapshot["of"], snapshot["until"]), ("SNAPSHOT_OF", self.c["snapshot"]["of"], None))
        self.assertIn("DataStore", snapshot["labels"])
        self.assertEqual((backup["r"], backup["of"], backup["until"]), ("BACKUP_OF", self.c["backup"]["of"],
                                                                       self.c["backup"]["until"]))
        [shared] = self.changes({"term": {"change.setting": "shared_with"}})
        self.assertIn(self.c["snapshot"]["shared_with"], shared["change"]["after"])
        self.assertEqual(shared["context"]["target"]["id"], self.c["snapshot"]["of"])

    def test_no_other_edge_from_the_configuration(self):
        rows = self.graph.cypher("MATCH (:Entity)-[r]->(:Entity) WHERE r.source IN $sources "
                                 "RETURN DISTINCT type(r) AS r ORDER BY r", sources=list(CONFIG_SOURCES))
        self.assertEqual([r["r"] for r in rows], ["BACKUP_OF", "LOCATED_IN", "SNAPSHOT_OF"])

    def test_closed_exposure_from_the_history(self):
        [row] = self.graph.cypher("MATCH (:Entity:Internet)-[r:EXPOSES]->(e:Entity {name: 'lb-api-checkout-dev'}) "
                                  "RETURN r.source AS source, r.until AS until, r.opened_by AS opened_by")
        self.assertEqual(row, {"source": "cloud_exposure", "until": "2026-11-15T00:00:00Z",
                               "opened_by": "sg-0e3f-checkout-dev-443"})
        [closing] = self.changes({"bool": {"filter": [{"term": {"change.setting": "ingress_rules"}},
                                                      {"term": {"@timestamp": "2026-11-15T00:00:00Z"}}]}})
        self.assertEqual(closing["context"]["target"]["type"], "EntryPoint")

    def test_region_on_the_resource_and_the_fact(self):
        expected = self.c["off_region"]
        [row] = self.graph.cypher("MATCH (n:Entity {id: $id}) RETURN n.region AS region", id=expected["resource"])
        self.assertEqual(row["region"], expected["region"])
        [created] = self.changes({"bool": {"filter": [{"term": {"context.target.id": expected["resource"]}},
                                                      {"term": {"change.setting": "status"}}]}})
        self.assertEqual(created["cloud"]["region"], expected["region"])

    def test_resource_outside_the_graph_is_pending(self):
        model, adapters = validate.load_model(), validate.load_adapters()
        doc = {"change_id": "x", "@timestamp": "2026-11-01T00:00:00Z", "target": {"arn": "arn:aws:s3:::nowhere"},
               "resource": {"arn": "arn:aws:s3:::nowhere"}, "change": {"setting": "logging"}}
        facts, edges, pending = adapt.apply(adapters["aws_config"], [doc], EntityIndex.from_graph(self.graph, model),
                                            model.version)
        self.assertEqual(pending, {"aws_config:target.arn:unmatched": ["arn:aws:s3:::nowhere"]})
        self.assertNotIn("target", facts[0]["context"])
        self.assertEqual(edges, [])

    def test_agent_searches_the_configuration_index(self):
        target = self.c["logs_turned_off"]["target"]
        r = Toolbox(self.graph, self.facts).run("search_facts_query", {
            "index": "config_changes", "size": 10, "aggs": None,
            "query": {"bool": {"filter": [{"term": {"context.target.id": target}}]}}})
        self.assertEqual(r["total"], 3)  # created, logs on, logs off
        self.assertEqual(sorted(h["change"]["setting"] for h in r["documents"]), ["logging", "logging", "status"])

    def test_resource_triage_brings_the_recent_changes(self):
        pattern = validate.load_pattern("TRIAGEM-RECURSO")
        at = "2026-11-20T03:12:00Z"
        db = self.c["snapshot"]["of"]
        found = search_facts(self.facts, validate.load_model(), pattern, traverse(self.graph, pattern, [db], at),
                             at=at)["configuration_changes"]
        self.assertEqual(sorted(d["change"]["setting"] for d in found),
                         ["backup_retention", "backup_status", "shared_with", "status", "status", "status"])

    def test_rederive_from_the_raw_index_gives_the_same_data(self):
        before = self.facts.call("GET", "config_changes/_count")["count"]
        edges = lambda: self.graph.cypher("MATCH (:Entity)-[r]->(:Entity) WHERE r.source IN $s RETURN count(r) AS n",
                                          s=list(config_history.DERIVED))[0]["n"]
        count = edges()
        summary = config_history.rederive(self.graph, self.facts)
        self.assertEqual(summary["sources"]["aws_config"]["documents"], self.c["changes"])
        self.assertEqual(self.facts.call("GET", "config_changes/_count")["count"], before)
        self.assertEqual(edges(), count)


if __name__ == "__main__":
    unittest.main()
