"""Network flows: facts, external endpoints and summarised connections (openspec/changes/network-flows), through the
declared adapter vpc_flow (openspec/changes/adapter-time-resolution).

Unit tests with a small entity index; integration tests on the loaded synthetic data (skipped without it).
"""
import json
import unittest
from pathlib import Path

from context import adapt
from context.adapt import EntityIndex
from context.stores import Facts, Graph, StoreError
from ontology import validate

ROOT = Path(__file__).resolve().parent.parent
SCENARIO = ROOT / "data" / "synthetic" / "scenario.json"
MODEL = validate.load_model()
ADAPTER = validate.load_adapters()["vpc_flow"]


def record(flow_id, src, dst, start, end, port=443, size=100):
    return {"flow_id": flow_id, "network": "n", "src_ip": src, "src_port": 1, "dst_ip": dst, "dst_port": port,
            "protocol": "tcp", "bytes": size, "packets": 1, "start": start, "end": end}


def index():
    nodes = [{"id": "a", "type": "Workload"}, {"id": "b", "type": "Workload"}, {"id": "db", "type": "Database"},
             *({"id": f"n/{ip}", "type": "NetworkAddress"} for ip in ("10.0.0.1", "10.0.0.9"))]
    addresses = [("n/10.0.0.1", "a", "2026-01-01T00:00:00Z", "2026-01-02T00:00:00Z"),
                 ("n/10.0.0.1", "b", "2026-01-02T00:00:00Z", None),
                 ("n/10.0.0.9", "db", "2026-01-01T00:00:00Z", None)]
    return EntityIndex(nodes, MODEL, addresses=addresses)


class Units(unittest.TestCase):
    def test_source_by_address_and_time_and_summary(self):
        idx = index()
        facts, edges, pending = adapt.apply(ADAPTER, [
            record("f1", "10.0.0.1", "203.0.113.50", "2026-01-01T10:00:00Z", "2026-01-01T10:01:00Z", size=10),
            record("f2", "10.0.0.1", "203.0.113.50", "2026-01-01T11:00:00Z", "2026-01-01T11:02:00Z", size=20),
            record("f3", "10.0.0.1", "203.0.113.50", "2026-01-03T10:00:00Z", "2026-01-03T10:01:00Z"),
            record("f4", "10.0.0.1", "10.0.0.9", "2026-01-01T12:00:00Z", "2026-01-01T12:00:05Z", port=5432),
            record("f5", "10.0.0.7", "8.8.8.8", "2026-01-01T12:00:00Z", "2026-01-01T12:00:05Z"),
            record("f6", "10.0.0.1", "10.0.0.200", "2026-01-01T13:00:00Z", "2026-01-01T13:00:05Z"),
        ], idx, "0.2.0")
        targets = {d["context"]["id"]: (d["context"].get("target") or {}).get("id") for d in facts}
        self.assertEqual(targets, {"f1": "a", "f2": "a", "f3": "b", "f4": "a", "f5": None, "f6": "a"})
        by_pair = {(e["from"], e["to"]): e["props"] for e in edges}
        a_c2 = by_pair[("a", "external:203.0.113.50")]
        self.assertEqual((a_c2["flows"], a_c2["bytes"], a_c2["since"], a_c2["until"], a_c2["rule"]),
                         (2, 30, "2026-01-01T10:00:00Z", "2026-01-01T11:02:00Z", "flow_connection"))
        self.assertIn(("b", "external:203.0.113.50"), by_pair)
        self.assertEqual(by_pair[("a", "db")]["port"], "5432")
        # f5: nobody held 10.0.0.7 (internal); f6: internal destination that nobody held
        self.assertEqual(pending, {"vpc_flow:dst_ip:no_holder": ["10.0.0.200"], "vpc_flow:src_ip:no_holder": ["10.0.0.7"]})
        from context.load import external_nodes
        self.assertEqual([n["id"] for n in external_nodes(idx, edges)], ["external:203.0.113.50"])  # 8.8.8.8: orphan flow
        f1 = next(d for d in facts if d["context"]["id"] == "f1")
        self.assertEqual((f1["title"], f1["destination"], f1["flow"]["bytes"], f1["@timestamp"]),
                         ("10.0.0.1 → 203.0.113.50:443/tcp", {"id": "external:203.0.113.50", "type": "ExternalEndpoint"},
                          10, "2026-01-01T10:00:00Z"))
        self.assertNotIn("destination", next(d for d in facts if d["context"]["id"] == "f6"))

    def test_summary_across_batches(self):
        from context.load import merge_edges
        idx, edges = index(), {}
        for flow_id, start, end, size in (("f1", "2026-01-01T11:00:00Z", "2026-01-01T11:02:00Z", 20),
                                          ("f2", "2026-01-01T10:00:00Z", "2026-01-01T10:01:00Z", 10)):
            merge_edges(edges, adapt.apply(ADAPTER, [record(flow_id, "10.0.0.1", "203.0.113.50", start, end, size=size)],
                                           idx, "0.2.0")[1])
        (edge,) = edges.values()
        self.assertEqual((edge["props"]["flows"], edge["props"]["bytes"], edge["props"]["since"], edge["props"]["until"]),
                         (2, 30, "2026-01-01T10:00:00Z", "2026-01-01T11:02:00Z"))

    def test_documentation_ranges_are_external(self):
        self.assertFalse(adapt.internal("203.0.113.50"))
        self.assertFalse(adapt.internal("198.51.100.7"))
        self.assertTrue(adapt.internal("10.20.3.17"))
        self.assertTrue(adapt.internal("172.20.0.1"))


