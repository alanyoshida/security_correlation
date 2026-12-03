"""Manual edit proposals (spec ontology-editor; tasks 6.1, 6.2 and 6.4).

Run on a copy of the project in a temporary git repository; the graph is read
(for the defects that come in and go out, and for the investigations), never written.
"""
import contextlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import yaml

from cogl import language
from discovery import __main__ as cli, decision, discover as discover_module, edit
from discovery.workspace import Workspace
from portal.api.results import MemoryResults
from tests.test_discovery_integration import SOURCE_DIR, connect_stores
from tests.test_portal_proposals import git, portal, tree_hash

ROOT = Path(__file__).resolve().parent.parent
WORKLOAD = "    description: Kubernetes workload (deployment, statefulset) and its pods.\n"
REVIEWER = "Ana Revisora <ana@exemplo.test>"


class Edits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        connect_stores()
        cls.scenario = json.loads((SOURCE_DIR / "scenario.json").read_text(encoding="utf-8"))

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        shutil.copytree(ROOT / "ontology", self.tmp / "ontology", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(ROOT / "proposals", self.tmp / "proposals")
        git(self.tmp, "init", "-q")
        git(self.tmp, "add", "-A")
        git(self.tmp, "commit", "-qm", "copy")
        self.workspace = Workspace(self.tmp)
        self.results = MemoryResults()
        self.app, self.client, self.keys, self.audit = portal(self.workspace, self.results)
        self.ontology = (self.tmp / "ontology" / "ontology.yaml").read_text(encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def save(self, files, summary="edição de teste", role="tester"):
        return self.client.post("/api/edits", json={"summary": summary, "files": files},
                                headers=self.keys.header(role))

    def with_attribute(self):
        return self.ontology.replace(WORKLOAD, WORKLOAD + "    attributes:\n      replicas: {range: integer}\n")

    def without_reach(self):
        path = self.tmp / "ontology" / "patterns" / "T1071.yaml"
        p = yaml.safe_load(path.read_text(encoding="utf-8"))
        p["hops"] = [h for h in p["hops"] if h["id"] != "reach"]
        p["facts"] = [f for f in p["facts"] if f["target"] != "reach"]
        return yaml.safe_dump(p, allow_unicode=True, sort_keys=False)

    def approve(self, id_):
        r = self.client.post(f"/api/proposals/{id_}/approve", json={}, headers=self.keys.header("approver"))
        if r.status_code != 202:
            return r.status_code, r.json()
        return 202, self.app.state.jobs.wait(r.json()["job_id"], timeout=60)

    # triage-and-pattern-assistant 5.3
    def draft_run(self, run="drf-0123456789"):
        self.results.save({"kind": "pattern_draft", "run": run, "person": "tester", "summary": "complete",
                           "detail": {"run": run, "model": "claude-opus-5-5", "draft": {
                               "technique": "T1071", "gaps": [
                                   {"kind": "model", "description": "faltam fluxos de rede", "hop": None,
                                    "source": "agent"},
                                   {"kind": "data", "description": "salto vazio", "hop": "service",
                                    "source": "server"}]}}})
        return run

    def test_edit_from_a_draft_records_its_origin(self):
        run = self.draft_run()
        r = self.client.post("/api/edits", json={"summary": "T1071 sem alcance", "drafted_by": run,
                                                 "files": {"patterns/T1071.yaml": self.without_reach()}},
                             headers=self.keys.header("tester"))
        self.assertEqual(r.status_code, 201, r.text)
        p = self.workspace.read(r.json()["id"])
        self.assertEqual(language.check_shape(p, "proposal"), [])
        self.assertEqual(p["created_by"], "Test Tester <tester@portal.test>")
        origin = p["evidence"]["drafted_by"]
        self.assertEqual((origin["run"], origin["model"]), (run, "claude-opus-5-5"))
        self.assertEqual([g["kind"] for g in origin["gaps"]], ["model", "data"])
        self.assertEqual(self.audit.records[-1]["params"]["drafted_by"], run)

    def test_unknown_origin_is_refused_and_nothing_is_created(self):
        before = tree_hash(self.tmp / "proposals")
        r = self.client.post("/api/edits", json={"summary": "x", "drafted_by": "drf-missing",
                                                 "files": {"patterns/T1071.yaml": self.without_reach()}},
                             headers=self.keys.header("tester"))
        self.assertEqual(r.status_code, 422)
        self.assertIn("drf-missing", r.json()["detail"]["message"])
        self.assertEqual(tree_hash(self.tmp / "proposals"), before)
        self.assertEqual(self.audit.records[-1]["result"], "refused")

    def test_edit_without_origin_has_no_drafted_by(self):
        r = self.save({"patterns/T1071.yaml": self.without_reach()})
        self.assertEqual(r.status_code, 201, r.text)
        self.assertNotIn("drafted_by", self.workspace.read(r.json()["id"])["evidence"])

    # 6.1 / 6.4
    def test_valid_edit_becomes_a_pending_proposal(self):
        before = (self.tmp / "ontology" / "ontology.yaml").read_text(encoding="utf-8")
        r = self.save({"ontology.yaml": self.with_attribute()})
        self.assertEqual(r.status_code, 201, r.text)
        id_ = r.json()["id"]
        self.assertTrue(id_.startswith("edt-"))
        p = self.workspace.read(id_)
        self.assertEqual(language.check_shape(p, "proposal"), [])
        self.assertEqual((p["kind"], p["source"], p["state"], p["created_by"]),
                         ("edit", "manual", "pending", "Test Tester <tester@portal.test>"))
        self.assertIn("+      replicas: {range: integer}", p["evidence"]["text_diff"])
        self.assertIn("defects", p["evidence"])
        self.assertEqual(p["diff"]["base"], edit.ontology_version(self.tmp))
        self.assertEqual((self.tmp / "ontology" / "ontology.yaml").read_text(encoding="utf-8"), before)
        self.assertEqual(git(self.tmp, "log", "-1", "--format=%an <%ae>"), "Test Tester <tester@portal.test>")
        self.assertEqual(self.save({"ontology.yaml": self.with_attribute()}).status_code, 422)  # same edit again

    def test_invalid_edit_creates_nothing(self):
        before = tree_hash(self.tmp)
        bad = self.ontology.replace("    from: [Workload]\n    to: [Cluster]", "    from: [Workload]\n    to: [NoSuchType]")
        r = self.save({"ontology.yaml": bad})
        self.assertEqual(r.status_code, 422)
        self.assertTrue(any("NoSuchType" in e for e in r.json()["detail"]["errors"]))
        self.assertEqual(self.save({"adapters/snyk.yaml": "x: 1"}).status_code, 422)
        self.assertEqual(self.save({"ontology.yaml": self.ontology}).status_code, 422)  # nothing changed
        self.assertEqual(self.save({"ontology.yaml": self.with_attribute()}, role="reader").status_code, 403)
        self.assertEqual(tree_hash(self.tmp), before)
        self.assertEqual(self.audit.records[-2]["result"], "refused")

    def test_same_edit_gets_the_same_id(self):
        a = edit.create_edit(self.workspace, {"ontology.yaml": self.with_attribute()}, "x", REVIEWER)
        self.assertEqual(a["id"], "edt-" + edit.short_hash(a["diff"]["base"], a["diff"]["files"]))

    def test_discovery_keeps_manual_edits(self):
        id_ = self.save({"ontology.yaml": self.with_attribute()}).json()["id"]
        discover_module.write_proposals(self.workspace, [])
        self.assertEqual(self.workspace.locate(id_)[0], "pending")

    # 6.2
    def test_trial_writes_nothing_and_the_case_runs_on_the_edited_pattern(self):
        id_ = self.save({"patterns/T1071.yaml": self.without_reach()}).json()["id"]
        r = self.client.post(f"/api/proposals/{id_}/trial", headers=self.keys.header("tester"))
        job = self.app.state.jobs.wait(r.json()["job_id"], timeout=60)
        self.assertEqual(job["state"], "ok", job)
        self.assertEqual(job["result"]["mode"], "edited_ontology")
        self.assertTrue(self.workspace.read(id_)["trial"]["active"])
        e = self.scenario["expected"]
        case = self.client.post("/api/cases", json={"title": "IP", "value": self.scenario["ip"],
                                                    "at": self.scenario["at"], "network": e["network"]},
                                headers=self.keys.header("tester")).json()["case"]
        run = self.client.post(f"/api/cases/{case['id']}/run", json={"proposal": id_},
                               headers=self.keys.header("tester")).json()
        reach = run["detail"]["hops"]["reach"]
        self.assertEqual(reach["with"], [])
        self.assertEqual(reach["left"], sorted(e["reach"]))
        self.assertEqual(run["summary"], "failed_with_proposal")
        traversal = self.client.post("/api/traversal", json={"value": self.scenario["ip"], "at": self.scenario["at"],
                                                             "network": e["network"], "proposal": id_},
                                     headers=self.keys.header("reader")).json()
        self.assertNotIn("reach", [h["id"] for h in traversal["hops"]])

    def test_approved_edit(self):
        id_ = self.save({"ontology.yaml": self.with_attribute()}).json()["id"]
        status, job = self.approve(id_)
        self.assertEqual((status, job["state"]), (202, "ok"), job)
        result = job["result"]
        self.assertEqual(result["ontology_version"], "0.3.0")
        text = (self.tmp / "ontology" / "ontology.yaml").read_text(encoding="utf-8")
        self.assertIn("replicas: {range: integer}", text)
        self.assertIn("version: 0.3.0", text)
        history = yaml.safe_load((self.tmp / "ontology" / "history.yaml").read_text(encoding="utf-8"))
        self.assertEqual((history[-1]["proposal"], history[-1]["approved_by"]),
                         (id_, "Test Approver <approver@portal.test>"))
        self.assertEqual(git(self.tmp, "log", "-1", "--format=%an <%ae>", result["commit"]),
                         "Test Approver <approver@portal.test>")
        self.assertEqual(self.workspace.locate(id_)[0], "approved")
        h = self.client.get("/api/ontology/history", headers=self.keys.header("reader")).json()
        self.assertEqual((h["version"], h["versions"][0]["commit"]), ("0.3.0", result["commit"]))

    # attack-paths 4.4
    def jewels(self, extra=""):
        return (self.tmp / "ontology" / "crown_jewels.yaml").read_text(encoding="utf-8") + extra

    LOGS = ("  - id: logs-centrais\n    name: Logs centrais\n    reason: Trilha de auditoria.\n"
            "    impact: {integrity: high}\n    designates:\n      - {name: logs-centralizados, scope: plataforma-shared}\n")

    def test_crown_jewels_file_is_editable_and_approved(self):
        files = {f["path"]: f for f in self.client.get("/api/editor/files", headers=self.keys.header("tester")).json()["files"]}
        self.assertTrue(files["crown_jewels.yaml"]["editable"])
        r = self.save({"crown_jewels.yaml": self.jewels(self.LOGS)}, summary="logs centrais como pote de ouro")
        self.assertEqual(r.status_code, 201, r.text)
        status, job = self.approve(r.json()["id"])
        self.assertEqual((status, job["state"]), (202, "ok"), job)
        self.assertIn("logs-centrais", (self.tmp / "ontology" / "crown_jewels.yaml").read_text(encoding="utf-8"))
        self.assertEqual(job["result"]["reload_crown_jewels"]["command"], "python3 -m context.load --crown-jewels")

    def test_crown_jewel_without_reason_is_refused(self):
        before = tree_hash(self.tmp / "proposals")
        r = self.save({"crown_jewels.yaml": self.jewels(self.LOGS.replace("    reason: Trilha de auditoria.\n", ""))})
        self.assertEqual(r.status_code, 422)
        self.assertTrue(any("reason" in e for e in r.json()["detail"]["errors"]), r.json())
        self.assertEqual(tree_hash(self.tmp / "proposals"), before)

    def test_stale_base_is_refused(self):
        first = self.save({"ontology.yaml": self.with_attribute()}).json()["id"]
        second = self.save({"patterns/T1071.yaml": self.without_reach()}).json()["id"]
        self.assertEqual(self.approve(first)[1]["state"], "ok")
        before = tree_hash(self.tmp)
        status, job = self.approve(second)
        self.assertEqual((job["state"], job.get("refused")), ("error", True))
        self.assertIn("make the edit again", job["error"])
        self.assertEqual(tree_hash(self.tmp), before)
        self.assertEqual(self.workspace.locate(second)[0], "pending")

    def test_edit_that_breaks_an_adapter(self):
        broken = self.ontology.replace("  PostureFinding: {is_a: Finding, description: CSPM.}\n", "")
        r = self.save({"ontology.yaml": broken})
        self.assertEqual(r.status_code, 201, r.text)
        id_ = r.json()["id"]
        self.assertTrue(any("tenable_cs" in e for e in r.json()["evidence"]["adapter_errors"]))
        before = tree_hash(self.tmp)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertIn(id_, (cli.main(["--workspace", str(self.tmp), "list"]), out.getvalue())[1])
        with contextlib.redirect_stderr(io.StringIO()) as err:
            code = cli.main(["--workspace", str(self.tmp), "approve", id_, "--reviewer", REVIEWER])
        self.assertEqual(code, 2)
        self.assertIn("tenable_cs", err.getvalue())
        self.assertEqual(tree_hash(self.tmp), before)

    def test_reject_an_edit(self):
        id_ = self.save({"ontology.yaml": self.with_attribute()}).json()["id"]
        r = decision.reject(id_, REVIEWER, "não precisamos de réplicas", self.workspace)
        self.assertTrue(r["commit"])
        self.assertEqual(self.workspace.locate(id_)[0], "rejected")


if __name__ == "__main__":
    unittest.main()
