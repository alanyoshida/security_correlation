"""Background computations: data change marks, kept results and the portal watcher
(openspec/changes/archive/2026-12-01-background-computations).

The watcher tests use in-memory stores and fake computations. The integration tests need the stores
loaded with the synthetic data; they are skipped otherwise.
"""
import json
import shutil
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from context import computations
from context.stores import Facts, Graph, StoreError
from discovery.workspace import Workspace
from portal.api.app import create_app
from portal.api.computations import Watcher
from portal.api.jobs import Jobs, MemoryJobStore
from tests.portal_support import SETTINGS, Keys, MemoryAudit

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "data" / "synthetic"
ONTOLOGY = computations.ontology_path(ROOT / "ontology")


def stores_loaded():
    try:
        return Graph().cypher("MATCH (n:Entity) RETURN count(n) AS n")[0]["n"] > 0
    except (StoreError, OSError):
        return False


def a_mark(kind="load", ontology=ONTOLOGY, version=None):
    from ontology import validate
    return {"id": computations.uuid.uuid4().hex, "kind": kind, "at": computations.now(),
            "ontology_version": version or validate.load_model().version, "ontology": ontology}


class FakeComputations:
    """Replaces the registry: each computation counts its runs and can be held or made to fail."""

    def __init__(self):
        self.calls = {"defects": 0, "discovery": 0}
        self.hold = {}
        self.fail = set()

    def make(self, name):
        def compute(graph, facts, workspace):
            self.calls[name] += 1
            if name in self.hold:
                self.hold[name].wait(5)
            if name in self.fail:
                raise RuntimeError(f"{name} failed")
            return {"run": self.calls[name]}
        return compute

    def registry(self):
        return {name: self.make(name) for name in self.calls}


