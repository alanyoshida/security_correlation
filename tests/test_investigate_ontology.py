"""investigate() with another ontology folder (tasks 3.2 of ontology-portal).

Uses a copy of ontology/ whose T1071 pattern loses its last hop ("reach"), and
checks that the traversal of the IP scenario loses that hop too. Needs the
stores with the synthetic data; skipped otherwise.
"""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import yaml

from context.investigate import investigate
from context.stores import Facts, Graph, StoreError

ROOT = Path(__file__).resolve().parent.parent
SCENARIO = ROOT / "data" / "synthetic" / "scenario.json"


class OtherOntology(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not SCENARIO.exists():
            raise unittest.SkipTest("synthetic data not generated")
        cls.c = json.loads(SCENARIO.read_text(encoding="utf-8"))
        try:
            if not Graph().cypher("MATCH (n:Entity) RETURN count(n) AS n")[0]["n"]:
                raise unittest.SkipTest("empty graph")
            Facts().call("GET", "findings/_count")
        except StoreError as error:
            raise unittest.SkipTest(f"stores unavailable: {error}")
        cls.tmp = Path(tempfile.mkdtemp())
        cls.copy = cls.tmp / "ontology"
        shutil.copytree(ROOT / "ontology", cls.copy, ignore=shutil.ignore_patterns("__pycache__", "*.py"))
        path = cls.copy / "patterns" / "T1071.yaml"
        pattern = yaml.safe_load(path.read_text(encoding="utf-8"))
        pattern["hops"] = [h for h in pattern["hops"] if h["id"] != "reach"]
        pattern["facts"] = [f for f in pattern["facts"] if f["target"] != "reach"]
        path.write_text(yaml.safe_dump(pattern, allow_unicode=True, sort_keys=False), encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_with(self, ontology=None):
        return investigate(self.c["ip"], self.c["at"], self.c["scope_hint"], ontology=ontology)

    def test_default_folder_has_the_reach_hop(self):
        r = self.run_with()
        self.assertIn("reach", r["traversal"])
        self.assertTrue(r["traversal"]["reach"])

    def test_edited_folder_loses_the_hop(self):
        default, edited = self.run_with()["traversal"], self.run_with(self.copy)["traversal"]
        self.assertNotIn("reach", edited)
        self.assertEqual(set(default) - set(edited), {"reach"})
        self.assertEqual(default["identity"], edited["identity"])


if __name__ == "__main__":
    unittest.main()
