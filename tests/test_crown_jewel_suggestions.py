"""Crown jewel suggestions (openspec/changes/archive/2026-12-09-crown-jewel-suggestions).

The signal tests run on rows in memory; the others on the loaded synthetic scenario, and the edit
tests on a copy of the project in a temporary git repository, as tests/test_portal_edits.py.
"""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from context import crown_jewel_suggestions as s
from context.stores import Facts, Graph, StoreError

ROOT = Path(__file__).resolve().parent.parent
SOURCE_DIR = ROOT / "data" / "synthetic"
AT = "2026-11-20T03:12:00Z"
LOGISTICS = "arn:aws:s3:::etiquetas-logistica"


def stores_up():
    try:
        return Facts().call("GET", "risks/_count")["count"] > 0 and (SOURCE_DIR / "scenario.json").exists()
    except (StoreError, KeyError):
        return False


def row(**extra):
    return {"id": "x", "name": "x", "type": "Bucket", "scope": "s", "classification": None, "units": [],
            "writers": [], **extra}


class Signals(unittest.TestCase):
    def setUp(self):
        self.cfg = s.config()

    def kinds(self, r, risks=None, observed=None):
        return [x["kind"] for x in s.signals_of(r, self.cfg, risks or {}, observed or {})]

    def test_each_signal(self):
        self.assertEqual(self.kinds(row(classification="pii")), ["classification"])
        self.assertEqual(self.kinds(row(classification="public")), [])
        risk = {"bu:a": [{"id": "R1", "title": "t", "severity": "high"}]}
        self.assertEqual(self.kinds(row(units=[{"id": "bu:a", "name": "A"}]), risks=risk), ["business_risk"])
        self.assertEqual(self.kinds(row(writers=["a"])), [])
        self.assertEqual(self.kinds(row(writers=["a", "b"])), ["writers"])
        seen = {"x": {"identities": 2, "denied": 0, "window_days": 30}}
        self.assertEqual(self.kinds(row(), observed=seen), [])
        seen["x"]["denied"] = 1
        self.assertEqual(self.kinds(row(), observed=seen), ["observed_use"])
        self.assertEqual(self.kinds(row(name="Folha-Pagamentos")), ["name"])  # case and plural
        self.assertEqual(self.kinds(row(name="cartão-dados")), ["name"])  # accent

    def test_draft_is_a_declaration_to_complete(self):
        text = s.draft({"id": LOGISTICS, "name": "etiquetas-logistica"})
        self.assertIn("id: etiquetas-logistica", text)
        self.assertIn(f'- {{id: "{LOGISTICS}"}}', text)

    def test_wrong_configuration(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d, "c.yaml")
            path.write_text(s.CONFIG_FILE.read_text().replace("min_writers: 2", "min_writers: dois"))
            with self.assertRaisesRegex(s.ConfigError, "min_writers"):
                s.config(path)
            path.write_text(s.CONFIG_FILE.read_text() + "\nweights: {}\n")
            with self.assertRaisesRegex(s.ConfigError, "unknown key weights"):
                s.config(path)


