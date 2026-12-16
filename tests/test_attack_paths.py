"""Exposure, crown jewels and attack paths (openspec/changes/attack-paths, tasks 2.3, 3.2 and 3.3).

The unit tests build a traversal by hand. The integration tests need the stores loaded with the
synthetic data (python3 -m synthetic.generate && python3 -m context.load); they are skipped otherwise.
"""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from context import attack_paths as ap
from context import crown_jewels
from context.stores import Facts, Graph, StoreError

ROOT = Path(__file__).resolve().parent.parent
SCENARIO = ROOT / "data" / "synthetic" / "scenario.json"


def row(from_, id_, type_, edge=None, **props):
    return {"from": from_, "node": {"id": id_, "type": type_, "name": id_, **props}, "edge": edge or {"source": "t"},
            "depth": 1}


class Units(unittest.TestCase):
    def test_priority_from_the_weights(self):
        w = ap.weights()
        self.assertEqual(ap.score(w, "load_balancer", "public_exploit", "high", "write")[0], 80)
        self.assertEqual(ap.score(w, "data", "data", "high", "data")[0], 60)
        value, factors = ap.score(w, "public_ip", "none", "high", "read")
        self.assertEqual((value, factors["exposure"], factors["exploitability"]), (11, 0.9, 0.2))
        self.assertEqual(ap.score(w, "load_balancer", "critical", "medium", "admin")[0], 42)

    def test_highest_impact(self):
        self.assertEqual(ap.highest_impact({"impact": {"availability": "low", "integrity": "medium"}}), "medium")

    def test_chains_are_rebuilt_from_the_rows(self):
        traversal = {
            "entry": [row("internet", "lb", "EntryPoint", {"source": "t", "port": "443"}, kind="load_balancer")],
            "routed": [row("lb", "app", "Workload")],
            "exposed_compute": [row("internet", "vm", "VirtualMachine")],
            "exposed_data": [row("internet", "bucket", "Bucket")],
            "image": [row("app", "img", "Image")],
            "repository": [row("img", "repo", "Repository")],
            "identity": [row("app", "role-a", "WorkloadIdentity"), row("vm", "role-b", "WorkloadIdentity")],
            "assumable": [row("role-a", "role-c", "WorkloadIdentity")],
            "reach": [row("role-a", "db", "Database", {"level": "write"}), row("role-c", "logs", "Bucket", {"level": "read"}),
                      row("role-b", "db", "Database", {"level": "read"})],
        }
        chains = {(c["compute"], c["target"]): c for c in ap.rebuild(traversal)}
        self.assertEqual(set(chains), {("app", "db"), ("app", "logs"), ("vm", "db"), (None, "bucket")})
        through_lb = chains[("app", "db")]
        self.assertEqual([n["id"] for n, _ in through_lb["steps"]], ["lb", "app", "role-a", "db"])
        self.assertEqual((through_lb["exposure"], through_lb["access"]), ("load_balancer", "write"))
        self.assertEqual(through_lb["exploit_targets"], ["app", "img", "repo"])
        self.assertEqual([n["id"] for n, _ in chains[("app", "logs")]["steps"]], ["lb", "app", "role-a", "role-c", "logs"])
        self.assertEqual(chains[("vm", "db")]["exposure"], "public_ip")
        self.assertEqual((chains[(None, "bucket")]["exposure"], chains[(None, "bucket")]["access"]), ("data", "data"))

    def test_lateral_factor_keeps_the_direct_priorities(self):
        w = ap.weights()
        self.assertEqual(w["lateral"], {"direct": 1.0, "public_exploit": 0.9, "critical": 0.7, "none": 0.4})
        self.assertEqual([ap.score(w, *args)[0] for args in (
            ("load_balancer", "public_exploit", "high", "write"), ("data", "data", "high", "data"),
            ("load_balancer", "public_exploit", "high", "read"), ("public_ip", "none", "high", "read"))],
            [80, 60, 60, 11])
        value, factors = ap.score(w, "load_balancer", "public_exploit", "high", "read", "none")
        self.assertEqual((value, factors["lateral"]), (24, 0.4))

    def test_lateral_chain_follows_the_second_compute(self):
        traversal = {
            "entry": [row("internet", "lb", "EntryPoint", kind="load_balancer")],
            "routed": [row("lb", "app", "Workload")],
            "lateral": [row("app", "peer", "Workload", {"source": "vpc_flow", "port": "8080", "flows": 1, "bytes": 3120,
                                                         "since": "s", "until": "u"}),
                        row("app", "app", "Workload")],  # a compute that talks to itself is no hop
            "image": [row("app", "img", "Image"), row("peer", "img-p", "Image")],
            "repository": [row("img-p", "repo-p", "Repository")],
            "identity": [row("app", "role-a", "WorkloadIdentity"), row("peer", "role-p", "WorkloadIdentity")],
            "reach": [row("role-a", "db", "Database", {"level": "write"}), row("role-p", "db", "Database", {"level": "read"})],
        }
        chains = ap.rebuild(traversal)
        self.assertEqual(len(chains), 2)
        direct, lateral = sorted(chains, key=lambda c: bool(c["lateral"]))
        self.assertIsNone(direct["lateral"])
        self.assertEqual([n["id"] for n, _ in lateral["steps"]], ["lb", "app", "peer", "role-p", "db"])
        self.assertEqual(lateral["steps"][2][1], {"relationship": "CONNECTS_TO", "source": "vpc_flow", "since": "s",
                                                  "until": "u", "port": "8080", "flows": 1, "bytes": 3120})
        self.assertEqual((lateral["compute"], lateral["exploit_targets"], lateral["access"]), ("app", ["app", "img"], "read"))
        self.assertEqual(lateral["lateral"], {"compute": "peer", "exploit_targets": ["peer", "img-p", "repo-p"]})

    def test_exploitable_findings(self):
        by_target = {"repo": [{"context": {"id": "F1", "public_exploit": True}, "vulnerability": {"severity": "high"}},
                              {"context": {"id": "F2"}, "vulnerability": {"severity": "medium"}}],
                     "app": [{"context": {"id": "F3"}, "severity": "critical"}]}
        self.assertEqual([f["id"] for f in ap.exploitable_findings(by_target, ["app", "img", "repo"])], ["F1", "F3"])

    def test_declarations_grammar(self):
        self.assertEqual(crown_jewels.errors(), [])
        bad = "crown_jewels:\n  - {id: x, name: X, impact: {confidentiality: high}, designates: [{id: a}]}\n"
        self.assertTrue(any("reason" in e for e in crown_jewels.errors(text=bad)))
        twice = ("crown_jewels:\n" + "  - {id: x, name: X, reason: r, impact: {integrity: low}, designates: [{id: a}]}\n" * 2)
        self.assertTrue(any("declared twice" in e for e in crown_jewels.errors(text=twice)))


