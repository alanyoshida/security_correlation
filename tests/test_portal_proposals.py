"""Proposal review through the portal API (spec proposal-review; tasks 4.1 to 4.4).

Review and refusals run on a copy of the project (ontology/ and proposals/ in a
temporary git repository) and need no store. The trial, approval and rejection
cycle runs on the evaluation copy against the local stores, like
tests/test_discovery_integration.CycleOnCopy, and restores the normal load at the end.
"""
import hashlib
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml
from fastapi.testclient import TestClient

from context.load import load
from discovery import proposals as discovery_proposals
from discovery.discover import discover
from discovery.evaluate import prepare_copy
from discovery.workspace import Workspace
from portal.api.app import create_app
from portal.api.jobs import Jobs, MemoryJobStore
from portal.api.results import MemoryResults, ontology_version
from discovery import decision
from tests.portal_support import SETTINGS, Keys, MemoryAudit
from tests.test_discovery_integration import SOURCE_DIR, connect_stores

ROOT = Path(__file__).resolve().parent.parent
ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t.test", "GIT_COMMITTER_NAME": "t",
       "GIT_COMMITTER_EMAIL": "t@t.test", "PATH": "/usr/bin:/bin:/usr/local/bin"}


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, text=True,
                          env={**ENV, "HOME": str(root)}).stdout.strip()


def tree_hash(root):
    h = hashlib.sha1()
    for path in sorted(Path(root).rglob("*")):
        if path.is_file() and ".git" not in path.parts:
            h.update(str(path.relative_to(root)).encode())
            h.update(path.read_bytes())
    return h.hexdigest()


def portal(workspace, results=None):
    keys, audit = Keys(), MemoryAudit()
    app = create_app(settings=SETTINGS, keys=keys, audit=audit, workspace=workspace,
                     results=results or MemoryResults(),
                     jobs=Jobs(MemoryJobStore(), refusals=(decision.Refusal, ValueError)))
    return app, TestClient(app), keys, audit


def write_case(workspace, case_id):
    path = Path(workspace.root) / "cases" / f"{case_id}.yaml"
    path.parent.mkdir(exist_ok=True)
    path.write_text(yaml.safe_dump({"id": case_id, "title": "x", "pattern": "T1071", "observable": "10.20.3.17",
                                    "expected": {"hops": {}, "facts": {}}}), encoding="utf-8")


