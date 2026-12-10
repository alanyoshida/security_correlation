"""The shared investigation tools (context/toolbox.py): contract, limits and errors."""
import json
import unittest
from pathlib import Path
from unittest import mock

from context import toolbox
from context.stores import Facts, Graph
from context.toolbox import LIMITS, ToolError, Toolbox, check_arguments, fit
from tests.test_portal_graph import SCENARIO, stores_ready

ROOT = Path(__file__).resolve().parent.parent


class Contract(unittest.TestCase):
    def test_four_closed_tools(self):
        self.assertEqual(toolbox.TOOL_NAMES, ["list_patterns", "resolve_observable", "traverse", "search_facts"])
        for t in toolbox.TOOL_SPECS:
            self.assertFalse(t["input_schema"]["additionalProperties"], t["name"])
            self.assertNotIn("proposal", t["input_schema"]["properties"])
            self.assertTrue(t["description"])

    def test_arguments_are_checked(self):
        check_arguments("search_facts", {"pattern": "T1071", "traversal_id": "x"})
        for name, args in (("search_facts", {"pattern": "T1071", "traversal_id": "x", "proposal": "rel-1"}),
                           ("traverse", {"pattern": "T1071"}), ("drop_table", {}), ("list_patterns", [])):
            with self.assertRaises(ToolError):
                check_arguments(name, args)

    def test_fit_cuts_long_lists(self):
        big = {"hops": [{"reached": ["x" * 100] * 5000}]}
        out = fit(big, limit=20_000)
        self.assertLessEqual(len(json.dumps(out).encode()), 20_000)
        self.assertEqual(out["cut_for_size"][0], "hops/0/reached")
        self.assertEqual(fit({"a": [1]}), {"a": [1]})


@unittest.skipUnless(stores_ready(), "stores with the synthetic data are not up")
class OnTheData(unittest.TestCase):
    def setUp(self):
        self.c = json.loads(SCENARIO.read_text(encoding="utf-8"))
        self.e = self.c["expected"]
        self.box = Toolbox(Graph(), Facts())

    def traverse(self):
        return self.box.run("traverse", {"pattern": "T1071", "start": [self.e["address"]], "at": self.c["at"]})

    def test_list_patterns(self):
        patterns = {p["technique"]: p for p in self.box.run("list_patterns", {})["patterns"]}
        self.assertIn("T1071", patterns)
        t1071 = patterns["T1071"]
        self.assertEqual(t1071["start_type"], "NetworkAddress")
        self.assertEqual(t1071["hops"][0]["hop"], "resource")
        self.assertTrue(t1071["hops"][0]["question"])
        self.assertIn("previous_incidents", t1071["fact_groups"])

    def test_facts_over_the_limit_say_total_and_omitted(self):
        t = self.traverse()
        with mock.patch.dict(LIMITS, {"facts_per_group": 2}):
            facts = self.box.run("search_facts", {"pattern": "T1071", "traversal_id": t["traversal_id"]})
        total = len(self.e["facts"]["repository_findings"])
        self.assertEqual(len(facts["repository_findings"]), 2)
        self.assertEqual(facts["truncated"]["repository_findings"], {"total": total, "omitted": total - 2})
        self.assertNotIn("previous_incidents", facts["truncated"])

    def test_nodes_over_the_limit(self):
        with mock.patch.dict(LIMITS, {"nodes_per_hop": 1}):
            hops = {h["hop"]: h for h in self.traverse()["hops"]}
        self.assertEqual(len(hops["reach"]["reached"]), 1)
        self.assertEqual((hops["reach"]["total"], hops["reach"]["omitted"]), (len(self.e["reach"]), len(self.e["reach"]) - 1))

    def test_unknown_traversal_and_pattern(self):
        with self.assertRaisesRegex(ToolError, "call traverse first"):
            self.box.run("search_facts", {"pattern": "T1071", "traversal_id": "tr-nope"})
        with self.assertRaisesRegex(ToolError, "call list_patterns"):
            self.box.run("traverse", {"pattern": "T9999", "start": ["x"], "at": None})

    def test_old_traversals_are_dropped(self):
        with mock.patch.dict(LIMITS, {"traversals": 2}):
            first = self.traverse()["traversal_id"]
            self.traverse(), self.traverse()
        self.assertNotIn(first, self.box.traversals)
        self.assertEqual(len(self.box.traversals), 2)


