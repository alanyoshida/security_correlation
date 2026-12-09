"""Observed data accesses next to the permission (spec observed-access; tasks 2.1 to 2.5).

Need the stores with the synthetic data (python3 -m synthetic.generate && python3 -m context.load);
skipped otherwise. The scenario: at 03:12 of the alert day, in the one-day window of the card receipts
bucket, api-checkout-role read 40 objects and worker-conciliacao-role deleted 60 (both with ACCESSES),
api-antifraude-role read one (no ACCESSES on the bucket) and an unknown role read one (no actor).
"""
import json
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from context.stores import Graph
from portal.api.app import create_app
from tests.portal_support import SETTINGS, Keys, MemoryAudit
from tests.test_portal_graph import stores_ready

ROOT = Path(__file__).resolve().parent.parent
SCENARIO = ROOT / "data" / "synthetic" / "scenario.json"
AT = "2026-11-20T03:12:00Z"
ACCOUNT = "arn:aws:iam::222222222201"
ROLE = lambda name: f"{ACCOUNT}:role/{name}"
BUCKET = "arn:aws:s3:::comprovantes-pagamentos"


@unittest.skipUnless(stores_ready(), "stores with the synthetic data are not up")
class ObservedAccess(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.e = json.loads(SCENARIO.read_text(encoding="utf-8"))["expected"]
        cls.keys, cls.audit = Keys(), MemoryAudit()
        cls.app = create_app(settings=SETTINGS, keys=cls.keys, audit=cls.audit)
        cls.client = TestClient(cls.app)
        cls.graph = Graph()
        cls.db = cls.graph.cypher("MATCH (n:Database {name: 'db-pagamentos'}) RETURN n.id AS id")[0]["id"]

    @classmethod
    def tearDownClass(cls):
        cls.app.state.neo4j.close()

    def get(self, role="reader", headers=True, **params):
        return self.client.get("/api/entities/observed-access", params=params,
                               headers=self.keys.header(role) if headers else {})

    def pairs(self, r):
        return {e["from"]: e for e in r["edges"]}

    # 2.1
    def test_refusals(self):
        self.assertEqual(self.get(headers=False, id=BUCKET).status_code, 401)
        self.assertEqual(self.get(id="arn:aws:s3:::nao-existe").status_code, 404)
        r = self.get(id=self.e["resource"], at=AT)  # a workload
        self.assertEqual(r.status_code, 422)
        self.assertIn("data stores", r.json()["detail"])
        r = self.get(id=BUCKET, at=AT, window="P90D")
        self.assertEqual(r.status_code, 422)
        self.assertIn("P30D", r.json()["detail"])

    # 2.2 and 2.3
    def test_bucket_in_the_night_of_the_alert(self):
        r = self.get(id=BUCKET, at=AT).json()
        self.assertEqual(r["window"], {"start": "2026-11-19T03:12:00Z", "end": AT, "size": "P1D", "at_given": True})
        pairs = self.pairs(r)
        self.assertEqual(set(pairs), {ROLE("api-checkout-role"), ROLE("worker-conciliacao-role"), ROLE("api-antifraude-role")})
        checkout = pairs[ROLE("api-checkout-role")]
        # The read at 03:30, after the end of the window, is left out.
        self.assertEqual((checkout["count"], checkout["operations"]), (40, {"read": 40}))
        self.assertLessEqual(checkout["last"], AT)
        self.assertEqual(checkout["sources"], ["cloudtrail_data"])
        worker = pairs[ROLE("worker-conciliacao-role")]
        self.assertEqual((worker["count"], worker["operations"]), (60, {"delete": 60}))
        self.assertLess(worker["first"], worker["last"])
        self.assertEqual((r["total_pairs"], r["shown"], r["total_accesses"], r["without_actor"]), (3, 3, 102, 1))
        # Most recent first, by the last access: the deletions go on until 03:11:53, after the read of
        # api-antifraude-role at 03:11:00, and the reads of api-checkout-role end before that.
        self.assertEqual([e["from"] for e in r["edges"]],
                         [ROLE("worker-conciliacao-role"), ROLE("api-antifraude-role"), ROLE("api-checkout-role")])
        self.assertTrue(all(e["relationship"] == "ACCESSED" and e["observed"] for e in r["edges"]))

    # cloudtrail-denied-calls: the two denied reads of api-antifraude-role are attempts, not accesses.
    def test_denied_attempts_come_apart(self):
        r = self.get(id=BUCKET, at=AT).json()
        antifraude = self.pairs(r)[ROLE("api-antifraude-role")]
        self.assertEqual((antifraude["count"], antifraude["errors"]), (1, {}))
        self.assertEqual(r["total_accesses"], 102)
        denied = r["denied"]
        self.assertEqual((denied["total"], denied["total_pairs"], denied["shown"]), (2, 1, 1))
        pair = denied["pairs"][0]
        self.assertEqual((pair["from"], pair["to"], pair["count"], pair["errors"], pair["operations"]),
                         (ROLE("api-antifraude-role"), BUCKET, 2, {"AccessDenied": 2}, {"read": 2}))
        self.assertEqual((pair["first"], pair["last"]), ("2026-11-20T03:10:00.000Z", "2026-11-20T03:10:20.000Z"))

    def test_no_denied_attempts(self):
        r = self.get(id=ROLE("worker-conciliacao-role"), at=AT).json()
        self.assertEqual(r["denied"], {"total": 0, "total_pairs": 0, "shown": 0, "pairs": []})

    def test_cut_and_total(self):
        r = self.get(id=BUCKET, at=AT, limit=1).json()
        self.assertEqual((r["shown"], r["total_pairs"], r["limit"]), (1, 3, 1))
        self.assertEqual(r["summary"]["permitted"] + r["summary"]["not_permitted"], 3)

    def test_without_instant_the_window_ends_at_the_latest_access(self):
        r = self.get(id=BUCKET).json()
        self.assertEqual(r["window"]["end"], "2026-11-20T03:30:00Z")
        self.assertFalse(r["window"]["at_given"])
        self.assertEqual(self.pairs(r)[ROLE("api-checkout-role")]["count"], 41)

    # 2.4
    def test_marked_against_the_permission(self):
        r = self.get(id=BUCKET, at=AT).json()
        pairs = self.pairs(r)
        self.assertEqual(pairs[ROLE("api-antifraude-role")]["permission"], "not_permitted")
        self.assertIsNone(pairs[ROLE("api-antifraude-role")]["level"])
        self.assertEqual((pairs[ROLE("api-checkout-role")]["permission"], pairs[ROLE("api-checkout-role")]["level"]),
                         ("permitted", "read"))
        self.assertEqual((pairs[ROLE("worker-conciliacao-role")]["permission"], pairs[ROLE("worker-conciliacao-role")]["level"]),
                         ("permitted", "write"))
        unused = {u["from"] for u in r["unused"]}
        self.assertIn(f"{ACCOUNT}:user/ana.exemplo", unused)
        self.assertIn(ROLE("notifica-pagamento-role"), unused)
        self.assertNotIn(ROLE("api-checkout-role"), unused)
        self.assertEqual(r["summary"], {"permitted": 2, "not_permitted": 1, "unused": len(r["unused"])})
        names = {n["id"]: n for n in r["nodes"]}
        self.assertEqual(names[ROLE("api-antifraude-role")]["name"], "api-antifraude-role")
        self.assertFalse(any(n.get("unknown") for n in r["nodes"]))

    def test_longer_window_changes_the_marking(self):
        r = self.get(id=BUCKET, at=AT, window="P7D").json()
        notifica = self.pairs(r)[ROLE("notifica-pagamento-role")]
        self.assertEqual((notifica["permission"], notifica["count"]), ("permitted", 10))
        self.assertNotIn(ROLE("notifica-pagamento-role"), {u["from"] for u in r["unused"]})

    # 2.5
    def test_what_the_identity_did_and_nothing_written(self):
        count = lambda: self.graph.cypher("MATCH (n) OPTIONAL MATCH (n)-[r]->() RETURN count(DISTINCT n) AS n, count(r) AS r")[0]
        before = count()
        r = self.get(id=ROLE("worker-conciliacao-role"), at=AT).json()
        self.assertEqual(r["side"], "actor")
        self.assertEqual({e["from"] for e in r["edges"]}, {ROLE("worker-conciliacao-role")})
        targets = {e["to"]: e for e in r["edges"]}
        self.assertEqual(set(targets), {BUCKET, self.db})
        self.assertEqual(targets[self.db]["operations"], {"delete": 3})
        self.assertEqual(targets[self.db]["sources"], ["db_audit"])
        self.assertTrue(all(e["permission"] == "permitted" for e in r["edges"]))
        self.assertEqual(count(), before)


if __name__ == "__main__":
    unittest.main()
