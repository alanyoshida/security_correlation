"""Management calls of the cloud as facts (openspec/changes/archive/2026-12-09-cloudtrail-management-events): ApiCall in the
api_calls index, with the caller as actor and what the call acted on as target, never in the graph.

The adapter tests run on documents in memory; the others on the loaded synthetic scenario.
"""
import json
import unittest
from pathlib import Path

from context import adapt
from context.load import reload_source
from context.stores import Facts, Graph, StoreError
from context.tools import search_facts, traverse
from context.toolbox import Toolbox
from ontology import validate

SOURCE_DIR = Path(__file__).resolve().parent.parent / "data" / "synthetic"
ACCOUNT = "222222222201"
CHECKOUT = f"arn:aws:iam::{ACCOUNT}:role/api-checkout-role"
CROSS = f"arn:aws:iam::{ACCOUNT}:role/conciliacao-cross-role"
PERSON = f"arn:aws:iam::{ACCOUNT}:user/ana.exemplo"
BUCKET = "arn:aws:s3:::comprovantes-pagamentos"


def stores_up():
    try:
        return Facts().call("GET", "api_calls/_count")["count"] > 0 and (SOURCE_DIR / "scenario.json").exists()
    except (StoreError, KeyError):
        return False


def call(event_id, caller, action, target=None, error=None):
    trail = {"user_identity": {"arn": caller}}
    if target:
        trail["resources"] = {"arn": target}
    if error:
        trail["error_code"] = error
    return {"@timestamp": "2026-11-20T02:58:00Z", "event": {"id": event_id, "action": action,
                                                            "provider": "sts.amazonaws.com",
                                                            "outcome": "failure" if error else "success"},
            "aws": {"cloudtrail": trail}, "cloud": {"provider": "aws", "account": {"id": ACCOUNT}}}


class Adapter(unittest.TestCase):
    def setUp(self):
        self.model = validate.load_model()
        self.adapter = validate.load_adapters()["cloudtrail_management"]
        nodes = [{"id": CHECKOUT, "type": "WorkloadIdentity", "props": {"name": "api-checkout-role"}},
                 {"id": CROSS, "type": "WorkloadIdentity", "props": {"name": "conciliacao-cross-role"}},
                 {"id": BUCKET, "type": "Bucket", "props": {"name": "comprovantes-pagamentos"}}]
        self.index = adapt.EntityIndex.from_file(nodes, self.model, [])

    def apply(self, docs):
        return adapt.apply(self.adapter, docs, self.index, self.model.version)

    def test_assumed_role_with_actor_and_target(self):
        session = f"arn:aws:sts::{ACCOUNT}:assumed-role/api-checkout-role/sessao-1"
        facts, edges, pending = self.apply([call("e-1", session, "AssumeRole", CROSS)])
        c = facts[0]["context"]
        self.assertEqual((c["type"], c["actor"]["id"], c["target"]["id"]), ("ApiCall", CHECKOUT, CROSS))
        self.assertEqual(facts[0]["api_call"]["action"], "AssumeRole")
        self.assertEqual(facts[0]["api_call"]["outcome"], "success")
        # A target that is an identity is not pending as an unknown resource.
        self.assertEqual((list(edges), pending), ([], {}))

    def test_resource_target_and_denied_call(self):
        facts, _, pending = self.apply([call("e-1", CHECKOUT, "PutBucketPolicy", BUCKET, error="AccessDenied")])
        self.assertEqual(facts[0]["context"]["target"]["id"], BUCKET)
        self.assertEqual((facts[0]["api_call"]["outcome"], facts[0]["api_call"]["error"]), ("failure", "AccessDenied"))
        self.assertEqual(pending, {})

    def test_call_without_target(self):
        facts, _, pending = self.apply([call("e-1", CHECKOUT, "GetCallerIdentity")])
        self.assertEqual(facts[0]["context"]["actor"]["id"], CHECKOUT)
        self.assertFalse(facts[0]["context"].get("target"))
        self.assertEqual(pending, {})

    def test_unknown_caller_or_target_is_pending(self):
        stranger = f"arn:aws:iam::{ACCOUNT}:role/desconhecida-role"
        _, edges, pending = self.apply([call("e-1", stranger, "AssumeRole", CROSS),
                                        call("e-2", CHECKOUT, "AssumeRole", f"arn:aws:iam::{ACCOUNT}:role/outra-role")])
        self.assertEqual(list(edges), [])
        self.assertIn(stranger, pending["cloudtrail_management:aws.cloudtrail.user_identity.arn:unmatched"])
        self.assertTrue(any(k.startswith("cloudtrail_management:aws.cloudtrail.resources.arn:") for k in pending))


