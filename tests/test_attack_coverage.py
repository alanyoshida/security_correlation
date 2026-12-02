"""Coverage map of the ATT&CK techniques (openspec/changes/archive/2026-12-01-attack-coverage): the map in force passes, and each
error of the check is pointed out."""
import copy
import shutil
import tempfile
import unittest
from pathlib import Path

from context import attack_coverage as ac

ROOT = Path(__file__).resolve().parent.parent


class CoverageMap(unittest.TestCase):
    def setUp(self):
        self.coverage = ac.read()
        self.by_id = {t["id"]: t for t in self.coverage["techniques"]}

    def errors(self, coverage, **kwargs):
        return ac.check(coverage, page=None, **kwargs)

    def test_the_map_in_force_passes_and_the_page_is_current(self):
        self.assertEqual(ac.check(self.coverage), [])

    def test_every_entry_of_the_matrix(self):
        iaas = [t for t in self.coverage["techniques"] if t["matrix"] == "iaas"]
        self.assertEqual((len(iaas), self.coverage["source"]["version"]), (101, "20"))
        self.assertEqual(self.by_id["T1071"]["matrix"], "other")

    def test_examples_of_the_spec(self):
        self.assertEqual(self.by_id["T1190"]["status"], "covered")
        self.assertIn("EXPOSES", self.by_id["T1190"]["uses"])
        self.assertEqual((self.by_id["T1110.003"]["status"], self.by_id["T1110.003"]["missing"]),
                         ("needs_data", ["auth_events"]))
        page = ac.render(self.coverage)
        data = page.split("## Dados que faltam")[1]
        self.assertLess(data.index("`cloud_api_events`"), data.index("`host_telemetry`"))

    def test_technique_patterns_keep_the_classification(self):
        # attack-covered-patterns and more-technique-patterns: each entry names the pattern of the same ID;
        # having a pattern does not change where the signal is.
        expected = {"T1190": "covered", "T1048": "covered", "T1552.001": "covered", "T1530": "context_only",
                    "T1021": "context_only", "T1078": "context_only", "T1199": "context_only",
                    "T1552.005": "context_only", "T1485": "context_only"}
        for tid, status in expected.items():
            self.assertIn(tid, self.by_id[tid]["patterns"], tid)
            self.assertEqual(self.by_id[tid]["status"], status, tid)
            self.assertTrue((ROOT / "ontology" / "patterns" / f"{tid}.yaml").exists(), tid)

    def test_data_outside_the_vocabulary(self):
        c = copy.deepcopy(self.coverage)
        next(t for t in c["techniques"] if t["id"] == "T1110")["missing"] = ["auth_events", "dns_logs"]
        self.assertIn("T1110: missing data 'dns_logs' is not in the vocabulary (data:)", self.errors(c))

    def test_relationship_that_does_not_exist(self):
        c = copy.deepcopy(self.coverage)
        next(t for t in c["techniques"] if t["id"] == "T1190")["uses"].append("USES_ROLE")
        self.assertIn("T1190: relationship USES_ROLE does not exist in the ontology", self.errors(c))

    def test_covered_with_missing_data_and_context_without(self):
        c = copy.deepcopy(self.coverage)
        next(t for t in c["techniques"] if t["id"] == "T1190")["missing"] = ["metrics"]
        next(t for t in c["techniques"] if t["id"] == "T1530")["missing"] = []
        found = self.errors(c)
        self.assertIn("T1190: a covered technique lists missing data", found)
        self.assertIn("T1530: a context_only technique must say which data is missing", found)

    def test_technique_pattern_without_entry(self):
        tmp = Path(tempfile.mkdtemp()) / "ontology"
        try:
            shutil.copytree(ROOT / "ontology", tmp, ignore=shutil.ignore_patterns("__pycache__", "*.py"))
            shutil.copy(tmp / "patterns" / "T1071.yaml", tmp / "patterns" / "T1213.yaml")
            found = self.errors(self.coverage, ontology=tmp)
            self.assertTrue(any(e.startswith("T1213: the pattern exists") for e in found), found)
        finally:
            shutil.rmtree(tmp.parent, ignore_errors=True)

    def test_repeated_id_and_count(self):
        c = copy.deepcopy(self.coverage)
        c["techniques"].append(copy.deepcopy(self.by_id["T1190"]))
        found = self.errors(c)
        self.assertIn("T1190: repeated id", found)
        self.assertIn("source: the matrix has 101 entries, the map lists 102", found)

    def test_page_out_of_date(self):
        tmp = Path(tempfile.mkdtemp()) / "page.md"
        try:
            tmp.write_text(ac.render(self.coverage).replace("| coberta | 3 |", "| coberta | 4 |"), encoding="utf-8")
            self.assertEqual(ac.check(self.coverage, page=tmp),
                             ["page.md is out of date: run python -m context.attack_coverage"])
        finally:
            shutil.rmtree(tmp.parent, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
