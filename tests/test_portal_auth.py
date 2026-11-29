"""Access to the portal API (spec portal-access): token, roles, audit of refusals, author from the token."""
import unittest

from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import Depends
from fastapi.testclient import TestClient
from pydantic import BaseModel

from portal.api.app import create_app
from portal.api.auth import Person, require
from tests.portal_support import SETTINGS, Keys, MemoryAudit


class Decision(BaseModel):
    """A request body like those of the decision endpoints: no author field."""
    summary: str


def app_with_routes(keys, audit):
    app = create_app(settings=SETTINGS, keys=keys, audit=audit)

    @app.get("/api/test/read")
    def read(person: Person = Depends(require("reader"))):
        return {"role": person.role}

    @app.post("/api/test/trial/{proposal_id}")
    def trial(proposal_id: str, person: Person = Depends(require("tester"))):
        return {"proposal": proposal_id}

    @app.post("/api/test/approve/{proposal_id}")
    def approve(proposal_id: str, body: Decision, person: Person = Depends(require("approver"))):
        return {"proposal": proposal_id, "author": person.author, "summary": body.summary}

    return app


class Tokens(unittest.TestCase):
    def setUp(self):
        self.keys, self.audit = Keys(), MemoryAudit()
        self.client = TestClient(app_with_routes(self.keys, self.audit))

    def status(self, headers=None, path="/api/test/read"):
        return self.client.get(path, headers=headers or {}).status_code

    def test_health_needs_no_token(self):
        self.assertEqual(self.client.get("/api/health").json(), {"status": "ok"})

    def test_missing_token_is_401(self):
        r = self.client.get("/api/test/read")
        self.assertEqual(r.status_code, 401)
        self.assertEqual(r.headers["www-authenticate"], "Bearer")

    def test_not_bearer_is_401(self):
        self.assertEqual(self.status({"Authorization": "Basic abc"}), 401)

    def test_expired_token_is_401(self):
        self.assertEqual(self.status(self.keys.header("reader", expires_in=-120)), 401)

    def test_other_issuer_is_401(self):
        self.assertEqual(self.status(self.keys.header("reader", issuer="http://other.test/realms/x")), 401)

    def test_other_audience_is_401(self):
        self.assertEqual(self.status(self.keys.header("reader", audience="account")), 401)

    def test_bad_signature_is_401(self):
        other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.assertEqual(self.status(self.keys.header("reader", key=other)), 401)

    def test_garbage_token_is_401(self):
        self.assertEqual(self.status({"Authorization": "Bearer not.a.token"}), 401)

    def test_valid_token(self):
        self.assertEqual(self.status(self.keys.header("reader")), 200)
        me = self.client.get("/api/me", headers=self.keys.header("tester")).json()
        self.assertEqual(me, {"username": "tester", "name": "Test Tester", "email": "tester@portal.test",
                              "role": "tester", "roles": ["tester"]})


class Roles(unittest.TestCase):
    def setUp(self):
        self.keys, self.audit = Keys(), MemoryAudit()
        self.client = TestClient(app_with_routes(self.keys, self.audit))

    def post(self, path, role, json=None):
        headers = self.keys.header(role) if role else {}
        return self.client.post(path, headers=headers, json=json)

    def test_roles_are_cumulative(self):
        for role in ("reader", "tester", "approver"):
            self.assertEqual(self.client.get("/api/test/read", headers=self.keys.header(role)).status_code, 200)
        self.assertEqual(self.post("/api/test/trial/map-1", "approver").status_code, 200)

    def test_no_portal_role_is_403(self):
        self.assertEqual(self.client.get("/api/test/read", headers=self.keys.header(None)).status_code, 403)

    def test_reader_cannot_trial(self):
        self.assertEqual(self.post("/api/test/trial/map-1", "reader").status_code, 403)

    def test_tester_cannot_approve(self):
        self.assertEqual(self.post("/api/test/approve/map-1", "tester", {"summary": "x"}).status_code, 403)

    def test_refusals_are_audited(self):
        self.post("/api/test/trial/map-1", "reader")
        self.post("/api/test/trial/map-2", None)
        forbidden, missing = self.audit.records
        self.assertEqual((forbidden["person"], forbidden["role"], forbidden["action"], forbidden["target"],
                          forbidden["result"]), ("reader", "reader", "trial", "map-1", "refused"))
        self.assertIn("tester", forbidden["detail"])
        self.assertNotIn("person", missing)
        self.assertEqual((missing["action"], missing["target"], missing["result"]), ("trial", "map-2", "refused"))


class Author(unittest.TestCase):
    def setUp(self):
        self.keys, self.audit = Keys(), MemoryAudit()
        self.client = TestClient(app_with_routes(self.keys, self.audit))

    def test_author_comes_from_the_token(self):
        body = {"summary": "ok", "author": "Mallory <mallory@evil.test>", "reviewer": "Mallory <m@evil.test>"}
        r = self.client.post("/api/test/approve/map-1", headers=self.keys.header("approver"), json=body)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["author"], "Test Approver <approver@portal.test>")

    def test_token_without_email_cannot_decide(self):
        r = self.client.post("/api/test/approve/map-1", headers=self.keys.header("approver", email=None),
                             json={"summary": "ok"})
        self.assertEqual(r.status_code, 403)


if __name__ == "__main__":
    unittest.main()
