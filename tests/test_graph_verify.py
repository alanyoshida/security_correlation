"""Graph verifier: each defect class, the cases that are not defects, and the coverage
measured with defects planted in a loaded synthetic graph (tests/data/loaded_graph.json).

The graph fixture is the synthetic graph exported from Neo4j in the third experiment,
translated by ontology/grammar/name_map.yaml. The ontology is the full example in
tests/data plus, for the coverage, the project's own declarations of the graph
(tests/data/graph_ontology.yaml).
"""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timezone
from pathlib import Path

from context import verify
from ontology import language, model
from tests import graph_mutants

DATA = Path(__file__).resolve().parent / "data"
NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)
EDGE = {"source": "synthetic", "since": "2026-01-01T00:00:00Z"}


def example_model():
    return model.build(language.read(DATA / "full_ontology.yaml"))


def graph():
    """A small valid graph of the full example ontology."""
    nodes = [
        {"id": "z1", "type": "Zone", "props": {"name": "zone 1"}},
        {"id": "z2", "type": "Zone", "props": {"name": "zone 2"}},
        {"id": "t1", "type": "Team", "props": {"name": "team 1"}},
        {"id": "s1", "type": "Server", "props": {"name": "server 1", "tier": "gold", "public": True, "replicas": 2}},
        {"id": "b1", "type": "Bucket", "props": {"name": "logs", "region": "sa-east-1", "tier": "silver"}},
    ]
    edges = [
        {"from": "s1", "relationship": "LIVES_IN", "to": "z1", "props": dict(EDGE)},
        {"from": "b1", "relationship": "LIVES_IN", "to": "z2", "props": dict(EDGE)},
        {"from": "z1", "relationship": "ADJACENT_TO", "to": "z2", "props": dict(EDGE)},
        {"from": "s1", "relationship": "OWNED_BY", "to": "t1", "props": dict(EDGE)},
        {"from": "s1", "relationship": "SERVES", "to": "b1", "props": {**EDGE, "level": "silver"}},
    ]
    return nodes, edges


class Base(unittest.TestCase):
    def setUp(self):
        self.m = example_model()
        self.nodes, self.edges = graph()

    def found(self):
        return verify.verify(self.m, self.nodes, self.edges, now=NOW)

    def classes(self):
        return {code for code, _, _ in self.found()}

    def node(self, id_):
        return next(n for n in self.nodes if n["id"] == id_)

    def edge(self, relationship):
        return next(e for e in self.edges if e["relationship"] == relationship)


class ValidGraph(Base):
    def test_valid_graph_has_no_defect(self):
        self.assertEqual(self.found(), [])

    def test_closed_edge_is_not_a_defect(self):
        self.edge("ADJACENT_TO")["props"]["until"] = "2026-02-01T00:00:00Z"
        self.assertEqual(self.found(), [])

    def test_mixin_side_accepts_the_type_that_applies_it(self):
        self.edges.append({"from": "b1", "relationship": "OWNED_BY", "to": "t1",
                           "props": {**EDGE, "since": "2027-01-01T00:00:00Z"}})
        self.edge("OWNED_BY")["props"]["until"] = "2026-06-01T00:00:00Z"
        self.assertEqual(self.found(), [])

    def test_inferred_edge_with_confidence(self):
        self.edge("LIVES_IN")["props"].update(source="inferred", confidence=0.8)
        self.assertEqual(self.found(), [])


