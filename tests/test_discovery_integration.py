"""Discovery, isolated trial and approval against the local stores.

Needs Neo4j and Elasticsearch loaded (python3 -m context.load); skipped without them.
The CycleOnCopy class reloads the databases with a copy of the ontology and restores the
normal state at the end.
"""
import filecmp
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from context.adapt import EntityIndex
from context.stores import StoreError, Facts, Graph
from context.load import load
from context.tools import search_facts, traverse
from context.investigate import investigate
from discovery import __main__ as cli
from discovery import decision, mappings, profile, trial
from discovery.evaluate import prepare_copy
from discovery.discover import discover
from discovery.workspace import Workspace, thresholds
from ontology import validate

ROOT = Path(__file__).resolve().parent.parent
SOURCE_DIR = ROOT / "data" / "synthetic"
REVIEWER = "Ana Revisora <ana@exemplo.test>"


def connect_stores():
    graph, facts = Graph(), Facts()
    try:
        graph.cypher("RETURN 1")
        facts.call("GET", "raw-source_x/_count")
    except StoreError as error:
        raise unittest.SkipTest(f"stores unavailable or without raw sources: {error}")
    if not (SOURCE_DIR / "discovery_answer_key.json").exists():
        raise unittest.SkipTest("synthetic data not generated")
    return graph, facts


def count(graph, facts):
    g = graph.cypher("MATCH (n:Entity) WITH count(n) AS n OPTIONAL MATCH (:Entity)-[r]->(:Entity) "
                     "RETURN n, count(r) AS r")[0]
    return g, {i: facts.call("GET", f"{i}/_count")["count"] for i in ("findings", "incidents", "risks")}


def ids(rows):
    return sorted(l["node"]["id"] for l in rows)


