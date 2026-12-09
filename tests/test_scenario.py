"""Integration tests of the IP scenario.

They need the local Neo4j and Elasticsearch up and with the data loaded:
  docker compose up -d && python3 -m synthetic.generate && python3 -m context.load
They are skipped if the stores do not respond.
"""
import json
import unittest
from pathlib import Path

from context.stores import StoreError, Facts, Graph
from context.tools import SEVERITY_ORDER, search_facts, search_facts_with_totals, traverse, resolve_observable
from context.investigate import investigate, report
from ontology import validate

SOURCE_DIR = Path(__file__).resolve().parent.parent / "data" / "synthetic"


def ids(rows):
    return sorted(l["node"]["id"] for l in rows)


class Scenario(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (SOURCE_DIR / "scenario.json").exists():
            raise unittest.SkipTest("synthetic data not generated")
        cls.c = json.loads((SOURCE_DIR / "scenario.json").read_text(encoding="utf-8"))
        cls.e = cls.c["expected"]
        cls.graph, cls.facts = Graph(), Facts()
        try:
            loaded = cls.graph.cypher("MATCH (n:Entity) RETURN count(n) AS n")[0]["n"]
            cls.facts.call("GET", "findings/_count")
        except StoreError as error:
            raise unittest.SkipTest(f"stores unavailable: {error}")
        if not loaded:
            raise unittest.SkipTest("empty graph; run python3 -m context.load")
        cls.model = validate.load_model()
        cls.pattern = validate.load_pattern("T1071")
        cls.traversal = traverse(cls.graph, cls.pattern, [cls.e["address"]], cls.c["at"])

    def resolve_ip(self, at, scope="pagamentos-prod", ip=None, network=None):
        return resolve_observable(self.graph, "NetworkAddress", ip or self.c["ip"], at, scope, network)

    # --- resolve_observable -------------------------------------------
    def test_ip_at_the_alert_time(self):
        found = self.resolve_ip(self.c["at"])
        self.assertEqual([r["id"] for r in found], [self.e["resource"]])
        self.assertEqual(found[0]["link"]["pod"], self.e["pod"])
        self.assertEqual((found[0]["network"], found[0]["address"]), (self.e["network"], self.e["address"]))

    def test_network_is_enough_to_disambiguate(self):
        found = self.resolve_ip(self.c["at"], scope=None, network=self.e["network"])
        self.assertEqual([r["id"] for r in found], [self.e["resource"]])

    def test_ip_reassigned_before_and_after(self):
        for moment in ("before", "after"):
            trap = self.c["traps"][moment]
            found = self.resolve_ip(trap["at"])
            self.assertEqual([r["id"] for r in found], [trap["resource"]], moment)

    def test_interval_when_nobody_had_the_ip(self):
        self.assertEqual(self.resolve_ip(self.c["traps"]["interval_without_owner"]), [])

    def test_unknown_ip(self):
        self.assertEqual(self.resolve_ip(self.c["at"], ip=self.c["traps"]["unknown_ip"]), [])

    def test_without_scope_the_ip_is_ambiguous(self):
        found = self.resolve_ip(self.c["at"], scope=None)
        self.assertEqual(sorted(r["id"] for r in found), self.c["traps"]["without_scope_hint"])

    def test_address_requires_a_time(self):
        with self.assertRaises(ValueError):
            resolve_observable(self.graph, "NetworkAddress", self.c["ip"])

    # --- traverse ------------------------------------------------------
    def test_traversal_returns_the_answer_key(self):
        t, e = self.traversal, self.e
        self.assertEqual(ids(t["resource"]), [e["resource"]])
        self.assertEqual(ids(t["scope"]), [e["scope"]])
        self.assertEqual(ids(t["hierarchy"]), e["hierarchy"])
        self.assertEqual(ids(t["cluster"]), [e["cluster"]])
        self.assertEqual(ids(t["image"]), [e["image"]])
        self.assertEqual(ids(t["repository"]), [e["repository"]])
        self.assertEqual(ids(t["identity"]), [e["identity"]])
        self.assertEqual(ids(t["assumable_identities"]), e["assumable_identities"])
        self.assertEqual(ids(t["reach"]), e["reach"])

    def test_environment_and_cloud(self):
        scope = self.traversal["scope"][0]["node"]
        self.assertEqual((scope["cloud_provider"], scope["environment"]), (self.e["cloud"], self.e["environment"]))

    def test_owner_and_bu_with_origin_level(self):
        for hop in ("business_unit", "owner"):
            row = self.traversal[hop][0]
            self.assertEqual(row["node"]["id"], self.e[hop]["id"])
            self.assertEqual(row["edge"]["origin_level"], self.e[hop]["origin_level"])
            self.assertEqual(row["edge"]["source"], "spreadsheet")

    def test_same_ip_in_two_networks_is_two_addresses(self):
        addresses = sorted({r["address"] for r in self.resolve_ip(self.c["at"], scope=None)})
        self.assertEqual(len(addresses), 2)
        self.assertIn(self.e["address"], addresses)
        # Starting from the address in the right network, the time filter already picks a single resource.
        self.assertEqual(ids(self.traversal["resource"]), [self.e["resource"]])
        # Starting from both, the traversal follows both candidates.
        free = traverse(self.graph, self.pattern, addresses, self.c["at"])
        self.assertEqual(ids(free["resource"]), self.c["traps"]["without_scope_hint"])

    def test_pattern_of_another_scenario_runs_without_new_code(self):
        pattern = validate.load_pattern("T1078.004")
        t = traverse(self.graph, pattern, ["AKIASYNTEXEMPLO00001"], self.c["at"])
        self.assertEqual([l["node"]["name"] for l in t["identity"]], ["ana.exemplo"])
        self.assertEqual([l["node"]["name"] for l in t["reach"]], ["comprovantes-pagamentos"])
        self.assertEqual([l["node"]["name"] for l in t["business_unit"]], ["Pagamentos"])

    def test_triage_pattern_covers_the_technique_and_goes_wider(self):
        # TRIAGEM-IP is not an ATT&CK technique: it is the first look when the attack type is unknown.
        # It must reach everything T1071 reaches, plus what is around: other addresses, the accounts reached.
        triage = validate.load_pattern("TRIAGEM-IP")
        t = traverse(self.graph, triage, [self.e["address"]], self.c["at"])
        for hop, rows in self.traversal.items():
            self.assertEqual(ids(t[hop]), ids(rows), hop)
        self.assertIn(self.e["address"], ids(t["addresses"]))
        self.assertIn(self.e["scope"], ids(t["reach_scope"]))
        found = search_facts(self.facts, self.model, triage, t)
        for group, expected in self.e["facts"].items():
            self.assertEqual(sorted(d["context"]["id"] for d in found[group]), expected, group)

    def test_resource_by_name_and_resource_triage(self):
        # Any resource can start an investigation: by ID or, when no ID matches, by its exact name.
        by_name = resolve_observable(self.graph, "Resource", "api-checkout", self.c["at"])
        self.assertEqual(sorted(r["scope"] for r in by_name), ["pagamentos-dev", "pagamentos-prod"])
        self.assertEqual({r["method"] for r in by_name}, {"exact_name"})
        picked = resolve_observable(self.graph, "Resource", "api-checkout", self.c["at"], scope="pagamentos-prod")
        self.assertEqual([r["id"] for r in picked], [self.e["resource"]])
        by_id = resolve_observable(self.graph, "Resource", self.e["resource"], self.c["at"])
        self.assertEqual([r["method"] for r in by_id], ["exact_id"])
        # TRIAGEM-RECURSO from the resource reaches what TRIAGEM-IP reaches after its first hop,
        # and the facts about the resource itself come through target: start.
        pattern = validate.load_pattern("TRIAGEM-RECURSO")
        t = traverse(self.graph, pattern, [self.e["resource"]], self.c["at"])
        for hop in ("scope", "cluster", "image", "repository", "identity"):
            self.assertEqual(ids(t[hop]), [self.e[hop]], hop)
        self.assertEqual(ids(t["reach"]), self.e["reach"])
        self.assertIn(self.e["address"], ids(t["addresses"]))
        found = search_facts(self.facts, self.model, pattern, t)
        for group in ("resource_findings", "previous_incidents", "repository_findings"):
            self.assertEqual(sorted(d["context"]["id"] for d in found[group]), self.e["facts"][group], group)
        self.assertNotIn("start", traverse(self.graph, self.pattern, [self.e["address"]], self.c["at"]))

    # --- more-triage-patterns: an identity, a credential and an image ----
    def triage(self, technique, key):
        expected = self.c["triages"][key]
        pattern = validate.load_pattern(technique)
        t = traverse(self.graph, pattern, [expected["start"]], self.c["at"])
        for hop, wanted in expected["hops"].items():
            self.assertEqual(ids(t[hop]), wanted, f"{technique} {hop}")
        found = search_facts(self.facts, self.model, pattern, t)
        for group, wanted in expected["facts"].items():
            self.assertEqual(sorted(d["context"]["id"] for d in found[group]), wanted, f"{technique} {group}")
        return t, found

    def test_identity_triage(self):
        t, _ = self.triage("TRIAGEM-IDENTIDADE", "identity")
        name = lambda hop: sorted(r["node"].get("name") for r in t[hop])
        self.assertEqual(name("resource"), ["api-checkout"])
        self.assertEqual(name("assumable_identities"), ["conciliacao-cross-role"])
        self.assertEqual(name("reach"), ["comprovantes-pagamentos", "db-pagamentos", "logs-centralizados"])
        # The role exists in two accounts with the same name: by name, both; with the scope, one.
        role = resolve_observable(self.graph, "WorkloadIdentity", "api-checkout-role", self.c["at"])
        self.assertEqual(sorted(r["scope"] for r in role), ["pagamentos-dev", "pagamentos-prod"])
        picked = resolve_observable(self.graph, "WorkloadIdentity", "api-checkout-role", self.c["at"],
                                    scope="pagamentos-prod")
        self.assertEqual([r["id"] for r in picked], [self.c["triages"]["identity"]["start"]])

    def test_credential_triage(self):
        t, _ = self.triage("TRIAGEM-CREDENCIAL", "credential")
        self.assertEqual([r["node"]["name"] for r in t["identity"]], ["ana.exemplo"])
        self.assertEqual([r["node"]["name"] for r in t["reach"]], ["comprovantes-pagamentos"])
        self.assertEqual(t["resource"], [])  # no resource uses a person's identity

    def test_image_triage_and_the_other_tag(self):
        t, found = self.triage("TRIAGEM-IMAGEM", "image")
        self.assertIn("ACH-SYNT-00001", [d["context"]["id"] for d in found["repository_findings"]])
        other, _ = self.triage("TRIAGEM-IMAGEM", "other_tag")
        scope = lambda tr: sorted(r["node"]["name"] for r in tr["scope"])
        self.assertEqual((scope(t), scope(other)), (["pagamentos-prod"], ["pagamentos-dev"]))

    # --- attack-covered-patterns: technique patterns of the coverage map --------------------
    def technique(self, key):
        expected = self.c["techniques"][key]
        name = key.split("_")[0]
        pattern = validate.load_pattern(name)
        t = traverse(self.graph, pattern, [expected["start"]], self.c["at"])
        for hop, wanted in expected["hops"].items():
            # A node reached from two origins comes once per origin; the answer key lists it once.
            self.assertEqual(sorted(set(ids(t[hop]))), wanted, f"{key} {hop}")
        found = search_facts(self.facts, self.model, pattern, t, at=self.c["at"])
        for group, wanted in expected["facts"].items():
            self.assertEqual(sorted(d["context"]["id"] for d in found[group]), wanted, f"{key} {group}")
        names = lambda hop: sorted({r["node"].get("name") for r in t[hop]})
        return t, found, names

    def test_exploit_of_a_public_facing_application(self):
        t, found, names = self.technique("T1190")
        self.assertEqual((names("entry_point"), names("direct_exposure")), (["lb-api-checkout"], []))
        self.assertIn("ACH-SYNT-00001", [d["context"]["id"] for d in found["repository_findings"]])
        self.assertEqual(names("crown_jewels"), ["Dados de cartão"])
        # The dev load balancer was closed before the alert: no way in at that time.
        closed, _, names = self.technique("T1190_closed_entry")
        self.assertEqual([closed[h] for h in ("entry_point", "entry_exposure", "direct_exposure")], [[], [], []])
        # The bastion has a public IP: the internet reaches it without an entry point.
        _, _, names = self.technique("T1190_direct")
        self.assertEqual((names("entry_point"), names("direct_exposure")), ([], ["internet"]))

    def test_exfiltration_over_an_alternative_protocol(self):
        t, found, names = self.technique("T1048")
        self.assertEqual(names("resource"), ["api-checkout"])
        self.assertEqual(ids(t["destinations"]), ["external:203.0.113.50"])
        self.assertEqual(sorted(d["context"]["id"] for d in found["flows"]),
                         ["flow-0001", "flow-0002", "flow-0003", "flow-0004"])

    def test_credentials_in_files(self):
        t, found, names = self.technique("T1552.001")
        self.assertEqual(names("scope"), ["pagamentos-dev", "pagamentos-prod"])
        secret = [d["context"]["id"] for d in found["repository_findings"] if d["title"] == "Segredo fixo no código"]
        self.assertEqual(sorted(secret), ["ACH-SYNT-00092", "ACH-SYNT-00097"])
        self.assertEqual([d["context"]["id"] for d in found["resource_incidents"]], ["INC-SYNT-0001"])

    def test_data_from_cloud_storage(self):
        t, found, names = self.technique("T1530")
        self.assertEqual((names("direct_exposure"), names("crown_jewels")), (["internet"], ["Dados de cartão"]))
        self.assertEqual(names("credentials"), ["AKIASYNTEXEMPLO00001"])
        self.assertEqual([d["context"]["id"] for d in found["target_findings"]], ["ACH-SYNT-00006"])
        # The accesses of the night of the alert, with who acted; not the routine reads of days before.
        by = self.access_summary(found["data_access"])
        self.assertEqual(by[("api-checkout-role", "read")], 40)
        self.assertEqual(by[("worker-conciliacao-role", "delete")], 60)
        self.assertEqual(by[(None, "read")], 1)  # the role the graph does not know
        self.assertNotIn(("notifica-pagamento-role", "read"), by)
        self.assertTrue(all("2026-11-19T03:12:00Z" <= d["@timestamp"] <= self.c["at"] for d in found["data_access"]))
        past, found, _ = self.technique("T1530_past_incident")
        self.assertEqual(past["direct_exposure"], [])
        self.assertEqual([d["context"]["id"] for d in found["target_incidents"]], ["INC-SYNT-0004"])

    def test_remote_services(self):
        t, _, names = self.technique("T1021")
        self.assertEqual((names("peers"), names("peer_identity"), names("peer_reach")),
                         (["api-antifraude"], ["api-antifraude-role"], ["db-pagamentos"]))

    # Second batch (openspec/changes/archive/2026-12-02-more-technique-patterns).
    def test_valid_accounts(self):
        t, found, names = self.technique("T1078")
        self.assertEqual((names("credentials"), names("reach"), names("crown_jewels")),
                         (["AKIASYNTEXEMPLO00001"], ["comprovantes-pagamentos"], ["Dados de cartão"]))
        t, _, names = self.technique("T1078_workload")
        self.assertEqual((names("users"), names("user_entry_point"), names("assumable_identities")),
                         (["api-checkout"], ["lb-api-checkout"], ["conciliacao-cross-role"]))
        self.assertIn("logs-centralizados", names("reach"))

    def test_trusted_relationship(self):
        t, found, names = self.technique("T1199")
        self.assertEqual((names("assumers"), names("assumer_users"), names("assumer_entry_point")),
                         (["api-checkout-role"], ["api-checkout"], ["lb-api-checkout"]))
        self.assertEqual((names("reach"), names("reach_scope"), names("scope")),
                         (["logs-centralizados"], ["plataforma-shared"], ["pagamentos-prod"]))

    def test_cloud_instance_metadata_api(self):
        t, found, names = self.technique("T1552.005")
        self.assertEqual((names("entry_point"), names("identity"), names("assumable_identities")),
                         (["lb-api-checkout"], ["api-checkout-role"], ["conciliacao-cross-role"]))
        self.assertEqual((names("reach_scope"), names("crown_jewels")),
                         (["pagamentos-prod", "plataforma-shared"], ["Dados de cartão"]))

    def test_data_destruction(self):
        t, found, names = self.technique("T1485")
        self.assertEqual((names("data_reach"), names("crown_jewels"), names("users")),
                         (["comprovantes-pagamentos", "db-pagamentos"], ["Dados de cartão"], ["worker-conciliacao"]))
        # What the worker did: the deletions in the bucket and in the database, and nobody else's accesses.
        did = {(d["context"]["target"]["name"] or d["context"]["target"]["id"], d["data_access"]["operation"])
               for d in found["identity_activity"]}
        self.assertEqual(did, {("comprovantes-pagamentos", "delete"), ("db-pagamentos", "delete")})
        self.assertEqual(len(found["identity_activity"]), 63)
        # Every access to the data it reaches includes the reads of the exposed api-checkout.
        self.assertEqual(self.access_summary(found["data_activity"])[("api-checkout-role", "read")], 40)

    @staticmethod
    def access_summary(docs):
        """{(actor name, operation): number of accesses}."""
        out = {}
        for d in docs:
            key = ((d["context"].get("actor") or {}).get("name"), d["data_access"]["operation"])
            out[key] = out.get(key, 0) + 1
        return out

    # --- data access logs (openspec/changes/data-access-logs) ---------------------------------------------
    def test_data_access_facts_match_the_answer_key(self):
        wanted = self.c["data_access"]["accesses"]
        docs = self.facts.search("data_access", {"size": 1000, "query": {"match_all": {}}})["hits"]["hits"]
        loaded = sorted(({"id": d["_source"]["context"]["id"], "target": d["_source"]["context"]["target"]["id"],
                          "actor": (d["_source"]["context"].get("actor") or {}).get("id"),
                          "operation": d["_source"]["data_access"]["operation"],
                          "outcome": d["_source"]["data_access"].get("outcome"), "at": d["_source"]["@timestamp"]}
                         for d in docs), key=lambda a: a["id"])
        self.assertEqual(loaded, wanted)

    def test_unknown_role_is_pending(self):
        pending = json.loads((SOURCE_DIR / "pending.json").read_text(encoding="utf-8"))
        unmatched = pending.get("cloudtrail_data:aws.cloudtrail.user_identity.arn:unmatched", [])
        self.assertEqual(len(unmatched), 1)
        self.assertIn(f"assumed-role/{self.c['data_access']['unknown_role']}/", unmatched[0])

    def test_pattern_ids_never_leave_the_patterns_folder(self):
        from cogl import checks
        for good in ("T1071", "T1078.004", "TRIAGEM-IP"):
            self.assertTrue(checks.valid_pattern_id(good), good)
        for bad in ("../ontology", "A/B", "X..Y", "t1071", "", "-X", None):
            self.assertFalse(checks.valid_pattern_id(bad), bad)
            with self.assertRaises(FileNotFoundError):
                validate.load_pattern(bad)

    # --- search_facts ---------------------------------------------------
    def test_facts_return_the_answer_key(self):
        found = search_facts(self.facts, self.model, self.pattern, self.traversal)
        obtained = {k: sorted(d["context"]["id"] for d in docs) for k, docs in found.items()}
        self.assertEqual(obtained, self.e["facts"])

    def test_findings_come_sorted_by_severity(self):
        found = search_facts(self.facts, self.model, self.pattern, self.traversal)
        self.assertEqual(found["repository_findings"][0]["vulnerability"]["severity"], "critical")

    def test_limit_keeps_the_most_severe_and_counts_all(self):
        # The severity order is applied by Elasticsearch, before the limit: with a limit of 1,
        # the one kept is the most severe, and the total still counts every match.
        found, totals = search_facts_with_totals(self.facts, self.model, self.pattern, self.traversal, limit=1)
        everything = search_facts(self.facts, self.model, self.pattern, self.traversal)
        for group, docs in everything.items():
            self.assertEqual(totals[group], len(docs), group)
            self.assertEqual(found[group][:1], docs[:1], group)
        severities = [d["vulnerability"]["severity"] for d in everything["repository_findings"]]
        self.assertEqual(severities, sorted(severities, key=lambda s: SEVERITY_ORDER.get(s, 9)))

    def test_findings_carry_bu_and_level(self):
        found = search_facts(self.facts, self.model, self.pattern, self.traversal)
        ctx = found["resource_findings"][0]["context"]
        self.assertEqual((ctx["business_unit"], ctx["business_unit_origin_level"]), ("Pagamentos", "scope"))

    def test_code_inherits_bu_from_whoever_runs_it(self):
        found = search_facts(self.facts, self.model, self.pattern, self.traversal)
        for fact in ("repository_findings", "image_findings"):
            ctx = found[fact][0]["context"]
            self.assertEqual((ctx["business_unit"], ctx["business_unit_origin_level"]), ("Pagamentos", "execution"), fact)
        without_bu = self.facts.search("findings", {"size": 0, "query": {"bool": {
            "filter": [{"term": {"context.state": "open"}},
                       {"terms": {"context.target.type": ["Repository", "Image"]}}],
            "must_not": [{"exists": {"field": "context.business_unit"}}]}}})
        self.assertEqual(without_bu["hits"]["total"]["value"], 0)

    def test_code_has_bu_in_the_graph(self):
        rows = self.graph.cypher(
            "MATCH (:Entity:Repository {id: $repo})-[r:BELONGS_TO]->(b:BusinessUnit) RETURN b.name AS business_unit, r.source AS source",
            repo=self.e["repository"])
        self.assertEqual(rows, [{"business_unit": "Pagamentos", "source": "derived_from_execution"}])

    def test_aggregation_by_bu(self):
        response = self.facts.search("findings", {
            "size": 0, "query": {"term": {"context.state": "open"}},
            "aggs": {"by_business_unit": {"terms": {"field": "context.business_unit", "missing": "(no business unit)"}}}})
        buckets = {b["key"]: b["doc_count"] for b in response["aggregations"]["by_business_unit"]["buckets"]}
        self.assertIn("Pagamentos", buckets)
        self.assertEqual(sum(buckets.values()), response["hits"]["total"]["value"])

    # --- end-to-end investigation ---------------------------------------
    def test_scenario_report(self):
        r = investigate(self.c["ip"], self.c["at"], self.c["scope_hint"])
        text = report(r)
        for expected in ("api-checkout", "pagamentos-prod", "vpc-pagamentos-prod", "aws", "production", "eks-pagamentos",
                         "tag: 1.8.2", "org-sintetica/api-checkout", "api-checkout-role",
                         "db-pagamentos", "logs-centralizados", "Pagamentos", "origin level: scope",
                         "source: spreadsheet", "CVE-0000-10001", "public exploit", "RSK-SYNT-0001",
                         "INC-SYNT-0001"):
            self.assertIn(expected, text)

    def test_ambiguous_and_empty_report(self):
        ambiguous = report(investigate(self.c["ip"], self.c["at"]))
        self.assertIn("Ambiguous observable", ambiguous)
        self.assertIn("etl-vendas", ambiguous)
        empty = report(investigate(self.c["traps"]["unknown_ip"], self.c["at"]))
        self.assertIn("No entity found", empty)


if __name__ == "__main__":
    unittest.main()
