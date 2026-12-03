"""The agents grounded in the ontology (openspec/changes/ontology-grounded-agents, tasks 1.2 and 2.3).

The guide and the Cypher check need only the ontology folder; the field check uses the real index
mapping and is skipped without the stores.
"""
import shutil
import tempfile
import unittest
from pathlib import Path

from context import facts_query as fq
from context import ontology_guide
from context import readonly_cypher as cy
from context.stores import Facts, StoreError
from ontology import validate

ROOT = Path(__file__).resolve().parent.parent


class Guide(unittest.TestCase):
    def test_says_where_and_how(self):
        g = ontology_guide.guide()
        lines = {l.split("**")[1]: l for l in g.splitlines() if l.startswith("- **")}
        self.assertIn("fact, not an edge: documents in `findings`", lines["AFFECTS"])
        self.assertIn("`context.target.id`", lines["AFFECTS"])
        self.assertIn("CodeFinding", lines["AFFECTS"])
        self.assertIn("`(:Compute)-[:USES_IDENTITY]->(:Identity)`", lines["USES_IDENTITY"])
        self.assertIn("edge attributes: level", lines["ACCESSES"])
        self.assertIn("index `flows`", lines["NetworkFlow"])
        self.assertIn("Hops:", lines["TRIAGEM-IP"])
        self.assertIn("Dados de cartão", g)
        self.assertIn("r.since <= $at", g)
        self.assertLess(len(g.encode()), 30_000)  # measured at about 14 KB with this ontology

    def test_an_edit_under_trial_has_its_own_guide(self):
        tmp = Path(tempfile.mkdtemp()) / "ontology"
        try:
            shutil.copytree(ROOT / "ontology", tmp, ignore=shutil.ignore_patterns("__pycache__", "*.py"))
            text = (tmp / "ontology.yaml").read_text(encoding="utf-8")
            (tmp / "ontology.yaml").write_text(text.replace("  Bucket: {is_a: DataStore}\n",
                                                            "  Bucket: {is_a: DataStore}\n  Queue: {is_a: DataStore}\n"),
                                               encoding="utf-8")
            self.assertIn("- **Queue**", ontology_guide.guide(tmp))
            self.assertNotIn("- **Queue**", ontology_guide.guide())
        finally:
            shutil.rmtree(tmp.parent, ignore_errors=True)


class CypherNames(unittest.TestCase):
    def setUp(self):
        m = validate.load_model()
        self.types, self.rels = ontology_guide.type_names(m), ontology_guide.relationship_names(m)

    def check(self, query):
        return cy.check_names(query, self.types, self.rels)

    def test_wrong_names_with_suggestions(self):
        self.assertEqual(self.check("MATCH (a)-[:ACCESS]->(b:Databse) RETURN a"),
                         ["label Databse is not in the ontology; did you mean Database?",
                          "relationship ACCESS is not in the ontology; did you mean ACCESSES?"])
        self.assertEqual(self.check("MATCH (n) WHERE n:Ghost RETURN n"), ["label Ghost is not in the ontology"])

    def test_right_names_texts_and_maps_pass(self):
        for query in [
            "MATCH (w:Entity:Workload {name: 'x:Y'})-[u:USES_IDENTITY]->(i) RETURN w, u, i",
            "MATCH p=(a:Resource)-[:CAN_ASSUME|ACCESSES*1..3]->(b) RETURN p",
            "MATCH (a)-[r:ACCESSES {level: 'write'}]->(b) WHERE a.name = 'c:D' RETURN a // (:Nope)",
            "MATCH (a)-[r]->(b) RETURN type(r), count(*)",
        ]:
            self.assertEqual(self.check(query), [], query)


def stores_up():
    try:
        Facts().call("GET", "findings/_count")
        return True
    except (StoreError, OSError):
        return False


@unittest.skipUnless(stores_up(), "Elasticsearch is not up")
class FactFields(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fields = fq.mapping_fields(Facts().call("GET", "findings/_mapping"))

    def test_unknown_field_and_text_aggregation(self):
        self.assertEqual(fq.check_fields({"term": {"context.targett.id": "x"}}, None, self.fields),
                         ["field context.targett.id is not in the index; did you mean context.target.id?"])
        problems = fq.check_fields(None, {"a": {"terms": {"field": "title"}}}, self.fields)
        self.assertTrue(problems and "title is text" in problems[0], problems)

    def test_right_fields_pass(self):
        self.assertEqual(fq.check_fields(
            {"bool": {"filter": [{"term": {"context.state": "open"}}, {"match": {"title": "SQL"}},
                                 {"range": {"@timestamp": {"gte": "2026-01-01"}}}]}},
            {"s": {"terms": {"field": "vulnerability.severity"}, "aggs": {"n": {"cardinality": {"field": "context.target.id"}}}}},
            self.fields), [])



@unittest.skipUnless(stores_up(), "the stores are not up")
class InTheTools(unittest.TestCase):
    """run_cypher and search_facts_query refuse wrong names before running (task 2.3)."""

    def setUp(self):
        import neo4j
        from context.stores import Graph, config
        from context.toolbox import Toolbox
        c = config()
        self.driver = neo4j.GraphDatabase.driver("bolt://127.0.0.1:7687", auth=(c.get("NEO4J_USER", "neo4j"),
                                                                              c.get("NEO4J_PASSWORD", "")),
                                                 notifications_min_severity="OFF")
        self.box = Toolbox(Graph(), Facts(), cypher_driver=self.driver)

    def tearDown(self):
        self.driver.close()

    def test_cypher(self):
        from context.toolbox import ToolError
        with self.assertRaisesRegex(ToolError, "did you mean ACCESSES"):
            self.box.run("run_cypher", {"query": "MATCH (a)-[:ACCESS]->(b) RETURN a"})
        r = self.box.run("run_cypher", {"query": "MATCH (a)-[:ACCESSES]->(b) RETURN count(*) AS n"})
        self.assertGreater(r["rows"][0][0], 0)

    def test_search(self):
        from context.toolbox import ToolError
        with self.assertRaisesRegex(ToolError, "title is text"):
            self.box.run("search_facts_query", {"index": "findings", "query": None, "size": 0,
                                                "aggs": {"a": {"terms": {"field": "title"}}}})
        with self.assertRaisesRegex(ToolError, "did you mean context.target.id"):
            self.box.run("search_facts_query", {"index": "findings", "aggs": None, "size": 1,
                                                "query": {"term": {"context.targett.id": "x"}}})


if __name__ == "__main__":
    unittest.main()