class Discovery(unittest.TestCase):
    """On the normal state of the databases, without changing it."""

    @classmethod
    def setUpClass(cls):
        cls.graph, cls.facts = connect_stores()
        cls.model = validate.load_model()
        cls.thresholds = thresholds()
        cls.index = EntityIndex.from_graph(cls.graph, cls.model)
        cls.profiles = {f: profile.profile_index(cls.facts, f"raw-{f}", cls.thresholds)[0]
                        for f in ("tenable_vm", "source_x")}

    def classify_field(self, source, field, already=()):
        return mappings.classify(self.profiles[source][field], self.index, self.model, self.thresholds, already)

    def test_profile(self):
        self.assertEqual(self.profiles["tenable_vm"]["asset.cloud.instance_id"]["shape"], "aws_instance_id")
        self.assertEqual(self.profiles["source_x"]["tier"]["distinct"], 2)
        self.assertEqual(profile.profile_index(self.facts, "raw-source_x", self.thresholds)[0], self.profiles["source_x"])

    def test_low_cardinality_is_discarded(self):
        r = self.classify_field("source_x", "tier")
        self.assertEqual(r["class"], mappings.LOW_CARDINALITY)
        self.assertIn("2 distinct values", r["reason"])

    def test_match_through_normalization(self):
        r = self.classify_field("tenable_vm", "asset.cloud.instance_id")
        self.assertEqual((r["class"], r["measure"]["type"], r["measure"]["key"]),
                         (mappings.PROPOSAL, "VirtualMachine", "last_segment"))
        sample = self.profiles["tenable_vm"]["asset.cloud.instance_id"]["values"][0]
        self.assertEqual(self.index.candidates(sample, "identity", "id", "VirtualMachine"), [])
        self.assertEqual(self.classify_field("tenable_vm", "asset.ipv4")["class"], mappings.AMBIGUOUS_VALUES)

    def test_mapping_decision(self):
        r = self.classify_field("source_x", "hx_ref")
        self.assertEqual((r["class"], r["measure"]["type"], r["measure"]["value"]),
                         (mappings.PROPOSAL, "Compute", "lowercase"))
        r = self.classify_field("source_x", "nm")
        self.assertEqual(r["class"], mappings.AMBIGUOUS)
        self.assertTrue({"Repository", "Workload"} <= set(r["types"]))
        self.assertEqual(self.classify_field("tenable_vm", "asset.uuid")["class"], mappings.NO_MATCH)
        self.assertEqual(self.classify_field("tenable_vm", "asset.cloud.instance_id", {"asset.cloud.instance_id"})["class"],
                         mappings.ALREADY_MAPPED)

    def test_new_relationship_from_the_new_source_writes_nothing(self):
        before = count(self.graph, self.facts)
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copytree(ROOT / "ontology", Path(tmp) / "ontology")
            report, generated = discover(Workspace(tmp), self.graph, self.facts, write=False)
        self.assertEqual(count(self.graph, self.facts), before)
        rel = next(p for p in generated if p["source"] == "source_x" and p["kind"] == "new_relationship")
        self.assertEqual((rel["from"]["type"], rel["to"]["type"]), ("Compute", "Database"))
        self.assertEqual(rel["evidence"]["observed_types"]["from"], ["Function", "Workload"])
        self.assertEqual(rel["evidence"]["support"], 36)
        self.assertEqual(rel["evidence"]["cardinality"]["label"], "many_to_one")
        self.assertEqual(len(rel["depends_on"]), 2)
        self.assertTrue(rel["provisional_name"])

    def test_event_logs_propose_no_relationship(self):
        """A log source (fact with an actor) keeps its pairs in Elasticsearch: discovery proposes no graph edge
        from it (openspec/changes/data-access-logs)."""
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copytree(ROOT / "ontology", Path(tmp) / "ontology")
            report, generated = discover(Workspace(tmp), self.graph, self.facts, write=False)
        for source in ("cloudtrail_data", "db_audit"):
            self.assertIn(source, report["sources"])
            self.assertEqual(report["sources"][source]["pairs"], [])
            self.assertEqual([d["reason"] for d in report["sources"][source]["discarded_pairs"]], ["event_log"])
            self.assertFalse([p for p in generated if p["source"] == source and p["kind"] == "new_relationship"])

    def test_two_discoveries_write_identical_files(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            for d in (a, b):
                shutil.copytree(ROOT / "ontology", Path(d) / "ontology")
                discover(Workspace(d), self.graph, self.facts)
            names = sorted(str(p.relative_to(Path(a) / "proposals")) for p in (Path(a) / "proposals").rglob("*.yaml"))
            self.assertTrue(names)
            _, diff, error = filecmp.cmpfiles(Path(a) / "proposals", Path(b) / "proposals", names, shallow=False)
            self.assertEqual((diff, error), ([], []))


class CycleOnCopy(unittest.TestCase):
    """On the evaluation copy: USES_IDENTITY and the Snyk mapping removed."""

    @classmethod
    def setUpClass(cls):
        cls.graph, cls.facts = connect_stores()
        cls.answer_key = json.loads((SOURCE_DIR / "discovery_answer_key.json").read_text(encoding="utf-8"))
        cls.scenario = json.loads((SOURCE_DIR / "scenario.json").read_text(encoding="utf-8"))

    @classmethod
    def tearDownClass(cls):
        assert load(SOURCE_DIR, cls.graph, cls.facts)["consistent"]

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.workspace = prepare_copy(Path(self.tmp.name) / "workspace", self.answer_key)
        self.assertTrue(load(SOURCE_DIR, self.graph, self.facts, self.workspace.ontology)["consistent"])
        _, self.generated = discover(self.workspace, self.graph, self.facts)

    def tearDown(self):
        self.tmp.cleanup()

    def find_proposal(self, source, kind, field=None):
        return next(p for p in self.generated if p["source"] == source and p["kind"] == kind
                    and (field is None or p.get("field") == field))

    def investigate(self, proposal=None):
        return investigate(self.scenario["ip"], self.scenario["at"], network="vpc-pagamentos-prod",
                          graph=self.graph, facts=self.facts, proposal=proposal)

    def test_order_by_impact(self):
        first = self.generated[0]
        self.assertEqual((first["source"], first["field"]), ("snyk", "project.name"))
        self.assertGreater(first["impact"]["findings_gaining_business_unit"], 0)

    def test_isolated_trial(self):
        inv = self.find_proposal("compute_inventory", "new_relationship")
        fx = self.find_proposal("source_x", "new_relationship")
        trial.prepare(inv["id"], self.workspace, self.graph, self.facts, relationship_name="USES_IDENTITY")
        trial.prepare(fx["id"], self.workspace, self.graph, self.facts, relationship_name="QUERIES")
        e = self.scenario["expected"]
        self.assertEqual(self.investigate()["traversal"]["identity"], [])
        with_trial = self.investigate(inv["id"])["traversal"]
        self.assertEqual(ids(with_trial["identity"]), [e["identity"]])
        self.assertEqual(ids(with_trial["reach"]), e["reach"])
        self.assertEqual(self.investigate(fx["id"])["traversal"]["identity"], [])  # only its own data
        self.assertEqual(trial.discard(inv["id"], self.workspace, self.graph, self.facts)["edges"], 14)
        trial.discard(fx["id"], self.workspace, self.graph, self.facts)
        remaining = self.graph.cypher("MATCH ()-[r {load_state: 'in_trial'}]->() RETURN count(r) AS n")[0]["n"]
        self.assertEqual(remaining, 0)

    def test_facts_under_trial(self):
        snyk = self.find_proposal("snyk", "mapping", "project.name")
        model, pattern = validate.load_model(), validate.load_pattern("T1071")
        traversal = traverse(self.graph, pattern, [self.scenario["expected"]["address"]], self.scenario["at"])
        self.assertEqual(search_facts(self.facts, model, pattern, traversal)["repository_findings"], [])
        summary = trial.prepare(snyk["id"], self.workspace, self.graph, self.facts)
        self.assertEqual(summary["facts"], 63)
        with_trial = search_facts(self.facts, model, pattern, traversal, proposal=snyk["id"])
        self.assertEqual(sorted(d["context"]["id"] for d in with_trial["repository_findings"]),
                         self.scenario["expected"]["facts"]["repository_findings"])
        self.assertEqual(with_trial["repository_findings"][0]["context"]["business_unit_origin_level"], "execution")
        self.assertEqual(search_facts(self.facts, model, pattern, traversal)["repository_findings"], [])

    def test_new_source_cycle(self):
        before = count(self.graph, self.facts)[1]
        m1 = self.find_proposal("source_x", "mapping", "hx_ref")
        m2 = self.find_proposal("source_x", "mapping", "dbx")
        rel = self.find_proposal("source_x", "new_relationship")
        trial.prepare(rel["id"], self.workspace, self.graph, self.facts, relationship_name="QUERIES")
        with self.assertRaises(decision.Refusal):
            decision.approve(rel["id"], REVIEWER, self.workspace, self.graph, self.facts, relationship_name="QUERIES")
        decision.approve(m1["id"], REVIEWER, self.workspace, self.graph, self.facts)
        decision.approve(m2["id"], REVIEWER, self.workspace, self.graph, self.facts)
        r = decision.approve(rel["id"], REVIEWER, self.workspace, self.graph, self.facts, relationship_name="QUERIES")
        self.assertEqual(r["ontology_version"], "0.3.0")
        edges = self.graph.cypher("MATCH ()-[r:QUERIES]->() RETURN r.load_state AS state, r.proposal AS p, "
                                  "r.ontology_version AS v")
        self.assertEqual(len(edges), 6)
        self.assertEqual({(a["state"], a["p"], a["v"]) for a in edges}, {(None, rel["id"], "0.3.0")})
        pattern = {"technique": "test", "name": "test", "start_type": "Compute", "hops": [
            {"id": "database", "starts_from": "start", "from": "Compute", "relationship": "QUERIES", "to": "Database"}]}
        t = traverse(self.graph, pattern, [self.scenario["expected"]["resource"]], self.scenario["at"])
        self.assertEqual([l["node"]["name"] for l in t["database"]], ["db-pagamentos"])
        self.assertEqual(count(self.graph, self.facts)[1], before)

    def test_approved_rediscovered_relationship_holds_without_proposal(self):
        inv = self.find_proposal("compute_inventory", "new_relationship")
        trial.prepare(inv["id"], self.workspace, self.graph, self.facts, relationship_name="USES_IDENTITY")
        exit_code = cli.main(["--workspace", str(self.workspace.root), "approve", inv["id"], "--reviewer", REVIEWER,
                           "--relationship-name", "USES_IDENTITY"])
        self.assertEqual(exit_code, 0)
        e = self.scenario["expected"]
        t = self.investigate()["traversal"]
        self.assertEqual(ids(t["identity"]), [e["identity"]])
        self.assertEqual(ids(t["reach"]), e["reach"])
        n = self.graph.cypher("MATCH ()-[r:USES_IDENTITY {load_state: 'in_trial'}]->() RETURN count(r) AS n")[0]["n"]
        self.assertEqual(n, 0)

    def test_reject_discards_the_trial(self):
        rule = self.find_proposal("tenable_cs", "rule")
        trial.prepare(rule["id"], self.workspace, self.graph, self.facts)
        decision.reject(rule["id"], REVIEWER, "a conta já vem do inventário", self.workspace, self.graph, self.facts)
        n = self.graph.cypher("MATCH ()-[r {proposal: $p}]->() RETURN count(r) AS n", p=rule["id"])[0]["n"]
        self.assertEqual(n, 0)
        _, again = discover(self.workspace, self.graph, self.facts)
        self.assertNotIn(rule["id"], [p["id"] for p in again])


if __name__ == "__main__":
    unittest.main()