@unittest.skipUnless(stores_up(), "stores with the synthetic data are not up")
class Scenario(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = json.loads((SOURCE_DIR / "scenario.json").read_text(encoding="utf-8"))
        cls.graph, cls.facts, cls.model = Graph(), Facts(), validate.load_model()

    def test_facts_match_the_answer_key(self):
        docs = self.facts.search("api_calls", {"size": 100, "query": {"match_all": {}}})["hits"]["hits"]
        loaded = sorted(({"id": s["context"]["id"], "actor": s["context"]["actor"]["id"],
                          "target": (s["context"].get("target") or {}).get("id"), "action": s["api_call"]["action"],
                          "outcome": s["api_call"]["outcome"], "error": s["api_call"].get("error"),
                          "at": s["@timestamp"]} for s in (d["_source"] for d in docs)), key=lambda c: c["id"])
        self.assertEqual(loaded, self.c["api_calls"])
        self.assertEqual(len(loaded), 5)

    def graph_counts(self):
        return self.graph.cypher("MATCH (n:Entity) WITH count(n) AS nodes "
                                 "OPTIONAL MATCH (:Entity)-[r]->(:Entity) RETURN nodes, count(r) AS edges")[0]

    def test_reloading_the_calls_does_not_touch_the_graph(self):
        before = self.graph_counts()
        summary = reload_source("cloudtrail_management", self.graph, self.facts)
        self.assertEqual(summary["edges"], 0)
        self.assertEqual(self.graph_counts(), before)
        self.assertEqual(self.facts.call("GET", "api_calls/_count")["count"], 5)

    def found(self, name, start, group):
        pattern = validate.load_pattern(name)
        t = traverse(self.graph, pattern, [start], self.c["at"])
        return sorted(d["context"]["id"] for d in search_facts(self.facts, self.model, pattern, t, at=self.c["at"])[group])

    def test_who_assumed_the_cross_account_role(self):
        self.assertEqual(self.found("T1199", CROSS, "assumed_by"), ["ct-mgmt-0001"])

    def test_key_created_by_the_person(self):
        self.assertEqual(self.found("T1078", PERSON, "identity_api_calls"), ["ct-mgmt-0002", "ct-mgmt-0003"])
        # T1078.004 starts from the key and reaches the same calls through the identity it authenticates.
        self.assertEqual(self.found("T1078.004", "AKIASYNTEXEMPLO00001", "identity_api_calls"),
                         ["ct-mgmt-0002", "ct-mgmt-0003"])

    def test_identity_triage_brings_the_calls(self):
        self.assertEqual(self.found("TRIAGEM-IDENTIDADE", CHECKOUT, "identity_api_calls"),
                         ["ct-mgmt-0001", "ct-mgmt-0004"])

    def test_agent_counts_calls_by_outcome(self):
        r = Toolbox(self.graph, self.facts).run("search_facts_query", {"index": "api_calls", "size": 0, "query": {
            "bool": {"filter": [{"term": {"context.actor.id": CHECKOUT}}]}},
            "aggs": {"outcome": {"terms": {"field": "api_call.outcome"}}}})
        self.assertEqual({b["key"]: b["count"] for b in r["aggregations"]["outcome"]["buckets"]},
                         {"success": 1, "failure": 1})
        self.assertEqual(r["total"], 2)


if __name__ == "__main__":
    unittest.main()