class Review(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        shutil.copytree(ROOT / "ontology", self.tmp / "ontology", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(ROOT / "proposals", self.tmp / "proposals")
        bad = yaml.safe_load((self.tmp / "proposals" / "pending" / "map-70d5887864.yaml").read_text())
        bad.update(id="map-0000000000", state="invalid", errors=["type NoSuchType is not in the ontology"])
        (self.tmp / "proposals" / "invalid").mkdir()
        (self.tmp / "proposals" / "invalid" / "map-0000000000.yaml").write_text(yaml.safe_dump(bad))
        git(self.tmp, "init", "-q")
        git(self.tmp, "add", "-A")
        git(self.tmp, "commit", "-qm", "copy")
        self.workspace = Workspace(self.tmp)
        self.results = MemoryResults()
        self.app, self.client, self.keys, self.audit = portal(self.workspace, self.results)
        self.pending = sorted(self.workspace.all_in("pending"), key=discovery_proposals.sort_key)
        self.mapping = next(p for p in self.pending if p["kind"] == "mapping" and not p.get("depends_on"))
        self.relationship = next(p for p in self.pending if p["kind"] == "new_relationship")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def get(self, path, role="reader", **params):
        return self.client.get(path, params=params, headers=self.keys.header(role))

    def approve(self, id_, role="approver", **body):
        return self.client.post(f"/api/proposals/{id_}/approve", json=body, headers=self.keys.header(role))

    # 4.1
    def test_list_in_library_order(self):
        r = self.get("/api/proposals").json()
        self.assertEqual([p["id"] for p in r["proposals"]], [p["id"] for p in self.pending])
        self.assertEqual(r["counts"]["invalid"], 1)
        first = r["proposals"][0]
        self.assertEqual(set(first), {"id", "kind", "source", "state", "summary", "types", "relationship", "rate",
                                      "support", "impact", "under_trial", "depends_on", "errors"})

    def test_filters(self):
        maps = self.get("/api/proposals", kind="mapping").json()["proposals"]
        self.assertTrue(maps)
        self.assertEqual({p["kind"] for p in maps}, {"mapping"})
        source = self.pending[0]["source"]
        self.assertEqual({p["source"] for p in self.get("/api/proposals", source=source).json()["proposals"]},
                         {source})
        self.assertEqual(self.get("/api/proposals", trial="active").json()["proposals"], [])
        self.assertEqual(self.get("/api/proposals", state="nonsense").status_code, 422)

    def test_invalid_proposal_shows_the_validator_error(self):
        r = self.get("/api/proposals/map-0000000000").json()
        self.assertEqual(r["errors"], ["type NoSuchType is not in the ontology"])
        self.assertFalse(r["actions"]["trial"])
        self.assertFalse(r["actions"]["approve"])
        listed = self.get("/api/proposals", state="invalid").json()["proposals"]
        self.assertEqual(listed[0]["errors"], ["type NoSuchType is not in the ontology"])

    def test_detail(self):
        r = self.get(f"/api/proposals/{self.relationship['id']}").json()
        self.assertEqual(r["proposal"]["diff"], self.relationship["diff"])
        self.assertEqual([d["id"] for d in r["dependencies"]], self.relationship["depends_on"])
        self.assertEqual(r["actions"]["blocked_by"], self.relationship["depends_on"])
        self.assertTrue(r["actions"]["needs_relationship_name"])
        self.assertEqual(self.get("/api/proposals/map-9999999999").status_code, 404)

    # 4.3 refusals: each one changes nothing
    def assert_refused(self, response, status, words):
        self.assertEqual(response.status_code, status, response.text)
        self.assertIn(words, response.json()["detail"])
        self.assertEqual(self.audit.records[-1]["result"], "refused")

    def test_approval_refusals_change_nothing(self):
        before = tree_hash(self.tmp)
        self.assertEqual(self.approve(self.mapping["id"], role="tester").status_code, 403)
        self.assert_refused(self.approve("map-0000000000"), 409, "not pending")
        self.assert_refused(self.approve(self.relationship["id"], relationship_name="USES_X"), 409, "depends on")
        free_rel = dict(self.relationship, depends_on=[])
        path = self.tmp / "proposals" / "pending" / f"{self.relationship['id']}.yaml"
        path.write_text(yaml.safe_dump(free_rel))
        before = tree_hash(self.tmp)
        self.assert_refused(self.approve(self.relationship["id"]), 422, "final name")
        self.assert_refused(self.approve(self.relationship["id"], relationship_name="bad name"), 422, "upper case")
        write_case(self.workspace, "ip-scenario")
        before = tree_hash(self.tmp)
        self.assert_refused(self.approve(self.mapping["id"]), 409, "run the test cases")
        version = ontology_version(self.tmp)
        self.results.save({"kind": "case", "case": "ip-scenario", "proposal": self.mapping["id"],
                           "ontology_version": "an-older-version", "passed": True})
        self.assert_refused(self.approve(self.mapping["id"]), 409, "run the test cases")
        self.results.save({"kind": "case", "case": "ip-scenario", "proposal": self.mapping["id"],
                           "ontology_version": version, "passed": False})
        self.assert_refused(self.approve(self.mapping["id"]), 409, "needs a justification")
        self.assert_refused(self.approve(self.mapping["id"], justification="   "), 409, "needs a justification")
        self.assertEqual(tree_hash(self.tmp), before)
        self.assertEqual(self.workspace.locate(self.mapping["id"])[0], "pending")

    def test_reject_needs_a_reason(self):
        before = tree_hash(self.tmp)
        r = self.client.post(f"/api/proposals/{self.mapping['id']}/reject", json={"reason": " "},
                             headers=self.keys.header("approver"))
        self.assert_refused(r, 422, "reason")
        self.assertEqual(self.client.post(f"/api/proposals/{self.mapping['id']}/reject", json={"reason": "x"},
                                          headers=self.keys.header("tester")).status_code, 403)
        self.assertEqual(tree_hash(self.tmp), before)

    def test_trial_needs_tester(self):
        r = self.client.post(f"/api/proposals/{self.mapping['id']}/trial", headers=self.keys.header("reader"))
        self.assertEqual(r.status_code, 403)

    def test_unknown_job(self):
        self.assertEqual(self.get("/api/jobs/nope").status_code, 404)


class Interrupted(unittest.TestCase):
    def test_running_jobs_become_interrupted_on_restart(self):
        store = MemoryJobStore()
        store.put({"id": "j1", "action": "approve", "target": "x", "person": "a", "state": "running",
                   "started": "2026-11-29T00:00:00Z"})
        Jobs(store)
        self.assertEqual(store.get("j1")["state"], "interrupted")


class Cycle(unittest.TestCase):
    """Trial, approval and rejection through the API, on the evaluation copy (reloads the stores)."""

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
        self.results = MemoryResults()
        self.app, self.client, self.keys, self.audit = portal(self.workspace, self.results)

    def tearDown(self):
        self.tmp.cleanup()

    def find(self, source, kind):
        return next(p for p in self.generated if p["source"] == source and p["kind"] == kind)

    def run_job(self, response):
        self.assertEqual(response.status_code, 202, response.text)
        self.assertEqual(response.json()["state"], "running")
        job_id = response.json()["job_id"]
        self.app.state.jobs.wait(job_id, timeout=120)
        return self.client.get(f"/api/jobs/{job_id}", headers=self.keys.header("reader")).json()

    def test_trial_then_approve(self):
        inv = self.find("compute_inventory", "new_relationship")
        job = self.run_job(self.client.post(f"/api/proposals/{inv['id']}/trial",
                                            json={"relationship_name": "USES_IDENTITY"},
                                            headers=self.keys.header("tester")))
        self.assertEqual(job["state"], "ok", job)
        self.assertGreater(job["result"]["edges"], 0)
        listed = self.client.get("/api/proposals", params={"trial": "active"}, headers=self.keys.header("reader"))
        self.assertIn(inv["id"], [p["id"] for p in listed.json()["proposals"]])

        write_case(self.workspace, "ip-scenario")
        self.results.save({"kind": "case", "case": "ip-scenario", "proposal": inv["id"],
                           "ontology_version": ontology_version(self.workspace.root), "passed": True})
        job = self.run_job(self.client.post(f"/api/proposals/{inv['id']}/approve",
                                            json={"relationship_name": "USES_IDENTITY",
                                                  "reviewer": "Mallory <m@evil.test>"},
                                            headers=self.keys.header("approver")))
        self.assertEqual(job["state"], "ok", job)
        commit = job["result"]["commit"]
        self.assertTrue(commit)
        self.assertNotIn("error", job["result"]["reprocessing"])
        author = git(self.workspace.root, "log", "-1", "--format=%an <%ae>", commit)
        self.assertEqual(author, "Test Approver <approver@portal.test>")
        self.assertEqual(self.workspace.locate(inv["id"])[0], "approved")
        record = next(r for r in reversed(self.audit.records) if r["action"] == "approve")
        self.assertEqual((record["result"], record["commit"], record["person"]), ("ok", commit, "approver"))

    def test_reject_removes_the_trial(self):
        rule = self.find("tenable_cs", "rule")
        job = self.run_job(self.client.post(f"/api/proposals/{rule['id']}/trial", headers=self.keys.header("tester")))
        self.assertEqual(job["state"], "ok", job)
        r = self.client.post(f"/api/proposals/{rule['id']}/reject", json={"reason": "a conta já vem do inventário"},
                             headers=self.keys.header("approver"))
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(r.json()["commit"])
        n = self.graph.cypher("MATCH ()-[r {proposal: $p}]->() RETURN count(r) AS n", p=rule["id"])[0]["n"]
        self.assertEqual(n, 0)
        self.assertEqual(self.workspace.locate(rule["id"])[0], "rejected")


if __name__ == "__main__":
    unittest.main()
