"""Every cut result comes with its total (openspec/changes/bounded-lists, task 3.1).

The limits are lowered in the tests so that the synthetic data passes them. Needs the stores
loaded with the synthetic data; skipped otherwise.
"""
import functools
import json
import unittest
from unittest import mock

from fastapi.testclient import TestClient

from context import investigate as investigation
from context import tools
from portal.api import graph as graph_routes
from portal.api.app import create_app
from portal.api.results import MemoryResults
from tests.portal_support import SETTINGS, Keys, MemoryAudit
from tests.test_portal_graph import SCENARIO, stores_ready


@unittest.skipUnless(stores_ready(), "stores with the synthetic data are not up")
class Totals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = json.loads(SCENARIO.read_text(encoding="utf-8"))
        cls.e = cls.c["expected"]
        cls.keys, cls.results = Keys(), MemoryResults()
        cls.app = create_app(settings=SETTINGS, keys=cls.keys, audit=MemoryAudit(), results=cls.results)
        cls.client = TestClient(cls.app)

    @classmethod
    def tearDownClass(cls):
        cls.app.state.neo4j.close()

    def traversal(self, **body):
        r = self.client.post("/api/traversal", json={"technique": "T1071", "value": self.c["ip"], "at": self.c["at"],
                                                     **body}, headers=self.keys.header("reader"))
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def test_fact_groups_carry_the_real_total(self):
        small = functools.partial(tools.search_facts_with_totals, limit=2)
        with mock.patch.object(investigation, "search_facts_with_totals", small):
            r = self.traversal(network=self.e["network"])
        repo = r["facts"]["repository_findings"]
        self.assertEqual(len(repo), 2)
        self.assertEqual(r["fact_totals"]["repository_findings"], len(self.e["facts"]["repository_findings"]))
        self.assertGreater(r["fact_totals"]["repository_findings"], 2)

    def test_candidates_are_capped_with_the_total(self):
        with mock.patch.object(investigation, "MAX_CANDIDATES", 1):
            r = self.traversal()
        self.assertEqual((len(r["candidates"]), r["candidates_total"], r["ambiguous"]), (1, 2, True))
        self.assertEqual(r["hops"], [])

    def test_entity_search_total(self):
        r = self.client.get("/api/entities", params={"q": "pagamentos", "limit": 2},
                            headers=self.keys.header("reader")).json()
        self.assertEqual(len(r["entities"]), 2)
        self.assertGreater(r["total"], 2)

    def test_cypher_total_when_cut(self):
        query = "MATCH (n:Entity) RETURN n.id AS id"
        everything = self.app.state.new_graph().cypher("MATCH (n:Entity) RETURN count(n) AS n")[0]["n"]
        with mock.patch.object(graph_routes, "MAX_ROWS", 5):
            r = self.client.post("/api/cypher", json={"query": query}, headers=self.keys.header("tester")).json()
        self.assertEqual((r["row_count"], r["truncated"], r["total"]), (5, True, everything))
        whole = self.client.post("/api/cypher", json={"query": query + " LIMIT 3"},
                                 headers=self.keys.header("tester")).json()
        self.assertEqual((whole["truncated"], whole["total"]), (False, 3))

    def test_runs_total(self):
        for i in range(3):
            self.results.save({"kind": "triage", "run": f"tri-000000000{i}", "person": "t", "summary": "ok", "detail": {}})
        r = self.client.get("/api/agent/runs", params={"kind": "triage"}, headers=self.keys.header("reader")).json()
        self.assertEqual((len(r["runs"]), r["total"]), (3, 3))


if __name__ == "__main__":
    unittest.main()
