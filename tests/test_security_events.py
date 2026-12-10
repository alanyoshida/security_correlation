"""Security events read live from the events source (openspec/changes/secops-events).

The source and the selectors run on the generated events.json; the tool, the investigation agent and the triage
need the stores with the synthetic data (skipped when they are not up).
"""
import json
import os
import unittest
from pathlib import Path
from unittest import mock

from context import events
from context.stores import Facts, Graph
from context.toolbox import Toolbox, ToolError
from ontology import validate
from tests import test_investigation as investigation
from tests import test_portal_assistants as assistants
from tests.test_portal_agent import response, tool
from tests.test_portal_graph import SCENARIO, stores_ready

ROOT = Path(__file__).resolve().parent.parent
EVENTS = ROOT / "data" / "synthetic" / "events.json"


@unittest.skipUnless(EVENTS.exists() and SCENARIO.exists(), "the synthetic scenario is not generated")
class Source(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.k = json.loads(SCENARIO.read_text(encoding="utf-8"))["events"]

    def test_udm_shape_unique_ids_and_synthetic(self):
        docs = json.loads(EVENTS.read_text(encoding="utf-8"))
        ids = [d["metadata"]["id"] for d in docs]
        self.assertEqual(len(ids), len(set(ids)))
        for d in docs:
            self.assertTrue(d["metadata"]["synthetic"])
            self.assertIn(d["metadata"]["event_type"], events.EVENT_TYPES)
            self.assertTrue({"principal", "target"} <= set(d))

    def test_selectors_match_by_id_not_by_name(self):
        """The dev api-checkout has the same name and another ID: a trap in the same window."""
        source = events.SyntheticEvents(EVENTS)
        resource = [(f, self.k["resource"]["id"]) for f in events.RESOURCE_FIELDS]
        r = source.search(resource, *self.k["window"], None, 50)
        self.assertEqual([e["id"] for e in r["events"]], self.k["resource"]["ids"])
        self.assertFalse(set(self.k["traps"]) & {e["id"] for e in r["events"]})
        only = source.search(resource, *self.k["window"], ["NETWORK_CONNECTION"], 50)
        self.assertEqual([e["type"] for e in only["events"]], ["NETWORK_CONNECTION"])
        user = [(f, self.k["identity"]["id"]) for f in events.USER_FIELDS]
        self.assertEqual([e["id"] for e in source.search(user, *self.k["window"], None, 50)["events"]],
                         self.k["identity"]["ids"])

    def test_modes(self):
        with mock.patch.dict(os.environ, {"EVENTS_SOURCE": "secops"}):
            with self.assertRaisesRegex(events.EventsUnavailable, "not configured"):
                events.source().search([], *self.k["window"])
        with mock.patch.dict(os.environ, {"EVENTS_SOURCE": "", "EVENTS_FILE": "/nowhere/events.json"}):
            with self.assertRaisesRegex(events.EventsUnavailable, "does not exist"):
                events.source()
        with mock.patch.dict(os.environ, {"EVENTS_SOURCE": "chronicle"}):
            with self.assertRaisesRegex(events.EventsUnavailable, "unknown EVENTS_SOURCE"):
                events.source()

    def test_window(self):
        with self.assertRaisesRegex(events.EventsError, "at most 7 days"):
            events.check_window("2026-11-01T00:00:00Z", "2026-11-10T00:00:00Z")
        with self.assertRaisesRegex(events.EventsError, "after start"):
            events.check_window("2026-11-20T03:00:00Z", "2026-11-20T02:00:00Z")


@unittest.skipUnless(stores_ready() and EVENTS.exists(), "stores with the synthetic data are not up")
class Tool(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        c = json.loads(SCENARIO.read_text(encoding="utf-8"))
        cls.k, cls.e = c["events"], c["expected"]

    def box(self, *seen):
        return Toolbox(Graph(), Facts(), seen=set(seen))

    def call(self, box, ids, size=50, types=None, window=None):
        start, end = window or self.k["window"]
        return box.run("search_events", {"entity_ids": ids, "start": start, "end": end, "event_types": types,
                                         "size": size})

    def test_resource_with_total_and_seen(self):
        box = self.box(self.k["resource"]["id"])
        r = self.call(box, [self.k["resource"]["id"]], size=1)
        self.assertEqual((r["source"], r["returned"], r["total"], r["omitted"]),
                         ("synthetic", 1, len(self.k["resource"]["ids"]), len(self.k["resource"]["ids"]) - 1))
        self.assertEqual(r["events"][0]["id"], self.k["resource"]["process"])
        self.assertIn("203.0.113.50", r["events"][0]["summary"])
        self.assertIn(self.k["resource"]["process"], box.seen)

    def test_credential_through_its_identity_and_address(self):
        box = self.box(self.k["identity"]["credential"], self.e["address"])
        r = self.call(box, [self.k["identity"]["credential"]])
        self.assertEqual([e["id"] for e in r["events"]], self.k["identity"]["ids"])
        new = next(e for e in r["events"] if e["id"] == self.k["identity"]["new_ip_event"])
        self.assertEqual(new["principal"]["ip"], [self.k["identity"]["new_ip"]])
        by_ip = self.call(box, [self.e["address"]])
        self.assertEqual([e["id"] for e in by_ip["events"]], self.k["resource"]["ids"])

    def test_refusals_before_the_source(self):
        box = self.box(self.k["resource"]["id"], self.e["business_unit"]["id"])
        cases = {"not returned by any tool": dict(ids=["arn:nada"]),
                 "at most 7 days": dict(ids=[self.k["resource"]["id"]],
                                        window=("2026-11-01T00:00:00Z", "2026-11-10T00:00:00Z")),
                 "unknown event type": dict(ids=[self.k["resource"]["id"]], types=["NOPE"]),
                 "size must be": dict(ids=[self.k["resource"]["id"]], size=51),
                 "has no event fields": dict(ids=[self.e["business_unit"]["id"]])}
        for message, args in cases.items():
            with self.subTest(message), mock.patch.object(events.SyntheticEvents, "search") as search:
                with self.assertRaisesRegex(ToolError, message):
                    self.call(box, **args)
                search.assert_not_called()

    def test_source_not_configured(self):
        with mock.patch.dict(os.environ, {"EVENTS_SOURCE": "secops"}):
            with self.assertRaisesRegex(ToolError, "not configured"):
                self.call(self.box(self.k["resource"]["id"]), [self.k["resource"]["id"]])


@unittest.skipUnless(stores_ready() and EVENTS.exists(), "stores with the synthetic data are not up")
class InTheInvestigation(investigation.SessionHarness):
    def test_plan_with_events_and_answer_citing_them(self):
        k = json.loads(SCENARIO.read_text(encoding="utf-8"))["events"]
        sid = self.open().json()["id"]
        resolve = tool("resolve_observable", "r1", type="NetworkAddress", value=self.c["ip"], at=self.c["at"],
                       network=self.e["network"], scope=None)
        search = lambda id_: tool("search_events", id_, entity_ids=[k["resource"]["id"]], start=k["window"][0],
                                  end=k["window"][1], event_types=None, size=10)
        out = self.say(sid, [
            response("tool_use", resolve),
            response("tool_use", search("s1")),  # refused: no plan yet
            investigation.plan("p1", types=["Workload"], relationships=[], stores=["events"], approach="search"),
            response("tool_use", search("s2")),
            response("tool_use", tool("answer", "a1", markdown="O curl chamou o C2.",
                                      cited_ids=[k["resource"]["process"]], unanswered=[]))],
            text="o que o api-checkout fez perto do alerta?")
        self.assertEqual(out["answer"]["unverified_ids"], [])
        calls = [c for c in self.fake.requests[-1]["messages"] if c["role"] == "user"]
        self.assertIn("declare_plan first", json.dumps(calls))
        self.assertIn("search_events", [t["name"] for t in self.fake.requests[0]["tools"]])


@unittest.skipUnless(stores_ready() and EVENTS.exists(), "stores with the synthetic data are not up")
class InTheTriage(unittest.TestCase):
    # The helpers of the triage endpoint tests, without inheriting their tests.
    @classmethod
    def setUpClass(cls):
        cls.c = json.loads(SCENARIO.read_text(encoding="utf-8"))
        cls.e = cls.c["expected"]

    portal, post, finished = assistants.Endpoints.portal, assistants.Endpoints.post, assistants.Endpoints.finished
    alert, investigation = assistants.Endpoints.alert, assistants.Endpoints.investigation

    def test_triage_cites_the_process(self):
        k = json.loads(SCENARIO.read_text(encoding="utf-8"))["events"]
        report = {"context": "## Atividade\ncurl para o C2", "gaps": [], "hypotheses": [
            {"technique": "T1071", "label": "C2", "confidence": "high",
             "evidence_ids": [k["resource"]["process"], self.e["resource"]], "next_pattern": "T1071",
             "reasoning": "processo chamou o destino"}]}
        search = tool("search_events", "t3", entity_ids=[self.e["resource"]], start=k["window"][0],
                      end=k["window"][1], event_types=["PROCESS_LAUNCH"], size=10)
        self.portal([*self.investigation(), response("tool_use", search),
                     response("tool_use", tool("report_triage", "t4", **report))])
        out = self.finished(self.post("/api/agent/triage", self.alert(description="saída para destino desconhecido")))
        self.assertEqual(out["status"], "complete")
        self.assertEqual(out["report"]["hypotheses"][0]["unverified_ids"], [])
        self.assertIn("activity section", self.fake.requests[0]["system"][0]["text"]
                      if isinstance(self.fake.requests[0]["system"], list) else self.fake.requests[0]["system"])


if __name__ == "__main__":
    unittest.main()