class Nodes(Base):
    def test_unknown_type(self):
        self.node("z1")["type"] = "Ghost"
        self.assertIn("D01", self.classes())

    def test_abstract_type_and_mixin(self):
        self.node("s1")["type"] = "Asset"
        self.node("b1")["type"] = "Ownable"
        self.assertEqual([c for c, _, _ in self.found() if c == "D02"], ["D02", "D02"])

    def test_required_property_missing(self):
        del self.node("b1")["props"]["region"]
        self.assertEqual(self.found(), [("D11", "node b1", "region: missing")])

    def test_value_not_in_the_list(self):
        self.node("b1")["props"]["tier"] = "platinum"
        self.assertEqual(self.found(), [("D16", "node b1", "tier: 'platinum' is not in Tier")])

    def test_wrong_kind_and_out_of_range(self):
        self.node("s1")["props"]["replicas"] = -1
        self.node("b1")["props"]["created_at"] = "yesterday"
        self.assertEqual(self.classes(), {"D14", "D09"})

    def test_unique_key_repeated(self):
        self.nodes.append({"id": "b2", "type": "Bucket", "props": {"name": "logs", "region": "sa-east-1"}})
        self.edges.append({"from": "b2", "relationship": "LIVES_IN", "to": "z1", "props": dict(EDGE)})
        found = self.found()
        self.assertEqual([(c, e) for c, e, _ in found], [("D12", "node b1"), ("D12", "node b2")])

    def test_composite_key_with_one_different_value_is_not_repeated(self):
        self.nodes.append({"id": "b2", "type": "Bucket", "props": {"name": "logs", "region": "us-east-1"}})
        self.edges.append({"from": "b2", "relationship": "LIVES_IN", "to": "z1", "props": dict(EDGE)})
        self.assertEqual(self.found(), [])

    def test_node_rule(self):
        self.node("s1")["props"]["tier"] = "silver"
        self.assertEqual(self.found(), [("D13", "node s1", "rule not met: A public asset must be gold.")])


class Edges(Base):
    def test_unknown_relationship(self):
        self.edges.append({"from": "s1", "relationship": "TALKS_TO", "to": "b1", "props": dict(EDGE)})
        self.assertEqual(self.classes(), {"D05"})

    def test_origin_and_target_not_accepted(self):
        self.edges.append({"from": "z1", "relationship": "SERVES", "to": "t1", "props": {**EDGE, "level": "gold"}})
        found = self.found()
        self.assertIn("D03", {c for c, _, _ in found})
        self.assertIn("D04", {c for c, _, _ in found})
        self.assertTrue(any("accepted: Server" in msg for _, _, msg in found), found)

    def test_edge_to_missing_node(self):
        self.edges.append({"from": "s1", "relationship": "LIVES_IN", "to": "nowhere", "props": dict(EDGE)})
        self.assertEqual(self.classes(), {"D10"})

    def test_facts_relationship_in_the_graph(self):
        self.nodes.append({"id": "a1", "type": "Alert", "props": {}})
        self.edges.append({"from": "a1", "relationship": "ABOUT", "to": "s1", "props": dict(EDGE)})
        self.assertIn("D15", self.classes())

    def test_edge_without_source_or_since(self):
        del self.edge("LIVES_IN")["props"]["source"]
        del self.edge("ADJACENT_TO")["props"]["since"]
        self.assertEqual(self.classes(), {"D06", "D07"})

    def test_end_before_start(self):
        self.edge("ADJACENT_TO")["props"]["until"] = "2025-12-31T00:00:00Z"
        self.assertEqual(self.classes(), {"D08"})

    def test_since_that_is_not_a_date(self):
        self.edge("ADJACENT_TO")["props"]["since"] = "ontem"
        self.assertEqual(self.found(), [("D09", "edge z1 -ADJACENT_TO-> z2", "since: 'ontem' is not datetime")])

    def test_confidence_out_of_range(self):
        self.edge("LIVES_IN")["props"].update(source="inferred", confidence=1.5)
        self.assertEqual(self.classes(), {"D14"})

    def test_inferred_without_confidence(self):
        self.edge("LIVES_IN")["props"]["source"] = "inferred"
        found = self.found()
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0][0], "D13")
        self.assertIn("An inferred edge must say how confident it is.", found[0][2])

    def test_relationship_rule_and_attribute(self):
        self.edge("SERVES")["props"]["level"] = "gold"
        self.assertEqual(self.classes(), {"D13"})
        del self.edge("SERVES")["props"]["level"]
        self.assertEqual(self.classes(), {"D11"})