class WatcherUnits(unittest.TestCase):
    def setUp(self):
        self.fake = FakeComputations()
        patcher = mock.patch.dict(computations.REGISTRY, self.fake.registry(), clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.jobs = Jobs(MemoryJobStore())
        self.results, self.marks = computations.MemoryResults(), computations.MemoryMarks()
        self.watcher = self.new_watcher()
        self.addCleanup(self.wait)  # a job left running would count in the next test's fake registry

    def new_watcher(self):
        return Watcher(self.jobs, Workspace(), lambda: None, lambda: None, self.results, self.marks, interval=0)

    def wait(self):
        for job_id in list(self.watcher.running.values()):
            self.jobs.wait(job_id, 5)

    def test_starts_when_the_mark_changes_and_not_without_change(self):
        self.marks.put(a_mark())
        self.assertEqual(sorted(self.watcher.check()), ["defects", "discovery"])
        self.wait()
        self.assertEqual(self.fake.calls, {"defects": 1, "discovery": 1})
        self.assertEqual(self.watcher.check(), [])
        status = self.watcher.status("defects")
        self.assertFalse(status["stale"])
        self.assertEqual((status["change"], status["change_kind"], status["result"]),
                         (self.marks.latest()["id"], "load", {"run": 1}))
        self.marks.put(a_mark("source"))
        self.assertTrue(self.watcher.status("defects")["stale"])
        self.assertEqual(sorted(self.watcher.check()), ["defects", "discovery"])
        self.wait()
        self.assertEqual(self.fake.calls, {"defects": 2, "discovery": 2})

    def test_ontology_version_change_is_a_change(self):
        self.marks.put(a_mark())
        self.watcher.check()
        self.wait()
        self.results.put({**self.results.get("defects"), "ontology_version": "0.0.1"})
        self.assertEqual(self.watcher.check(), ["defects"])

    def test_mark_during_the_computation(self):
        self.marks.put(a_mark())
        gate = threading.Event()
        self.fake.hold["defects"] = gate
        self.watcher.check()
        self.assertEqual(self.watcher.check(), [])  # one job per computation at a time
        self.marks.put(a_mark("trial"))
        gate.set()
        self.wait()
        status = self.watcher.status("defects")
        self.assertTrue(status["stale"])
        self.assertNotEqual(status["change"], self.marks.latest()["id"])
        self.assertIn("defects", self.watcher.check())
        self.wait()
        self.assertFalse(self.watcher.status("defects")["stale"])

    def test_mark_of_another_ontology_starts_nothing(self):
        self.marks.put(a_mark(ontology="/tmp/a-copy/ontology"))
        self.assertEqual(self.watcher.check(), [])
        self.assertTrue(self.watcher.status("defects")["other_ontology"])

    def test_restart_without_change_recomputes_nothing(self):
        self.marks.put(a_mark())
        self.watcher.check()
        self.wait()
        self.assertEqual(self.new_watcher().check(), [])
        self.assertEqual(self.fake.calls, {"defects": 1, "discovery": 1})

    def test_error_keeps_the_last_good_result_and_is_not_retried_alone(self):
        self.marks.put(a_mark())
        self.watcher.check()
        self.wait()
        self.marks.put(a_mark("source"))
        self.fake.fail.add("defects")
        self.watcher.check()
        self.wait()
        status = self.watcher.status("defects")
        self.assertEqual(status["result"], {"run": 1})
        self.assertIn("defects failed", status["error"])
        self.assertTrue(status["stale"])
        self.assertEqual(self.watcher.check(), [])  # the same failure on the same data is not looped
        self.fake.fail.clear()
        self.watcher.start("defects")  # a person can ask again
        self.wait()
        status = self.watcher.status("defects")
        self.assertEqual((status["result"], status["error"], status["stale"]), ({"run": 3}, None, False))

    def test_unknown_computation(self):
        with self.assertRaises(KeyError):
            self.watcher.start("nothing")


class MarksUnits(unittest.TestCase):
    """Who changes the data writes the mark, only when the operation held."""

    def test_discard_marks_and_a_refused_approval_does_not(self):
        from discovery import decision, trial

        class FakeGraph:
            def cypher(self, query, **params):
                return [{"n": 0}]

        class FakeFacts:
            def call(self, *args, **kwargs):
                return {"deleted": 0}

        with mock.patch.object(computations, "mark") as mark:
            trial.discard("map-0000000000", Workspace(), FakeGraph(), FakeFacts())
            self.assertEqual([c.args[1] for c in mark.call_args_list], ["discard_trial"])
            self.assertEqual(mark.call_args.kwargs["detail"], "map-0000000000")
            mark.reset_mock()
            with self.assertRaises(decision.Refusal):
                decision.approve("map-0000000000", "not a reviewer", Workspace())
            mark.assert_not_called()

    def test_failed_load_does_not_mark(self):
        from context.load import load
        with mock.patch.object(computations, "mark") as mark:
            with self.assertRaises(Exception):
                load(Path(tempfile.mkdtemp()) / "missing", graph=mock.Mock(), facts=mock.Mock())
            mark.assert_not_called()

    def test_mark_does_not_break_the_operation_when_the_store_fails(self):
        class Broken:
            def call(self, *args, **kwargs):
                raise StoreError("down")
        self.assertIsNone(computations.mark(Broken(), "load"))


@unittest.skipUnless(stores_loaded(), "stores with the synthetic data are not loaded")
class OnTheStores(unittest.TestCase):
    def test_load_writes_the_mark(self):
        from context.load import load
        from ontology import validate
        summary = load(SOURCE)
        assert summary["consistent"]
        # the split between the stores goes into the summary (storage-split-check)
        self.assertEqual(summary["storage"]["warnings"], [])
        self.assertEqual(summary["storage"]["graph"], summary["neo4j"])
        latest = computations.ElasticMarks(Facts()).latest()
        self.assertEqual((latest["kind"], latest["ontology_version"], latest["ontology"]),
                         ("load", validate.load_model().version, ONTOLOGY))

    def test_defects_result_is_the_direct_computation(self):
        from cogl.verify import verify
        from context.verify import read_graph
        from ontology import validate
        doc = computations.run("defects", Graph(), Facts(), Workspace(), computations.MemoryResults(),
                               computations.MemoryMarks())
        expected = verify(validate.load_model(), *read_graph(Graph().cypher))
        self.assertEqual(len(doc["result"]["defects"]), len(expected))
        self.assertEqual(doc["result"]["version"], validate.load_model().version)

    def test_discovery_respects_the_decisions(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            shutil.copytree(ROOT / "ontology", tmp / "ontology", ignore=shutil.ignore_patterns("__pycache__"))
            shutil.copytree(ROOT / "proposals", tmp / "proposals", ignore=shutil.ignore_patterns(".lock"))
            workspace = Workspace(tmp)
            results, marks = computations.MemoryResults(), computations.MemoryMarks()
            first = computations.run("discovery", Graph(), Facts(), workspace, results, marks)["result"]
            self.assertGreater(first["pending"], 0)
            # Putting a proposal under trial writes a "trial" mark (and its discard a "discard_trial" one).
            from discovery import trial
            mapping = next(i for i in first["proposals"] if i.startswith("map-")
                           and workspace.locate(i)[0] == "pending")
            with mock.patch.object(computations, "mark") as mark:
                try:
                    trial.prepare(mapping, workspace, Graph(), Facts())
                finally:
                    trial.discard(mapping, workspace, Graph(), Facts())
            self.assertEqual([(c.args[1], c.kwargs["detail"]) for c in mark.call_args_list],
                             [("trial", mapping), ("discard_trial", mapping)])
            rejected = first["proposals"][0]
            p = workspace.read(rejected)
            p.update(state="rejected", decision={"action": "rejected", "by": "T <t@t.test>", "reason": "x"})
            (workspace.folder("rejected") / f"{rejected}.yaml").write_text(json.dumps(p), encoding="utf-8")
            (workspace.proposals / "pending" / f"{rejected}.yaml").unlink()
            second = computations.run("discovery", Graph(), Facts(), workspace, results, marks)["result"]
            self.assertNotIn(rejected, second["proposals"])
            self.assertEqual(workspace.locate(rejected)[0], "rejected")
            self.assertEqual(second["pending"], first["pending"] - 1)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


@unittest.skipUnless(stores_loaded(), "stores with the synthetic data are not loaded")
class Endpoints(unittest.TestCase):
    def setUp(self):
        self.keys = Keys()
        self.jobs = Jobs(MemoryJobStore())
        self.results, self.marks = computations.MemoryResults(), computations.MemoryMarks()
        self.marks.put(a_mark())
        self.app = create_app(settings=SETTINGS, keys=self.keys, audit=MemoryAudit(), jobs=self.jobs)
        self.app.state.computations = Watcher(self.jobs, Workspace(), Graph, Facts, self.results, self.marks,
                                              interval=0)
        self.client = TestClient(self.app)

    def get(self, path, role="reader"):
        return self.client.get(path, headers=self.keys.header(role))

    def test_defects_from_the_kept_result(self):
        first = self.get("/api/ontology/defects").json()
        self.assertTrue(first["computed"]["pending"])
        self.assertEqual((first["defects"], first["nodes"]), ([], 0))
        self.jobs.wait(first["computed"]["running"], 60)
        second = self.get("/api/ontology/defects").json()
        self.assertFalse(second["computed"]["pending"] or second["computed"]["stale"])
        self.assertGreater(second["nodes"], 0)
        self.assertEqual((second["computed"]["change"], second["computed"]["change_kind"]),
                         (self.marks.latest()["id"], "load"))
        with mock.patch("context.verify.read_graph", side_effect=AssertionError("the graph was read")):
            third = self.get("/api/ontology/defects").json()
        self.assertEqual(third["nodes"], second["nodes"])
        self.marks.put(a_mark("trial"))
        self.assertTrue(self.get("/api/ontology/defects").json()["computed"]["stale"])

    def test_who_may_start_a_computation(self):
        self.assertEqual(self.client.post("/api/computations/defects", headers=self.keys.header("reader")).status_code,
                         403)
        self.assertEqual(self.client.post("/api/computations/nothing", headers=self.keys.header("tester")).status_code,
                         404)
        r = self.client.post("/api/computations/defects", headers=self.keys.header("tester"))
        self.assertEqual(r.status_code, 202)
        self.assertEqual(self.jobs.wait(r.json()["job_id"], 60)["state"], "ok")
        listed = {c["name"]: c for c in self.get("/api/computations").json()["computations"]}
        self.assertEqual(set(listed), {"defects", "discovery"})
        self.assertFalse(listed["defects"]["stale"])
        self.assertTrue(listed["discovery"]["pending"])
        self.assertNotIn("result", listed["defects"])


if __name__ == "__main__":
    unittest.main()
