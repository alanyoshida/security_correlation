"""Triage assistant and pattern assistant (openspec/changes/triage-and-pattern-assistant, tasks 3.5 and 4.3).

The model is scripted (FakeClient): no network, no key. The tools are the real ones, on the
synthetic data; the tests are skipped when the stores are not up.
"""
import json
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from context.stores import Facts, Graph
from discovery import decision
from portal.api import assistants
from portal.api.app import create_app
from portal.api.jobs import Jobs, MemoryJobStore
from portal.api.results import MemoryResults
from tests.portal_support import SETTINGS, Keys, MemoryAudit
from tests.test_incident_mcp import tree
from tests.test_portal_agent import FakeClient, response, text, tool
from tests.test_portal_graph import SCENARIO, stores_ready

ROOT = Path(__file__).resolve().parent.parent
TRIAGE = (ROOT / "ontology" / "patterns" / "TRIAGEM-IP.yaml").read_text(encoding="utf-8")
COPY = TRIAGE.replace("technique: TRIAGEM-IP", "technique: TRIAGEM-COPIA")
BROKEN = COPY.replace("relationship: PART_OF", "relationship: TALKS_TO")


class Pure(unittest.TestCase):
    """The checks of the delivery, without stores."""

    def test_cited_ids_are_checked_against_the_tool_outputs(self):
        calls = [{"name": "traverse", "is_error": False, "output": json.dumps({"hops": [{"reached": [{"id": "a"}]}]})},
                 {"name": "x", "is_error": True, "output": "Error: b"}]
        report = assistants.check_report({"context": "c", "gaps": [], "hypotheses": [
            {"technique": "T1071", "evidence_ids": ["a", "b"], "next_pattern": "T1071"},
            {"technique": None, "evidence_ids": ["z"], "next_pattern": "T9999"}]}, calls, {"T1071"}, [])
        first, second = report["hypotheses"]
        self.assertEqual((first["unverified_ids"], first["no_evidence"], first["next_pattern"]), (["b"], False, "T1071"))
        self.assertEqual((second["no_evidence"], second["next_pattern"], second["next_pattern_missing"]),
                         (True, None, "T9999"))
        self.assertEqual(report["unverified_count"], 2)

    def test_computed_gaps_win_over_the_same_stated_hop(self):
        computed = [{"kind": "data", "hop": "service", "description": "empty", "source": "server"}]
        merged = assistants.merge_gaps(computed, [{"kind": "data", "hop": "service", "description": "x"},
                                                  {"kind": "model", "hop": None, "description": "fluxos"}])
        self.assertEqual([(g["kind"], g["source"]) for g in merged], [("data", "server"), ("model", "agent")])

    def test_triage_pattern_follows_the_type_lineage(self):
        from ontology import validate
        model = validate.load_model()
        patterns = [{"technique": "TRIAGEM-IP", "start_type": "NetworkAddress"},
                    {"technique": "TRIAGEM-RECURSO", "start_type": "Resource"}, {"technique": "T1071",
                                                                                   "start_type": "NetworkAddress"}]
        self.assertEqual(assistants.triage_pattern(patterns, "NetworkAddress", model), "TRIAGEM-IP")
        self.assertEqual(assistants.triage_pattern(patterns, "Workload", model), "TRIAGEM-RECURSO")
        self.assertIsNone(assistants.triage_pattern(patterns, "Identity", model))
        # more-triage-patterns: the patterns in force cover identities (with their subtypes), credentials and images.
        in_force = [validate.load_pattern(t) for t in ("TRIAGEM-IP", "TRIAGEM-RECURSO", "TRIAGEM-IDENTIDADE",
                                                       "TRIAGEM-CREDENCIAL", "TRIAGEM-IMAGEM", "T1078.004")]
        for type_, technique in (("Credential", "TRIAGEM-CREDENCIAL"), ("Image", "TRIAGEM-IMAGEM"),
                                 ("HumanIdentity", "TRIAGEM-IDENTIDADE"), ("WorkloadIdentity", "TRIAGEM-IDENTIDADE"),
                                 ("Identity", "TRIAGEM-IDENTIDADE"), ("Bucket", "TRIAGEM-RECURSO")):
            self.assertEqual(assistants.triage_pattern(in_force, type_, model), technique, type_)
        types = {t["pattern"]: t for t in assistants.triage_types(in_force, model)}
        self.assertEqual(sorted(types), ["TRIAGEM-CREDENCIAL", "TRIAGEM-IDENTIDADE", "TRIAGEM-IMAGEM", "TRIAGEM-IP",
                                         "TRIAGEM-RECURSO"])
        self.assertEqual(types["TRIAGEM-IDENTIDADE"]["types"], ["Identity", "HumanIdentity", "WorkloadIdentity"])
        self.assertEqual(types["TRIAGEM-CREDENCIAL"]["example"]["value"], "AKIASYNTEXEMPLO00001")
        self.assertNotIn("Identity", types["TRIAGEM-RECURSO"]["types"])

    def test_delivery_tools_are_strict_and_closed(self):
        for t in (assistants.REPORT_TRIAGE, assistants.SUBMIT_PATTERN):
            self.assertTrue(t["strict"])
            self.assertFalse(t["input_schema"]["additionalProperties"])
        names = [t["name"] for t in assistants.PATTERN_TOOLS]
        self.assertEqual(names, ["list_patterns", "resolve_observable", "traverse", "search_facts",
                                 "describe_ontology", "check_pattern", "submit_pattern"])
        self.assertNotIn("check_pattern", [t["name"] for t in assistants.TRIAGE_TOOLS])
        self.assertIn("attack_paths", [t["name"] for t in assistants.TRIAGE_TOOLS])
        self.assertNotIn("attack_paths", names)


