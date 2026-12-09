"""The Cypher assistant against the real Anthropic API, on the synthetic data (cypher-assistant 5.1).

Skipped without ANTHROPIC_API_KEY or without the stores loaded with the synthetic scenario. Each
reference question must give a query that passes the checks, runs in a read session and returns
the expected entity. At most a handful of questions, so that a run costs little.
"""
import json
import unittest

from ontology import validate
from portal.api import agent
from portal.api import cypher_assistant as ca
from tests.test_portal_graph import stores_ready

REFERENCE = [
    {"question": "Quais workloads rodam no cluster eks-pagamentos?",
     "types": {"Workload", "Cluster"}, "relationships": {"RUNS_ON"}, "expect": "api-checkout"},
    {"question": "Quantos workloads rodam em cada cluster?",
     "types": {"Workload", "Cluster"}, "relationships": {"RUNS_ON"}, "expect": "eks-pagamentos"},
    {"question": "Que imagem o workload api-checkout usa?",
     "types": {"Workload", "Image"}, "relationships": set(), "expect": "api-checkout"},
]

SETTINGS = agent.settings()


@unittest.skipUnless(SETTINGS["enabled"], f"live API test: {SETTINGS['reason']}")
@unittest.skipUnless(stores_ready(), "stores with the synthetic data are not up")
class Live(unittest.TestCase):
    def test_reference_questions(self):
        from context.readonly_cypher import run_read_only, to_json
        from portal.api.app import LazyDriver
        driver = LazyDriver()
        client = agent.default_client(SETTINGS["key"])
        try:
            for ref in REFERENCE:
                with self.subTest(question=ref["question"]):
                    out = ca.assist_work(client, SETTINGS["model"], validate.ROOT, ref["question"])
                    self.assertEqual((out["status"], out["checked"]), ("delivered", True), out)
                    self.assertLessEqual(ref["types"], set(out["types"]), out["query"])
                    self.assertLessEqual(ref["relationships"], set(out["relationships"]), out["query"])
                    columns, records = run_read_only(driver(), out["query"])
                    graph = {"nodes": {}, "edges": {}}
                    rows = [[to_json(r[c], graph) for c in columns] for r in records]
                    self.assertIn(ref["expect"], json.dumps(rows, ensure_ascii=False, default=str), out["query"])
        finally:
            driver.close()


if __name__ == "__main__":
    unittest.main()