def loaded():
    try:
        return SCENARIO.exists() and bool(Graph().cypher("MATCH (n:Entity:ExternalEndpoint) RETURN count(n) AS n")[0]["n"])
    except StoreError:
        return False


@unittest.skipUnless(loaded(), "stores with the synthetic data (with flows) are not loaded")
class OnTheData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = json.loads(SCENARIO.read_text(encoding="utf-8"))
        cls.f = cls.c["flows"]
        cls.graph, cls.facts = Graph(), Facts()

    def flow(self, flow_id):
        r = self.facts.search("flows", {"query": {"term": {"context.id": flow_id}}})
        return r["hits"]["hits"][0]["_source"]

    def test_c2_flows_and_connection(self):
        for fid in self.f["c2"]["flow_ids"]:
            self.assertEqual(self.flow(fid)["context"]["target"]["id"], self.f["c2"]["resource"])
        e = self.graph.cypher("MATCH (a:Entity {id: $a})-[r:CONNECTS_TO]->(b:Entity {id: $b}) RETURN properties(r) AS r",
                              a=self.f["c2"]["resource"], b=self.f["c2"]["destination"])[0]["r"]
        self.assertEqual((e["flows"], e["bytes"], e["since"], e["until"], e["port"], e["source"]),
                         (self.f["c2"]["flows"], self.f["c2"]["bytes"], self.f["c2"]["since"], self.f["c2"]["until"],
                          self.f["c2"]["port"], "vpc_flow"))

    def test_internal_trap_and_orphan(self):
        internal = self.flow(self.f["internal"]["flow_id"])
        self.assertEqual((internal["context"]["target"]["id"], internal["destination"]["id"]),
                         (self.f["internal"]["resource"], self.f["internal"]["destination"]))
        self.assertEqual(self.flow(self.f["trap"]["flow_id"])["context"]["target"]["id"], self.f["trap"]["resource"])
        for fid in self.f["orphans"]:
            self.assertNotIn("target", self.flow(fid)["context"])

    def test_reload_of_the_source_gives_the_same(self):
        from context.load import reload_source
        before = self.graph.cypher("MATCH ()-[r:CONNECTS_TO]->() RETURN count(r) AS n")[0]["n"]
        r = reload_source("vpc_flow", self.graph, self.facts)
        self.assertEqual((r["edges"], r["facts"]), (before, len(self.c["flows"]["c2"]["flow_ids"]) + 3))
        self.assertEqual(self.graph.cypher("MATCH ()-[r:CONNECTS_TO]->() RETURN count(r) AS n")[0]["n"], before)


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(loaded(), "stores with the synthetic data (with flows) are not loaded")
class InTheInvestigation(unittest.TestCase):
    """The triage patterns and the investigation agent see the flows (task 3.3)."""

    @classmethod
    def setUpClass(cls):
        cls.c = json.loads(SCENARIO.read_text(encoding="utf-8"))
        cls.e, cls.f = cls.c["expected"], cls.c["flows"]

    def test_triage_reaches_the_destination_and_the_flows(self):
        from context.investigate import investigate
        for technique, value in (("TRIAGEM-IP", self.c["ip"]), ("TRIAGEM-RECURSO", self.e["resource"])):
            r = investigate(value, self.c["at"], network=self.e["network"] if technique == "TRIAGEM-IP" else None,
                            technique=technique)
            reached = [row["node"]["id"] for row in r["traversal"]["external_connections"]]
            self.assertEqual(reached, [self.f["c2"]["destination"]], technique)
            flows_of = sorted(d["context"]["id"] for d in r["facts"]["flows"])
            self.assertEqual(flows_of, sorted(self.f["c2"]["flow_ids"] + [self.f["internal"]["flow_id"]]), technique)
            self.assertEqual(r["fact_totals"]["flows"], len(flows_of), technique)

    def test_agent_searches_the_flows_with_totals(self):
        from context.toolbox import Toolbox
        box = Toolbox(Graph(), Facts())
        r = box.run("search_facts_query", {"index": "flows", "size": 2, "aggs": None, "query": {
            "term": {"context.target.id": self.f["c2"]["resource"]}}})
        self.assertEqual((r["returned"], r["total"], r["omitted"]), (2, 4, 2))
        self.assertIn("dst_ip", r["documents"][0]["flow"])
        # The flow fields are keywords: they aggregate (found with the real model, which tried it).
        by_destination = box.run("search_facts_query", {"index": "flows", "size": 0, "query": None, "aggs": {
            "to": {"terms": {"field": "destination.id", "size": 10}},
            "ip": {"terms": {"field": "flow.dst_ip", "size": 10}}}})
        counts = {b["key"]: b["count"] for b in by_destination["aggregations"]["to"]["buckets"]}
        self.assertEqual(counts[self.f["c2"]["destination"]], self.f["c2"]["flows"])
        self.assertIn("203.0.113.50", [b["key"] for b in by_destination["aggregations"]["ip"]["buckets"]])
