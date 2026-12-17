"""Configuration of the identity providers, loaded (openspec/changes/identity-provider-config).

Needs the stores with the synthetic data; skipped without them.
"""
import json
import unittest
from pathlib import Path

from context import idp_history
from context.tools import search_facts, traverse
from ontology import validate
from context.stores import Facts, Graph, StoreError

ROOT = Path(__file__).resolve().parent.parent
SOURCE_DIR = ROOT / "data" / "synthetic"


class OnTheData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph, cls.facts = Graph(), Facts()
        try:
            n = cls.facts.call("POST", "config_changes/_count", cls.by_source())["count"]
        except StoreError as error:
            raise unittest.SkipTest(f"stores unavailable: {error}")
        if not n:
            raise unittest.SkipTest("no identity configuration changes; run python3 -m context.load")
        cls.c = json.loads((SOURCE_DIR / "scenario.json").read_text(encoding="utf-8"))["identity_provider"]

    @staticmethod
    def by_source():
        return {"query": {"term": {"context.source": "idp_config"}}}

    def change(self, target, setting, at):
        hits = self.facts.search("config_changes", {"size": 5, "query": {"bool": {"filter": [
            {"term": {"context.target.id": target}}, {"term": {"change.setting": setting}},
            {"term": {"@timestamp": at}}]}}})["hits"]["hits"]
        self.assertEqual(len(hits), 1, (target, setting, at))
        return hits[0]["_source"]

    def test_every_change_loaded_with_a_target(self):
        self.assertEqual(self.facts.call("POST", "config_changes/_count", self.by_source())["count"], self.c["changes"])
        without = self.facts.search("config_changes", {"size": 0, "query": {"bool": {
            "filter": {"term": {"context.source": "idp_config"}},
            "must_not": {"exists": {"field": "context.target.id"}}}}})["hits"]["total"]["value"]
        self.assertEqual(without, 0)
        pending = json.loads((SOURCE_DIR / "pending.json").read_text(encoding="utf-8"))
        self.assertFalse([k for k in pending if k.split(":")[0] in idp_history.DERIVED], pending)

    def test_the_providers(self):
        rows = self.graph.cypher("MATCH (p:Entity:IdentityProvider) RETURN p.id AS id")
        self.assertEqual(sorted(r["id"] for r in rows), self.c["providers"])

    def test_sso_role_reaches_the_person_and_the_provider(self):
        sso = self.c["sso"]
        rows = self.graph.cypher(
            "MATCH (p:Entity)-[:CAN_ASSUME]->(r:Entity {id: $role}), (p)-[:AUTHENTICATED_BY]->(i:Entity) "
            "RETURN p.id AS person, i.id AS provider", role=sso["role"])
        self.assertEqual(rows, [{"person": sso["person"], "provider": sso["provider"]}])

    def test_person_excluded_from_the_mfa_policy(self):
        e = self.c["excluded"]
        rows = self.graph.cypher(
            "MATCH (a:Entity {id: $policy})-[r:APPLIES_TO]->(p:Entity {id: $person}) "
            "RETURN r.effect AS effect, r.since AS since, r.until AS until ORDER BY since", **e)
        self.assertEqual([(r["effect"], r["until"]) for r in rows], [("include", e["at"]), ("exclude", None)])
        self.assertEqual(rows[1]["since"], e["at"])
        doc = self.change(e["policy"], "exclude", e["at"])
        self.assertIn(e["person"].rsplit("/", 1)[-1], doc["change"]["after"])

    def test_unknown_saml_provider_trusted_by_the_account(self):
        u = self.c["unknown_provider"]
        rows = self.graph.cypher(
            "MATCH (s:Entity {id: $account})-[r:TRUSTS]->(p:Entity {id: $id}) "
            "RETURN p.kind AS kind, r.protocol AS protocol, r.since AS since, r.source AS source", **u)
        self.assertEqual(rows, [{"kind": "saml", "protocol": "saml", "since": u["at"], "source": "idp_inventory"}])
        trusted = self.graph.cypher("MATCH (s:Entity {id: $id})-[:TRUSTS]->(p:Entity:IdentityProvider) "
                                    "RETURN p.kind AS kind", id=self.c["entra_trusted_by"])
        self.assertIn("entra_id", [r["kind"] for r in trusted])

    def test_mfa_swapped_password_loosened_and_certificate_added(self):
        swap = self.c["mfa_swap"]
        doc = self.change(swap["target"], "mfa", swap["at"])
        self.assertEqual(doc["context"]["target"]["type"], "HumanIdentity")
        self.assertIn(swap["at"], doc["change"]["after"])
        self.assertNotIn(swap["at"], doc["change"]["before"])
        policy = self.c["password_policy"]
        doc = self.change(policy["target"], "password_policy", policy["at"])
        self.assertEqual((doc["change"]["before"], doc["change"]["after"]), (policy["before"], policy["after"]))
        self.assertEqual(doc["context"]["target"]["type"], "IdentityProvider")
        cert = self.c["certificate"]
        doc = self.change(cert["target"], "federation", cert["at"])
        self.assertIn(cert["added"], doc["change"]["after"])

    def test_root_without_mfa(self):
        rows = self.graph.cypher("MATCH (r:Entity:HumanIdentity {default_account: true}) "
                                 "RETURN r.id AS id, r.mfa AS mfa")
        self.assertEqual([r["id"] for r in rows if not r["mfa"]], [self.c["root_without_mfa"]])

    def triage(self, start):
        pattern = validate.load_pattern("TRIAGEM-IDENTIDADE")
        at = json.loads((SOURCE_DIR / "scenario.json").read_text(encoding="utf-8"))["at"]
        found = traverse(self.graph, pattern, [start], at)
        return found, search_facts(self.facts, validate.load_model(), pattern, found, at=at)

    def test_triage_of_the_excluded_person(self):
        hops, facts = self.triage(self.c["excluded"]["person"])
        names = lambda hop: sorted(r["node"].get("name") for r in hops[hop])
        self.assertEqual(names("identity_provider"), ["Entra ID Exemplo"])
        self.assertEqual(names("provider_trusts"), ["logistica-prod"])
        self.assertEqual(names("provider_federation"), ["AD FS local"])
        self.assertEqual([r["edge"]["effect"] for r in hops["access_policies"]], ["exclude"])
        self.assertEqual([d["change"]["setting"] for d in facts["policy_configuration_changes"]], ["exclude"])
        self.assertEqual([d["change"]["setting"] for d in facts["provider_configuration_changes"]], ["federation"])

    def test_triage_of_the_sso_role(self):
        hops, facts = self.triage(self.c["sso"]["role"])
        self.assertEqual([r["node"]["id"] for r in hops["sso_people"]], [self.c["sso"]["person"]])
        self.assertEqual([r["node"]["id"] for r in hops["sso_people_provider"]], [self.c["sso"]["provider"]])

    def test_triage_of_the_person_with_the_mfa_swapped(self):
        _, facts = self.triage(self.c["mfa_swap"]["target"])
        self.assertIn("mfa", [d["change"]["setting"] for d in facts["identity_configuration_changes"]])
        self.assertIn("password_policy", [d["change"]["setting"] for d in facts["provider_configuration_changes"]])

    def test_rederive_from_the_raw_index_gives_the_same_data(self):
        before = self.facts.call("POST", "config_changes/_count", self.by_source())["count"]
        edges = lambda: self.graph.cypher("MATCH (:Entity)-[r]->(:Entity) WHERE r.source IN $s RETURN count(r) AS n",
                                          s=list(idp_history.DERIVED))[0]["n"]
        count = edges()
        summary = idp_history.rederive(self.graph, self.facts)
        self.assertEqual(summary["sources"]["idp_config"]["documents"], self.c["changes"])
        self.assertEqual(self.facts.call("POST", "config_changes/_count", self.by_source())["count"], before)
        self.assertEqual(edges(), count)


if __name__ == "__main__":
    unittest.main()