def stores_loaded():
    try:
        return SCENARIO.exists() and bool(Graph().cypher("MATCH (n:Entity:Internet) RETURN count(n) AS n")[0]["n"])
    except StoreError:
        return False


@unittest.skipUnless(stores_loaded(), "stores with the synthetic data (with exposure) are not loaded")
class OnTheData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = json.loads(SCENARIO.read_text(encoding="utf-8"))
        cls.graph, cls.facts = Graph(), Facts()
        cls.result = ap.attack_paths(cls.graph, cls.facts, cls.c["at"])

    # 2.3
    def test_one_internet_node_and_the_exposure_edges(self):
        g = self.graph
        self.assertEqual(g.cypher("MATCH (n:Entity:Internet) RETURN collect(n.id) AS ids")[0]["ids"], ["internet"])
        lb = g.cypher("MATCH (:Entity:Internet)-[r:EXPOSES]->(e:Entity:EntryPoint {name: 'lb-api-checkout'}) "
                      "RETURN properties(r) AS r, e.kind AS kind")[0]
        self.assertEqual((lb["kind"], lb["r"]["port"], lb["r"]["protocol"], lb["r"]["opened_by"], lb["r"]["source"]),
                         ("load_balancer", "443", "tcp", "sg-0a1b-checkout-443", "kubernetes_exposure"))
        closed = g.cypher("MATCH (:Entity:Internet)-[r:EXPOSES]->(e:Entity {id: $id}) RETURN r.until AS until",
                          id=self.c["traps"]["closed_exposure"]["entry"])[0]
        self.assertLess(closed["until"], self.c["at"])

    def test_crown_jewel_in_the_graph(self):
        rows = self.graph.cypher("MATCH (j:Entity:CrownJewel)-[r:DESIGNATES]->(t) "
                                 "RETURN j.id AS j, j.name AS name, r.source AS source, t.name AS t ORDER BY t")
        self.assertEqual([(r["j"], r["source"], r["t"]) for r in rows],
                         [("crown-jewel:dados-de-cartao", "declaration", "comprovantes-pagamentos"),
                          ("crown-jewel:dados-de-cartao", "declaration", "db-pagamentos")])

    def test_missing_target_is_reported_without_stopping(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            (tmp / "crown_jewels.yaml").write_text(
                "crown_jewels:\n  - id: x\n    name: X\n    reason: r\n    impact: {confidentiality: high}\n"
                "    designates:\n      - {name: db-pagamentos, scope: pagamentos-prod}\n"
                "      - {id: 'arn:aws:s3:::nao-existe'}\n", encoding="utf-8")
            resolved, missing = crown_jewels.resolve(self.graph, crown_jewels.read(tmp))
            self.assertEqual(len(resolved["x"]), 1)
            self.assertEqual(missing, [{"crown_jewel": "x", "target": {"id": "arn:aws:s3:::nao-existe"}}])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    # 3.3
    def test_paths_match_the_answer_key(self):
        computes = lambda p: [s["node"]["id"] for s in p["steps"] if s["node"]["type"] in
                              ("Workload", "VirtualMachine", "Function")] + [None, None]
        got = [(p["priority"], p["steps"][-1]["node"]["id"], computes(p)[0], computes(p)[1] if p["lateral"] else None,
                sorted(f["id"] for f in p["exploitable_by"]), sorted(f["id"] for f in p["lateral_exploitable_by"]))
               for p in self.result["paths"]]
        expected = [(p["score"], p["target"], p["compute"], p["lateral"], p["exploitable_by"], p["lateral_exploitable_by"])
                    for p in self.c["attack_paths"]]
        key = lambda p: (-p[0], p[1], p[2] or "", p[3] or "")
        self.assertEqual(sorted(got, key=key), sorted(expected, key=key))
        self.assertEqual([p[0] for p in got], sorted((p[0] for p in got), reverse=True))
        top = self.result["paths"][0]
        self.assertEqual([s["node"].get("name") for s in top["steps"]],
                         ["internet", "lb-api-checkout", "api-checkout", "api-checkout-role", "db-pagamentos"])
        self.assertEqual(top["exploitable_by"][0]["id"], "ACH-SYNT-00001")
        self.assertTrue(top["exploitable_by"][0]["public_exploit"])
        self.assertEqual(top["steps"][1]["edge"]["opened_by"], "sg-0a1b-checkout-443")

    # lateral-movement 2.4
    def test_lateral_path_of_the_scenario(self):
        lateral = [p for p in self.result["paths"] if p["lateral"]]
        self.assertEqual(len(lateral), 1)
        p = lateral[0]
        self.assertEqual([s["node"].get("name") for s in p["steps"]],
                         ["internet", "lb-api-checkout", "api-checkout", "api-antifraude", "api-antifraude-role",
                          "db-pagamentos"])
        edge = p["steps"][3]["edge"]
        self.assertEqual((edge["relationship"], edge["port"], edge["flows"], edge["since"], edge["until"]),
                         ("CONNECTS_TO", "8080", 1, "2026-11-20T03:10:00Z", "2026-11-20T03:10:05Z"))
        self.assertEqual((p["priority"], p["factors"]["lateral"], p["lateral_exploitability"], p["lateral_exploitable_by"]),
                         (24, 0.4, "none", []))
        self.assertEqual(p["exploitable_by"][0]["id"], "ACH-SYNT-00001")
        self.assertFalse(p["potential"])
        self.assertEqual(sorted((q["priority"] for q in self.result["paths"] if not q["lateral"]), reverse=True),
                         [80, 60, 60, 11, 11])
        self.assertTrue(all(q["factors"]["lateral"] == 1.0 for q in self.result["paths"] if not q["lateral"]))

    def test_external_destination_is_no_hop(self):
        # The scenario IP also talks to the C2 (an ExternalEndpoint): that edge exists but never becomes a step.
        c2 = self.graph.cypher("MATCH (:Entity)-[r:CONNECTS_TO]->(e:Entity:ExternalEndpoint) RETURN count(r) AS n")[0]["n"]
        self.assertGreater(c2, 0)
        self.assertFalse(any(s["node"]["type"] == "ExternalEndpoint" for p in self.result["paths"] for s in p["steps"]))

    def test_lateral_path_leaves_the_window(self):
        later = ap.attack_paths(self.graph, self.facts, "2026-12-21T03:12:00Z")
        self.assertFalse(any(p["lateral"] for p in later["paths"]))
        self.assertTrue(later["paths"])

    def test_traverse_window(self):
        from context import tools
        hop = {"id": "peer", "starts_from": "start", "from": "Compute", "relationship": "CONNECTS_TO", "to": "Compute"}
        start = [self.c["expected"]["resource"]]
        names = lambda h, at: [r["node"]["name"] for r in tools.traverse(self.graph, {"hops": [h]}, start, at)["peer"]]
        # Without a window the connection that ended at 03:10:05 is not in force at 03:12.
        self.assertEqual(names(hop, self.c["at"]), [])
        windowed = {**hop, "observed_within": "P30D"}
        self.assertEqual(names(windowed, self.c["at"]), ["api-antifraude"])
        self.assertEqual(names({**hop, "observed_within": "PT1M"}, self.c["at"]), [])
        self.assertEqual(names(windowed, "2026-11-20T03:09:00Z"), [])  # before it was first seen
        self.assertEqual(names(windowed, "2026-12-21T03:12:00Z"), [])  # ended before the window
        self.assertEqual(tools.window_start("2026-11-20T03:12:00Z", "P30D"), "2026-10-21T03:12:00Z")

    def test_potential_and_closed(self):
        bastion = [p for p in self.result["paths"] if p["exposure"] == "public_ip"]
        self.assertTrue(bastion and all(p["potential"] and p["priority"] == 11 for p in bastion))
        dev = self.c["traps"]["closed_exposure"]["resource"]
        self.assertFalse(any(s["node"]["id"] == dev for p in self.result["paths"] for s in p["steps"]))

    def test_filters_and_limit(self):
        one = ap.attack_paths(self.graph, self.facts, self.c["at"], limit=1)
        self.assertEqual((len(one["paths"]), one["total"], one["omitted"]), (1, 6, 5))
        none = ap.attack_paths(self.graph, self.facts, self.c["at"], crown_jewel="outro")
        self.assertEqual(none["total"], 0)
        through = ap.attack_paths(self.graph, self.facts, self.c["at"], through=[self.c["expected"]["resource"]])
        self.assertEqual(through["total"], 3)

    def test_crown_jewel_under_trial(self):
        tmp = Path(tempfile.mkdtemp()) / "ontology"
        try:
            shutil.copytree(ROOT / "ontology", tmp, ignore=shutil.ignore_patterns("__pycache__", "*.py"))
            text = (tmp / "crown_jewels.yaml").read_text(encoding="utf-8")
            (tmp / "crown_jewels.yaml").write_text(text + (
                "  - id: logs-centrais\n    name: Logs centrais\n    reason: Trilha de auditoria da organização.\n"
                "    impact: {integrity: high}\n    designates:\n      - {name: logs-centralizados, scope: plataforma-shared}\n"),
                encoding="utf-8")
            with_it = ap.attack_paths(self.graph, self.facts, self.c["at"], ontology=tmp)
            logs = [p for p in with_it["paths"] if p["crown_jewel"]["id"] == "logs-centrais"]
            self.assertTrue(logs)
            self.assertTrue(all(p["crown_jewel"]["in_trial"] for p in logs))
            self.assertIn("conciliacao-cross-role", [s["node"].get("name") for s in logs[0]["steps"]])
            self.assertEqual(self.result["total"], 6)
        finally:
            shutil.rmtree(tmp.parent, ignore_errors=True)


@unittest.skipUnless(stores_loaded(), "stores with the synthetic data (with exposure) are not loaded")
class Endpoint(unittest.TestCase):
    """GET /api/attack-paths (task 5.3), on a copy of the project, as the edit tests do."""

    def setUp(self):
        from discovery.workspace import Workspace
        from tests.test_portal_proposals import git, portal
        self.c = json.loads(SCENARIO.read_text(encoding="utf-8"))
        self.tmp = Path(tempfile.mkdtemp())
        shutil.copytree(ROOT / "ontology", self.tmp / "ontology", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(ROOT / "proposals", self.tmp / "proposals")
        git(self.tmp, "init", "-q"); git(self.tmp, "add", "-A"); git(self.tmp, "commit", "-qm", "copy")
        self.app, self.client, self.keys, self.audit = portal(Workspace(self.tmp))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def get(self, role="reader", **query):
        return self.client.get("/api/attack-paths", params={"at": self.c["at"], **query},
                               headers=self.keys.header(role) if role else {})

    def test_reader_gets_the_ordered_paths(self):
        r = self.get()
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertEqual([p["priority"] for p in body["paths"]], [80, 60, 60, 24, 11, 11])
        self.assertEqual(body["crown_jewels"][0]["name"], "Dados de cartão")
        self.assertIn("exposure", body["weights"])
        self.assertEqual(self.get(role=None).status_code, 401)

    def test_filter_and_limit(self):
        self.assertEqual(self.get(crown_jewel="outro").json()["total"], 0)
        self.assertEqual(self.get(crown_jewel="dados-de-cartao").json()["total"], 6)
        one = self.get(limit=1).json()
        self.assertEqual((len(one["paths"]), one["total"], one["omitted"]), (1, 6, 5))
        self.assertEqual(self.get(crown_jewel="../x").status_code, 422)

    def test_crown_jewel_in_an_edit_under_trial(self):
        text = (self.tmp / "ontology" / "crown_jewels.yaml").read_text(encoding="utf-8") + (
            "  - id: logs-centrais\n    name: Logs centrais\n    reason: Trilha de auditoria.\n"
            "    impact: {integrity: high}\n    designates:\n      - {name: logs-centralizados, scope: plataforma-shared}\n")
        saved = self.client.post("/api/edits", json={"summary": "logs centrais", "files": {"crown_jewels.yaml": text}},
                                 headers=self.keys.header("tester"))
        self.assertEqual(saved.status_code, 201, saved.text)
        with_it = self.get(proposal=saved.json()["id"]).json()
        names = {p["crown_jewel"]["name"] for p in with_it["paths"]}
        self.assertIn("Logs centrais", names)
        self.assertTrue(next(j for j in with_it["crown_jewels"] if j["id"] == "logs-centrais")["in_trial"])
        self.assertNotIn("Logs centrais", {p["crown_jewel"]["name"] for p in self.get().json()["paths"]})


if __name__ == "__main__":
    unittest.main()