@unittest.skipUnless(stores_ready(), "stores with the synthetic data are not up")
class Endpoints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = json.loads(SCENARIO.read_text(encoding="utf-8"))
        cls.e = cls.c["expected"]

    def portal(self, script=(), enabled=True):
        self.fake = FakeClient(script)
        self.results, self.audit, self.keys = MemoryResults(), MemoryAudit(), Keys()
        settings = (lambda: {"enabled": True, "model": "claude-opus-5-5", "reason": None, "key": "k"}) if enabled \
            else (lambda: {"enabled": False, "model": "claude-opus-5-5", "reason": "ANTHROPIC_API_KEY is not set"})
        self.app = create_app(settings=SETTINGS, keys=self.keys, audit=self.audit, results=self.results,
                              jobs=Jobs(MemoryJobStore(), refusals=(decision.Refusal, ValueError)),
                              agent_settings=settings, agent_client=lambda key: self.fake)
        self.client = TestClient(self.app)

    def post(self, path, body, role="tester"):
        return self.client.post(path, json=body, headers=self.keys.header(role))

    def finished(self, r):
        self.assertEqual(r.status_code, 202, r.text)
        job = self.app.state.jobs.wait(r.json()["job_id"], timeout=120)
        self.assertEqual(job["state"], "ok", job.get("error"))
        return job["result"]

    def alert(self, **extra):
        return {"type": "NetworkAddress", "value": self.c["ip"], "at": self.c["at"], "network": self.e["network"],
                "scope": None, **extra}

    def investigation(self):
        return [
            response("tool_use", tool("resolve_observable", "t1", type="NetworkAddress", value=self.c["ip"],
                                      at=self.c["at"], network=self.e["network"], scope=None)),
            response("tool_use", tool("traverse", "t2", pattern="TRIAGEM-IP", start=[self.e["address"]],
                                      at=self.c["at"]))]

    # more-triage-patterns 2.2
    def test_triage_types_for_the_tester(self):
        self.portal()
        self.assertEqual(self.client.get("/api/agent/triage/types", headers=self.keys.header("reader")).status_code,
                         403)
        r = self.client.get("/api/agent/triage/types", headers=self.keys.header("tester")).json()
        self.assertEqual([p["start_type"] for p in r["patterns"]],
                         ["Credential", "Identity", "Image", "NetworkAddress", "Resource"])

    def test_credential_triage_starts_with_its_pattern(self):
        key = self.c["triages"]["credential"]["start"]
        person = self.c["triages"]["credential"]["hops"]["identity"][0]
        report = {"context": "## Credencial\nchave da ana.exemplo", "gaps": [], "hypotheses": [
            {"technique": "T1078.004", "label": "conta de cloud", "confidence": "low", "evidence_ids": [key, person],
             "next_pattern": "T1078.004", "reasoning": "uso da chave"}]}
        self.portal([
            response("tool_use", tool("resolve_observable", "t1", type="Credential", value=key, at=self.c["at"],
                                      network=None, scope=None)),
            response("tool_use", tool("traverse", "t2", pattern="TRIAGEM-CREDENCIAL", start=[key], at=self.c["at"])),
            response("tool_use", tool("report_triage", "t3", **report))])
        out = self.finished(self.post("/api/agent/triage", {"type": "Credential", "value": key, "at": self.c["at"],
                                                            "network": None, "scope": None, "description": "uso estranho"}))
        self.assertEqual((out["status"], out["pattern"], out["report"]["unverified_count"]),
                         ("complete", "TRIAGEM-CREDENCIAL", 0))
        self.assertIn("Padrão de triagem: TRIAGEM-CREDENCIAL", self.fake.requests[0]["messages"][0]["content"])
        traversals = [c for c in out["tool_calls"] if c["name"] == "traverse"]
        self.assertEqual(traversals[0]["input"]["pattern"], "TRIAGEM-CREDENCIAL")
        self.assertIn(person, out["report"]["attack_paths"]["through"])
        # The person reads the bucket, but no path from the internet passes through her.
        self.assertEqual(out["report"]["attack_paths"]["total"], 0)
        self.assertIn("resource", [g["hop"] for g in out["report"]["gaps"] if g["kind"] == "data"])

    def test_identity_triage_finds_the_attack_paths_of_the_role(self):
        role = self.c["triages"]["identity"]["start"]
        report = {"context": "## Identidade\napi-checkout-role", "gaps": [], "hypotheses": [
            {"technique": "T1078.004", "label": "conta de cloud", "confidence": "low", "evidence_ids": [role],
             "next_pattern": "T1078.004", "reasoning": "role"}]}
        self.portal([
            response("tool_use", tool("traverse", "t1", pattern="TRIAGEM-IDENTIDADE", start=[role], at=self.c["at"])),
            response("tool_use", tool("report_triage", "t2", **report))])
        out = self.finished(self.post("/api/agent/triage", {
            "type": "WorkloadIdentity", "value": "api-checkout-role", "at": self.c["at"], "network": None,
            "scope": "pagamentos-prod", "description": "role usada fora do padrão"}))
        self.assertEqual(out["pattern"], "TRIAGEM-IDENTIDADE")
        paths = out["report"]["attack_paths"]
        self.assertIn(role, paths["through"])
        self.assertEqual(paths["paths"][0]["priority"], 80)
        self.assertEqual(paths["paths"][0]["steps"][-1]["name"], "db-pagamentos")

    # 3.5
    def test_triage_report_is_checked_and_nothing_is_written(self):
        report = {"context": "## Recurso\napi-checkout", "gaps": [], "hypotheses": [
            {"technique": "T1071", "label": "C2", "confidence": "medium", "evidence_ids": [self.e["resource"]],
             "next_pattern": "T1071", "reasoning": "saída"},
            {"technique": "T1567", "label": "exfiltração", "confidence": "low",
             "evidence_ids": [self.e["resource"], "FND-INVENTADO"], "next_pattern": "T1567", "reasoning": "?"}]}
        self.portal([*self.investigation(), response("tool_use", tool("report_triage", "t3", **report))])
        g, f = Graph(), Facts()
        count = lambda: g.cypher("MATCH (n) WITH count(n) AS n MATCH ()-[r]->() RETURN n, count(r) AS r")[0]
        docs = lambda: {i: f.call("GET", f"{i}/_count")["count"] for i in ("findings", "incidents", "risks")}
        state = lambda: (count(), docs(), tree(ROOT / "ontology"), tree(ROOT / "proposals"), tree(ROOT / "cases"))
        before = state()
        out = self.finished(self.post("/api/agent/triage", self.alert(description="saída para destino desconhecido")))
        self.assertEqual(state(), before)
        self.assertEqual((out["status"], out["pattern"]), ("complete", "TRIAGEM-IP"))
        self.assertIn("Padrão de triagem: TRIAGEM-IP", self.fake.requests[0]["messages"][0]["content"])
        first, second = out["report"]["hypotheses"]
        self.assertEqual((first["unverified_ids"], first["next_pattern"]), ([], "T1071"))
        self.assertEqual((second["unverified_ids"], second["next_pattern"], second["next_pattern_missing"]),
                         (["FND-INVENTADO"], None, "T1567"))
        self.assertEqual(out["report"]["unverified_count"], 1)
        self.assertIn(("data", "service", "server"),
                      [(g["kind"], g.get("hop"), g["source"]) for g in out["report"]["gaps"]])
        # attack-paths 6.2: the paths through the alert's resource or identity, not the bastion's.
        paths = out["report"]["attack_paths"]
        self.assertEqual([p["priority"] for p in paths["paths"]], [80, 60, 24])
        # lateral-movement 2.4: the lateral path through the alert's resource, with the port of the connection.
        lateral = paths["paths"][2]
        self.assertTrue(lateral["lateral"])
        self.assertEqual([s["name"] for s in lateral["steps"]][2:4], ["api-checkout", "api-antifraude"])
        self.assertEqual((lateral["steps"][3]["via"], lateral["steps"][3]["port"]), ("CONNECTS_TO", "8080"))
        self.assertEqual(lateral["lateral_exploitable_by"], [])
        self.assertTrue(all(any(s["id"] == self.e["resource"] for s in p["steps"]) for p in paths["paths"]))
        self.assertEqual(paths["paths"][0]["steps"][-1]["name"], "db-pagamentos")
        self.assertIn(self.e["identity"], paths["through"])
        stored = self.client.get(f"/api/agent/runs/{out['run']}", headers=self.keys.header("reader")).json()
        self.assertEqual(stored["report"], out["report"])
        listed = self.client.get("/api/agent/runs?kind=triage", headers=self.keys.header("reader")).json()["runs"]
        self.assertEqual(listed[0]["run"], out["run"])
        self.assertEqual(self.audit.records[-1]["action"], "run_triage")

    def test_triage_without_report_is_incomplete(self):
        self.portal([*self.investigation(), response("end_turn", text("Parece T1071."))])
        out = self.finished(self.post("/api/agent/triage", self.alert()))
        self.assertEqual((out["status"], out["stop"], out["report"], out["answer"]),
                         ("incomplete", "end_turn", None, "Parece T1071."))

    def test_type_without_triage_pattern_is_refused_before_the_model(self):
        self.portal()
        r = self.post("/api/agent/triage", {"type": "Repository", "value": "x"})
        self.assertEqual(r.status_code, 422)
        self.assertIn("Repository", r.json()["detail"])
        self.assertEqual(self.fake.requests, [])
        self.assertEqual(self.audit.records[-1]["result"], "refused")

    def test_off_without_key_and_roles(self):
        self.portal(enabled=False)
        self.assertEqual(self.post("/api/agent/triage", self.alert()).status_code, 503)
        self.assertEqual(self.post("/api/agent/pattern", {"request": "x"}).status_code, 503)
        self.portal()
        self.assertEqual(self.post("/api/agent/triage", self.alert(), role="reader").status_code, 403)
        self.assertEqual(self.post("/api/agent/pattern", {"request": "x"}, role="reader").status_code, 403)

    # 4.3
    def submit(self, yaml_text, id_="t9"):
        return response("tool_use", tool("submit_pattern", id_, technique="TRIAGEM-COPIA", yaml=yaml_text,
                                         rationale="cópia", gaps=[{"kind": "model", "hop": None,
                                                                   "description": "faltam fluxos de rede"}]))

    def test_draft_is_checked_again_by_the_server(self):
        self.portal([self.submit(COPY)])
        out = self.finished(self.post("/api/agent/pattern", {"request": "cópia da triagem",
                                                            "sample": self.alert()}))
        self.assertEqual((out["status"], out["ready_for_editor"]), ("complete", True))
        self.assertEqual((out["server_check"]["status"], out["server_check"]["errors"]), ("new", []))
        self.assertEqual(out["draft"]["technique"], "TRIAGEM-COPIA")
        kinds = [(g["kind"], g["source"]) for g in out["draft"]["gaps"]]
        self.assertIn(("model", "agent"), kinds)
        self.assertIn(("data", "server"), kinds)
        origin = assistants.drafted_by(self.results, out["run"])
        self.assertEqual((origin["run"], origin["model"]), (out["run"], "claude-opus-5-5"))

    def test_draft_with_errors_is_not_ready(self):
        self.portal([self.submit(BROKEN)])
        out = self.finished(self.post("/api/agent/pattern", {"request": "x", "sample": self.alert()}))
        self.assertFalse(out["ready_for_editor"])
        self.assertTrue(any("TALKS_TO" in e for e in out["server_check"]["errors"]))

    def test_round_limit_keeps_the_last_checked_draft(self):
        self.portal([response("tool_use", tool("check_pattern", "c1", yaml=BROKEN)),
                     response("tool_use", tool("check_pattern", "c2", yaml=COPY))])
        out = self.finished(self.post("/api/agent/pattern", {"request": "x", "sample": self.alert()}))
        self.assertEqual((out["status"], out["stop"], out["draft"]), ("incomplete", "round_limit", None))
        self.assertEqual(out["last_checked_draft"], COPY)

    def test_from_a_triage_run(self):
        self.portal([self.submit(COPY)])
        self.results.save({"kind": "triage", "run": "tri-0123456789", "person": "tester", "summary": "complete",
                           "detail": {"run": "tri-0123456789", "alert": self.alert(),
                                      "report": {"context": "ctx", "hypotheses": [], "gaps": []}}})
        out = self.finished(self.post("/api/agent/pattern", {"request": "padrão para a hipótese",
                                                            "triage_run": "tri-0123456789"}))
        self.assertEqual(out["sample"]["value"], self.c["ip"])
        self.assertIn("tri-0123456789", self.fake.requests[0]["messages"][0]["content"])
        self.assertEqual(self.post("/api/agent/pattern", {"request": "x", "triage_run": "tri-missing"}).status_code,
                         404)


if __name__ == "__main__":
    unittest.main()
