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