class Restrictions(Base):
    def test_node_without_required_relationship(self):
        self.edges = [e for e in self.edges if not (e["from"] == "b1" and e["relationship"] == "LIVES_IN")]
        self.assertEqual(self.found(), [("D17", "node b1", "no current LIVES_IN edge")])

    def test_required_relationship_that_ended(self):
        self.edge("LIVES_IN")["props"]["until"] = "2026-06-01T00:00:00Z"
        self.assertEqual(self.classes(), {"D17"})

    def test_two_sources_at_the_same_time(self):
        self.edges.append({"from": "b1", "relationship": "OWNED_BY", "to": "t1", "props": dict(EDGE)})
        found = self.found()
        self.assertEqual([(c, e) for c, e, _ in found], [("D18", "node t1")])

    def test_two_sources_one_after_the_other(self):
        self.edge("OWNED_BY")["props"]["until"] = "2026-06-01T00:00:00Z"
        self.edges.append({"from": "b1", "relationship": "OWNED_BY", "to": "t1",
                           "props": {**EDGE, "since": "2026-06-01T00:00:00Z"}})
        self.assertEqual(self.found(), [])


class Coverage(unittest.TestCase):
    """180 graphs with one planted defect each (18 classes) and 41 valid controls."""

    @classmethod
    def setUpClass(cls):
        cls.m = model.build(language.read(DATA / "graph_ontology.yaml"))
        cls.graph = json.loads((DATA / "loaded_graph.json").read_text(encoding="utf-8"))
        cls.batch = graph_mutants.generate(cls.graph, cls.m)

    def test_original_graph_is_clean(self):
        self.assertEqual(verify.verify(self.m, self.graph["nodes"], self.graph["edges"], now=NOW), [])

    def test_every_planted_defect_is_found_in_its_class(self):
        missed = []
        for name, number, g in self.batch:
            if name.startswith("D"):
                classes = {c for c, _, _ in verify.verify(self.m, g["nodes"], g["edges"], now=NOW)}
                if name not in classes:
                    missed.append(f"{name}#{number}: {sorted(classes)}")
        self.assertEqual(missed, [])
        self.assertEqual(sum(1 for n, _, _ in self.batch if n.startswith("D")), 180)

    def test_no_false_alarm_in_the_controls(self):
        alarms = []
        controls = [(n, k, g) for n, k, g in self.batch if n.startswith("N")]
        for name, number, g in controls:
            found = verify.verify(self.m, g["nodes"], g["edges"], now=NOW)
            if found:
                alarms.append(f"{name}#{number}: {found[:2]}")
        self.assertEqual(alarms, [])
        self.assertEqual(len(controls), 41)


class CommandLine(unittest.TestCase):
    def run_main(self, nodes, edges, *args):
        rows = {verify.NODES_QUERY: [{"id": n["id"], "type": n["type"], "props": {**n["props"], "id": n["id"], "type": n["type"]}}
                                     for n in nodes],
                verify.EDGES_QUERY: edges}
        out = io.StringIO()
        with redirect_stdout(out):
            code = verify.main(["--ontology", self.folder.name, *args], run=lambda q: rows[q])
        return code, out.getvalue()

    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        (Path(cls.folder.name) / "ontology.yaml").write_text((DATA / "full_ontology.yaml").read_text(encoding="utf-8"),
                                                            encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_clean_graph_exits_zero(self):
        nodes, edges = graph()
        code, out = self.run_main(nodes, edges)
        self.assertEqual((code, out.strip()), (0, "no defects"))

    def test_defect_exits_non_zero_with_the_summary(self):
        nodes, edges = graph()
        del nodes[4]["props"]["region"]
        code, out = self.run_main(nodes, edges, "--json")
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(out)["summary"], {"D11": 1})


class ReadGraph(unittest.TestCase):
    def test_id_and_type_are_not_repeated_in_the_properties(self):
        rows = {verify.NODES_QUERY: [{"id": "x", "type": "Zone", "props": {"id": "x", "type": "Zone", "name": "z"}}],
                verify.EDGES_QUERY: [{"from": "x", "relationship": "ADJACENT_TO", "to": "x", "props": None}]}
        nodes, edges = verify.read_graph(lambda q: rows[q])
        self.assertEqual(nodes, [{"id": "x", "type": "Zone", "props": {"name": "z"}}])
        self.assertEqual(edges[0]["props"], {})


if __name__ == "__main__":
    unittest.main()