@unittest.skipUnless(stores_ready(), "stores with the synthetic data are not up")
class AuthorTools(unittest.TestCase):
    """describe_ontology and check_pattern (triage-and-pattern-assistant 2.2 to 2.4)."""

    def setUp(self):
        self.c = json.loads(SCENARIO.read_text(encoding="utf-8"))
        self.e = self.c["expected"]
        sample = {"type": "NetworkAddress", "value": self.c["ip"], "at": self.c["at"], "network": self.e["network"],
                  "scope": None}
        self.box = Toolbox(Graph(), Facts(), sample=sample)
        self.triage = (ROOT / "ontology" / "patterns" / "TRIAGEM-IP.yaml").read_text(encoding="utf-8")
        self.copy = self.triage.replace("technique: TRIAGEM-IP", "technique: TRIAGEM-COPIA")

    def check(self, text):
        return self.box.run("check_pattern", {"yaml": text})

    # mcp-triage-and-paths 3.1: the four of the investigation and the two of the attack paths.
    def test_mcp_tools(self):
        self.assertEqual(toolbox.MCP_TOOLS, ("list_patterns", "resolve_observable", "traverse", "search_facts",
                                             "attack_paths", "crown_jewel_suggestions"))
        for name in ("attack_paths", "crown_jewel_suggestions"):
            with self.assertRaises(ToolError):
                check_arguments(name, {})  # not in the default list (the four)
            check_arguments(name, {**{k: None for k in toolbox.spec(name)["input_schema"]["required"]}},
                            toolbox.MCP_TOOLS)
        with self.assertRaisesRegex(ToolError, "unknown argument"):
            check_arguments("crown_jewel_suggestions", {"at": None, "limit": None, "proposal": "x"}, toolbox.MCP_TOOLS)
        for name in ("describe_ontology", "check_pattern", "attack_paths", "crown_jewel_suggestions"):
            with self.assertRaises(ToolError):
                check_arguments(name, {})
            self.assertFalse(toolbox.spec(name)["input_schema"]["additionalProperties"])

    def test_attack_paths_tool(self):
        r = self.box.run("attack_paths", {"entity_ids": [self.e["identity"]], "at": self.c["at"]})
        self.assertEqual([p["priority"] for p in r["paths"]], [80, 60])
        self.assertEqual(r["paths"][0]["crown_jewel"], "Dados de cartão")
        self.assertEqual(r["paths"][0]["exploitable_by"][0]["id"], "ACH-SYNT-00001")
        with self.assertRaises(ToolError):
            self.box.run("attack_paths", {"entity_ids": [], "at": None})

    def test_top_attack_paths_and_crown_jewel_filter(self):
        r = self.box.run("attack_paths", {"entity_ids": None, "at": self.c["at"]})
        self.assertEqual([p["priority"] for p in r["paths"]], sorted((p["score"] for p in self.c["attack_paths"]),
                                                                     reverse=True))
        self.assertEqual((r["total"], r["omitted"]), (6, 0))
        r = self.box.run("attack_paths", {"entity_ids": None, "at": self.c["at"], "crown_jewel": "dados-de-cartao"})
        self.assertEqual(r["total"], 6)
        with self.assertRaisesRegex(ToolError, "no crown jewel nada; declared: dados-de-cartao"):
            self.box.run("attack_paths", {"entity_ids": None, "at": self.c["at"], "crown_jewel": "nada"})

    def test_crown_jewel_suggestions_tool(self):
        r = self.box.run("crown_jewel_suggestions", {"at": self.c["at"], "limit": 2})
        self.assertEqual((r["total"], r["shown"]), (5, 2))
        self.assertEqual([c["name"] for c in r["candidates"]], ["db-pagamentos-dev", "db-rotas"])
        self.assertNotIn("draft", r["candidates"][0])
        self.assertEqual(self.box.run("crown_jewel_suggestions", {"at": self.c["at"], "limit": None})["shown"], 5)
        for limit in (0, 21, "3", True):
            with self.assertRaisesRegex(ToolError, "limit must be"):
                self.box.run("crown_jewel_suggestions", {"at": self.c["at"], "limit": limit})

    def test_describe_ontology(self):
        d = self.box.run("describe_ontology", {})
        relationships = {r["name"]: r for r in d["relationships"]}
        self.assertEqual((relationships["HAS_ADDRESS"]["from"], relationships["AUTHENTICATES_AS"]["to"]),
                         (["Resource"], ["Identity"]))
        self.assertIn("Resource", {t["name"] for t in d["types"]})
        self.assertIn("regex", d["pattern_id"])

    def test_copy_of_the_triage_pattern_passes_and_reaches_the_same(self):
        r = self.check(self.copy)
        self.assertEqual((r["technique"], r["status"], r["errors"]), ("TRIAGEM-COPIA", "new", []))
        original = self.box.run("traverse", {"pattern": "TRIAGEM-IP", "start": [self.e["address"]],
                                             "at": self.c["at"]})
        reached = {h["hop"]: len(h["reached"]) for h in original["hops"]}
        self.assertEqual({h["hop"]: h["reached"] for h in r["trial"]["hops"]}, reached)
        facts = {f["group"]: f for f in r["trial"]["facts"]}
        self.assertEqual(facts["reach_incidents"]["sample_ids"], ["INC-SYNT-0001"])
        self.assertEqual(self.check(self.triage)["status"], "changes_existing")

    def test_unknown_relationship_is_an_error_without_trial(self):
        r = self.check(self.copy.replace("relationship: PART_OF", "relationship: TALKS_TO"))
        self.assertTrue(any("TALKS_TO" in e for e in r["errors"]))
        self.assertIsNone(r["trial"])

    def test_bad_id_and_bad_yaml(self):
        r = self.check(self.copy.replace("TRIAGEM-COPIA", "../ontology"))
        self.assertIn("not a valid pattern id", r["errors"][0])
        self.assertIsNone(r["status"])
        self.assertTrue(self.check("a: [b")["errors"])
        with self.assertRaises(ToolError):
            self.check("x" * (toolbox.MAX_DRAFT_CHARS + 1))

    def test_deep_draft_is_not_dry_run(self):
        r = self.check(self.copy.replace("max_depth: 5", "max_depth: 9"))
        self.assertEqual(r["errors"], [])
        self.assertIn("max_depth above 6", r["trial"]["skipped"])

    def test_nothing_is_written(self):
        from tests.test_incident_mcp import tree
        graph, facts = Graph(), Facts()
        count = lambda: graph.cypher("MATCH (n) WITH count(n) AS n MATCH ()-[r]->() RETURN n, count(r) AS r")[0]
        docs = lambda: {i: facts.call("GET", f"{i}/_count")["count"] for i in ("findings", "incidents", "risks")}
        state = lambda: (count(), docs(), tree(ROOT / "ontology"), tree(ROOT / "proposals"))
        before = state()
        self.check(self.copy)
        self.check(self.triage)
        self.box.run("describe_ontology", {})
        self.assertEqual(state(), before)


if __name__ == "__main__":
    unittest.main()