@unittest.skipUnless(stores_up(), "stores with the synthetic data are not up")
class Scenario(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = json.loads((SOURCE_DIR / "scenario.json").read_text(encoding="utf-8"))
        cls.result = s.suggest(Graph(), Facts(), at=AT)

    def test_matches_the_answer_key(self):
        got = [{"id": c["id"], "name": c["name"], "signals": [x["kind"] for x in c["signals"]]}
               for c in self.result["candidates"]]
        self.assertEqual(got, self.c["crown_jewel_suggestions"])
        self.assertEqual(self.result["total"], 5)

    def test_classification_and_risk_evidence(self):
        logistics = next(c for c in self.result["candidates"] if c["id"] == LOGISTICS)
        signals = {x["kind"]: x["evidence"] for x in logistics["signals"]}
        self.assertEqual(signals["classification"], {"data_classification": "pii"})
        self.assertEqual(signals["business_risk"]["business_units"], ["Logística"])
        self.assertEqual([r["title"] for r in signals["business_risk"]["risks"]], ["Vazamento de endereços de clientes"])

    def test_declared_stores_stay_out(self):
        names = {c["name"] for c in self.result["candidates"]}
        self.assertFalse(names & {"db-pagamentos", "comprovantes-pagamentos"})

    def test_cut_with_total(self):
        r = s.suggest(Graph(), Facts(), at=AT, limit=2)
        self.assertEqual((r["shown"], r["total"], len(r["candidates"])), (2, 5, 2))
        self.assertEqual([c["name"] for c in r["candidates"]], ["db-pagamentos-dev", "db-rotas"])


@unittest.skipUnless(stores_up(), "stores with the synthetic data are not up")
class Portal(unittest.TestCase):
    def setUp(self):
        from discovery.workspace import Workspace
        from portal.api.results import MemoryResults
        from tests.test_portal_proposals import git, portal
        self.tmp = Path(tempfile.mkdtemp())
        shutil.copytree(ROOT / "ontology", self.tmp / "ontology", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(ROOT / "proposals", self.tmp / "proposals")
        git(self.tmp, "init", "-q")
        git(self.tmp, "add", "-A")
        git(self.tmp, "commit", "-qm", "copy")
        self.workspace = Workspace(self.tmp)
        self.app, self.client, self.keys, self.audit = portal(self.workspace, MemoryResults())
        self.jewels = (self.tmp / "ontology" / "crown_jewels.yaml").read_text(encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def suggestions(self, role="reader", **query):
        return self.client.get("/api/crown-jewels/suggestions", params={"at": AT, **query},
                               headers=self.keys.header(role))

    def completed(self, candidate):
        text = candidate["draft"].replace("(por que este recurso é um pote de ouro)", "Endereços de clientes.")
        text = text.replace("(e-mail do time dono)", "time-logistica@exemplo.test")
        return self.jewels.rstrip("\n") + "\n" + text

    def save(self, files, suggestion, role="tester"):
        return self.client.post("/api/edits", json={"summary": "pote sugerido", "files": files,
                                                    "suggestion": suggestion}, headers=self.keys.header(role))

    def test_reader_sees_the_suggestions_with_total(self):
        r = self.suggestions(limit=2)
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual((body["shown"], body["total"]), (2, 5))
        self.assertIn("designates", body["candidates"][0]["draft"])

    def test_proposal_from_a_suggestion_carries_the_signals(self):
        candidate = next(c for c in self.suggestions().json()["candidates"] if c["id"] == LOGISTICS)
        r = self.save({"crown_jewels.yaml": self.completed(candidate)}, LOGISTICS)
        self.assertEqual(r.status_code, 201, r.text)
        evidence = r.json()["evidence"]["suggested_by"]
        self.assertEqual(evidence["resource"], LOGISTICS)
        self.assertEqual([x["kind"] for x in evidence["signals"]], ["classification", "business_risk"])
        self.assertEqual(self.audit.records[-1]["params"]["suggestion"], LOGISTICS)
        # The file in force does not change until the approval.
        self.assertEqual((self.tmp / "ontology" / "crown_jewels.yaml").read_text(encoding="utf-8"), self.jewels)

    def test_reader_does_not_propose(self):
        candidate = next(c for c in self.suggestions().json()["candidates"] if c["id"] == LOGISTICS)
        r = self.save({"crown_jewels.yaml": self.completed(candidate)}, LOGISTICS, role="reader")
        self.assertEqual(r.status_code, 403)

    def test_not_a_candidate_or_not_declared(self):
        declared = "arn:aws:s3:::comprovantes-pagamentos"
        r = self.save({"crown_jewels.yaml": self.jewels + f'# {declared}\n'}, declared)
        self.assertEqual(r.status_code, 422)
        self.assertIn("no longer a crown jewel candidate", r.text)
        r = self.save({"crown_jewels.yaml": self.jewels + "# nada\n"}, LOGISTICS)
        self.assertEqual(r.status_code, 422)
        self.assertIn("does not designate", r.text)


if __name__ == "__main__":
    unittest.main()
