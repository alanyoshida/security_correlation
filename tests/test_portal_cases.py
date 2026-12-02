"""Ontology test cases through the portal API (spec ontology-tests; tasks 5.1 to 5.3).

Saving, running and judging run on a copy of the project in a temporary git
repository, against the normal load of the stores. The USES_IDENTITY comparison
runs on the evaluation copy (relationship removed) and restores the normal load.
"""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import yaml
from fastapi.testclient import TestClient

from cogl import language
from context.load import load
from discovery import proposals as discovery_proposals, trial
from discovery.discover import discover
from discovery.evaluate import prepare_copy
from discovery.workspace import Workspace
from portal.api.results import MemoryResults, ontology_version
from tests.portal_support import SETTINGS, Keys, MemoryAudit  # noqa: F401
from tests.test_discovery_integration import SOURCE_DIR, connect_stores
from tests.test_portal_proposals import git, portal

ROOT = Path(__file__).resolve().parent.parent
SCENARIO = json.loads((SOURCE_DIR / "scenario.json").read_text(encoding="utf-8")) \
    if (SOURCE_DIR / "scenario.json").exists() else None


def project_copy():
    tmp = Path(tempfile.mkdtemp())
    shutil.copytree(ROOT / "ontology", tmp / "ontology", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(ROOT / "proposals", tmp / "proposals")
    git(tmp, "init", "-q")
    git(tmp, "add", "-A")
    git(tmp, "commit", "-qm", "copy")
    return tmp


class Cases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        connect_stores()
        if SCENARIO is None:
            raise unittest.SkipTest("synthetic data not generated")
        cls.e = SCENARIO["expected"]

    def setUp(self):
        self.tmp = project_copy()
        self.workspace = Workspace(self.tmp)
        self.results = MemoryResults()
        self.app, self.client, self.keys, self.audit = portal(self.workspace, self.results)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def post(self, path, body=None, role="tester"):
        return self.client.post(path, json=body, headers=self.keys.header(role))

    def save(self, **extra):
        body = {"title": "Cenário do IP", "question": "Qual o plano de remediação?", "value": SCENARIO["ip"],
                "at": SCENARIO["at"], "network": self.e["network"], **extra}
        return self.post("/api/cases", body)

    # 5.1
    def test_save_the_ip_scenario(self):
        r = self.save()
        self.assertEqual(r.status_code, 201, r.text)
        case, commit = r.json()["case"], r.json()["commit"]
        path = self.tmp / "cases" / f"{case['id']}.yaml"
        saved = yaml.safe_load(path.read_text(encoding="utf-8"))
        self.assertEqual(language.check_shape(saved, "case"), [])
        self.assertEqual(saved["expected"]["hops"]["identity"], [self.e["identity"]])
        self.assertEqual(saved["expected"]["hops"]["reach"], sorted(self.e["reach"]))
        self.assertEqual(saved["expected"]["facts"]["previous_incidents"], self.e["facts"]["previous_incidents"])
        self.assertEqual(git(self.tmp, "log", "-1", "--format=%an <%ae>", commit), "Test Tester <tester@portal.test>")
        self.assertEqual(git(self.tmp, "show", "--name-only", "--format=", commit), f"cases/{case['id']}.yaml")
        self.assertEqual(self.save().status_code, 409)

    def test_remove_a_node_before_saving(self):
        r = self.save(remove=["arn:aws:s3:::logs-centralizados"])
        saved = r.json()["case"]
        self.assertNotIn("arn:aws:s3:::logs-centralizados", saved["expected"]["hops"]["reach"])
        self.assertEqual(saved["removed"], ["arn:aws:s3:::logs-centralizados"])

    def test_reader_cannot_save_and_ambiguous_is_refused(self):
        self.assertEqual(self.post("/api/cases", {"title": "x", "value": SCENARIO["ip"], "at": SCENARIO["at"]},
                                   "reader").status_code, 403)
        r = self.post("/api/cases", {"title": "x", "value": SCENARIO["ip"], "at": SCENARIO["at"]})
        self.assertEqual(r.status_code, 422)
        self.assertIn("ambiguous", r.json()["detail"])

    # 5.2 (without the USES_IDENTITY part, which is in Rediscovery)
    def write_case(self, hops, facts=None):
        case = self.save().json()["case"]
        case["expected"] = {"hops": hops, "facts": facts or {}}
        (self.tmp / "cases" / f"{case['id']}.yaml").write_text(yaml.safe_dump(case), encoding="utf-8")
        return case["id"]

    def test_extra_ids_do_not_fail(self):
        id_ = self.write_case({"resource": [self.e["resource"]]})
        run = self.post(f"/api/cases/{id_}/run").json()
        self.assertTrue(run["passed"])
        self.assertEqual(run["summary"], "passed")
        self.assertIn(self.e["identity"], run["detail"]["hops"]["identity"]["extra_without"])
        self.assertEqual(run["ontology_version"], ontology_version(self.tmp))

    def test_missing_id_fails(self):
        id_ = self.write_case({"identity": [self.e["identity"], "arn:aws:iam::0:role/does-not-exist"]})
        run = self.post(f"/api/cases/{id_}/run").json()
        self.assertFalse(run["passed"])
        self.assertEqual(run["detail"]["hops"]["identity"]["missing_without"], ["arn:aws:iam::0:role/does-not-exist"])
        listed = self.client.get("/api/cases", headers=self.keys.header("reader")).json()["cases"]
        self.assertFalse(listed[0]["last_run"]["passed"])
        self.assertTrue(listed[0]["last_run"]["current"])

    def test_run_all_is_a_job(self):
        self.write_case({"resource": [self.e["resource"]]})
        r = self.post("/api/cases/run-all", {"proposal": None})
        self.assertEqual(r.status_code, 202)
        job = self.app.state.jobs.wait(r.json()["job_id"], timeout=60)
        self.assertEqual((job["state"], job["result"]["runs"], job["result"]["passed"]), ("ok", 1, 1))

    def test_the_project_cases_pass(self):
        # Every case of the project, the three triages of more-triage-patterns included, passes on the synthetic data.
        shutil.copytree(ROOT / "cases", self.tmp / "cases")
        names = sorted(p.stem for p in (ROOT / "cases").glob("*.yaml"))
        self.assertGreaterEqual(len(names), 4)
        r = self.post("/api/cases/run-all", {"proposal": None})
        job = self.app.state.jobs.wait(r.json()["job_id"], timeout=120)
        self.assertEqual((job["state"], job["result"]["runs"], job["result"]["passed"]), ("ok", len(names), len(names)))

    # 5.3
    def test_judgment_shows_in_the_detail(self):
        p = sorted(self.workspace.all_in("pending"), key=discovery_proposals.sort_key)[0]
        r = self.post(f"/api/proposals/{p['id']}/judgments",
                      {"verdict": "does_not_make_sense", "comment": "o campo é do time errado", "by": "Mallory"})
        self.assertEqual(r.status_code, 201, r.text)
        detail = self.client.get(f"/api/proposals/{p['id']}", headers=self.keys.header("reader")).json()
        j = detail["judgments"][-1]
        self.assertEqual((j["verdict"], j["comment"], j["by"]),
                         ("does_not_make_sense", "o campo é do time errado", "Test Tester <tester@portal.test>"))
        self.assertEqual(j["ontology_version"], ontology_version(self.tmp))
        self.assertEqual(discovery_proposals.shape_errors(self.workspace.read(p["id"])), [])
        self.assertEqual(git(self.tmp, "log", "-1", "--format=%an <%ae>"), "Test Tester <tester@portal.test>")
        self.assertEqual(self.post(f"/api/proposals/{p['id']}/judgments", {"verdict": "maybe"}).status_code, 422)
        self.assertEqual(self.post(f"/api/proposals/{p['id']}/judgments", {"verdict": "makes_sense"},
                                   "reader").status_code, 403)


class Rediscovery(unittest.TestCase):
    """The proposal that recreates USES_IDENTITY, on the evaluation copy (reloads the stores)."""

    @classmethod
    def setUpClass(cls):
        cls.graph, cls.facts = connect_stores()
        cls.answer_key = json.loads((SOURCE_DIR / "discovery_answer_key.json").read_text(encoding="utf-8"))
        cls.tmp = tempfile.TemporaryDirectory()
        cls.workspace = prepare_copy(Path(cls.tmp.name) / "workspace", cls.answer_key)
        assert load(SOURCE_DIR, cls.graph, cls.facts, cls.workspace.ontology)["consistent"]
        _, generated = discover(cls.workspace, cls.graph, cls.facts)
        cls.inv = next(p for p in generated if p["source"] == "compute_inventory" and p["kind"] == "new_relationship")
        trial.prepare(cls.inv["id"], cls.workspace, cls.graph, cls.facts, relationship_name="USES_IDENTITY")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()
        assert load(SOURCE_DIR, cls.graph, cls.facts)["consistent"]

    def test_identity_and_reach_go_from_empty_to_filled(self):
        e = SCENARIO["expected"]
        app, client, keys, _ = portal(self.workspace)
        case = {"id": "case-0123456789", "title": "IP", "pattern": "T1071", "observable": SCENARIO["ip"],
                "at": SCENARIO["at"], "network": e["network"], "scope": None,
                "expected": {"hops": {"resource": [e["resource"]], "identity": [e["identity"]],
                                      "reach": sorted(e["reach"])}, "facts": {}},
                "created_by": "Test Tester <tester@portal.test>", "created_at": "2026-11-29T00:00:00Z"}
        (Path(self.workspace.root) / "cases").mkdir(exist_ok=True)
        (Path(self.workspace.root) / "cases" / f"{case['id']}.yaml").write_text(yaml.safe_dump(case))
        run = client.post(f"/api/cases/{case['id']}/run", json={"proposal": self.inv["id"]},
                          headers=keys.header("tester")).json()
        hops = run["detail"]["hops"]
        for hop in ("identity", "reach"):
            self.assertEqual(hops[hop]["without"], [], hop)
            self.assertEqual(hops[hop]["with"], case["expected"]["hops"][hop], hop)
            self.assertEqual(hops[hop]["entered"], case["expected"]["hops"][hop], hop)
        self.assertEqual(hops["resource"]["entered"], [])
        self.assertFalse(run["passed_without"])
        self.assertTrue(run["passed_with"])
        self.assertTrue(run["passed"])
        self.assertIn("with", run["detail"]["queries"])


if __name__ == "__main__":
    unittest.main()
