"""Audit of the portal in Elasticsearch (spec portal-access, "Registro de auditoria").

Writes to a separate test index, removed at the end, so the real portal-audit index
is never touched. Skipped when Elasticsearch is not up.
"""
import unittest
import uuid

from fastapi import Depends, Request
from fastapi.testclient import TestClient

from context.stores import Facts, StoreError
from portal.api.app import create_app
from portal.api.audit import Audit, summarise
from portal.api.auth import Person, require
from tests.portal_support import SETTINGS, Keys


def elasticsearch_up():
    try:
        Facts().call("GET", "_cluster/health")
        return True
    except StoreError:
        return False


class Summary(unittest.TestCase):
    def test_long_values_are_cut(self):
        out = summarise({"short": "abc", "text": "x" * 2000, "list": [1, 2]})
        self.assertEqual(out["short"], "abc")
        self.assertEqual(out["list"], "[1, 2]")
        self.assertTrue(out["text"].endswith("(2000 chars)"))
        self.assertLess(len(out["text"]), 600)

    def test_result_must_be_known(self):
        with self.assertRaises(ValueError):
            Audit(facts=object()).write({"result": "maybe"})


@unittest.skipUnless(elasticsearch_up(), "elasticsearch is not up")
class Records(unittest.TestCase):
    def setUp(self):
        self.facts = Facts()
        self.index = f"portal-audit-test-{uuid.uuid4().hex[:8]}"
        self.audit = Audit(self.facts, index=self.index)
        self.keys = Keys()
        app = create_app(settings=SETTINGS, keys=self.keys, audit=self.audit)

        @app.post("/api/test/approve/{proposal_id}")
        def approve(proposal_id: str, request: Request, person: Person = Depends(require("approver"))):
            request.app.state.audit.record(request, person, "ok", action="approve", params={"justification": "j"},
                                           commit="abc123")
            return {"ok": True}

        self.client = TestClient(app)

    def tearDown(self):
        self.facts.call("DELETE", f"{self.index}?ignore_unavailable=true")

    def test_accepted_and_refused_actions_are_recorded(self):
        self.assertEqual(self.client.post("/api/test/approve/rel-1", headers=self.keys.header("tester")).status_code,
                         403)
        self.assertEqual(self.client.post("/api/test/approve/rel-1",
                                          headers=self.keys.header("approver")).status_code, 200)
        refused = self.audit.search(result="refused")
        accepted = self.audit.search(result="ok")
        self.assertEqual(len(refused), 1)
        self.assertEqual((refused[0]["person"], refused[0]["role"], refused[0]["action"], refused[0]["target"]),
                         ("tester", "tester", "approve", "rel-1"))
        self.assertEqual(len(accepted), 1)
        a = accepted[0]
        self.assertEqual((a["person"], a["action"], a["target"], a["commit"], a["params"]),
                         ("approver", "approve", "rel-1", "abc123", {"justification": "j"}))
        self.assertIn("at", a)

    def test_index_rejects_unknown_fields(self):
        self.audit.write({"result": "ok", "action": "x"})
        with self.assertRaises(StoreError):
            self.audit.write({"result": "ok", "action": "x", "surprise": 1})


if __name__ == "__main__":
    unittest.main()
