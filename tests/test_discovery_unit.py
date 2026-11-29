"""Proposals, ontology editing and automatic commit, without stores."""
import copy
import shutil
import subprocess
import tempfile
import threading
import unittest
from unittest import mock
from pathlib import Path

import yaml

from context import git
from discovery import decision, proposals
from discovery.discover import write_proposals
from discovery.workspace import Workspace, write_yaml
from cogl import language
from ontology import validate

ROOT = Path(__file__).resolve().parent.parent
ONTOLOGY_DIR = ROOT / "ontology"
REVIEWER = "Ana Revisora <ana@exemplo.test>"


def mapping_proposal(field="hx_ref", type_="Compute", source="source_x"):
    classification = {"field": field, "distinct": 6, "shape": "arn_aws", "rates": {type_: 1.0},
                      "measure": {"type": type_, "value": "lowercase", "key": "id", "rate": 1.0, "unique_rate": 1.0,
                                  "hits": {"A": "a"}, "ambiguous": [], "failures": []}}
    p = proposals.from_mapping(source, None, classification, validate.load_model(), {"samples": 5})
    p["signature"] = proposals.signature(p)
    return p


def relationship_proposal(dep_from, dep_to):
    c = {"source": "source_x", "from": {"local": "hx_ref", "field": "hx_ref", "proposal": dep_from},
         "to": {"local": "dbx", "field": "dbx", "proposal": dep_to}, "support": 36,
         "pairs": [("a", "b")] * 6, "observed_types": {"from": ["Function", "Workload"], "to": ["Database"]},
         "from_type": "Compute", "to_type": "Database",
         "cardinality": {"label": "many_to_one"}, "existing_relationship": None}
    p = proposals.from_relationship(c, ["ts"], validate.load_model(), {"samples": 5}, {"existing": 0, "sources": []})
    p["signature"] = proposals.signature(p)
    return p


class Proposals(unittest.TestCase):
    def test_id_is_stable_and_depends_on_content(self):
        self.assertEqual(mapping_proposal()["id"], mapping_proposal()["id"])
        self.assertNotEqual(mapping_proposal()["id"], mapping_proposal(type_="Workload")["id"])

    def test_ids_are_the_ones_of_the_converted_proposals(self):
        """The id is computed as ontology/migrate.py computes it for the converted files."""
        m1 = mapping_proposal()
        m2 = proposals.from_mapping("source_x", None, {
            "field": "dbx", "distinct": 6, "shape": "arn_aws", "measure": {
                "type": "Database", "value": "identity", "key": "id", "rate": 1.0, "unique_rate": 1.0,
                "hits": {}, "ambiguous": [], "failures": []}}, validate.load_model(), {"samples": 5})
        pending = {p.stem for p in (ROOT / "proposals" / "pending").glob("*.yaml")}
        self.assertIn(m1["id"], pending)
        self.assertIn(m2["id"], pending)
        self.assertIn(relationship_proposal(m1["id"], m2["id"])["id"], pending)

    def test_generated_proposals_follow_the_grammar(self):
        m1, m2 = mapping_proposal(), mapping_proposal("dbx", "Database")
        for p in (m1, m2, relationship_proposal(m1["id"], m2["id"])):
            self.assertEqual(language.check_shape(p, "proposal"), [], p["id"])

    def test_a_proposal_out_of_the_grammar_is_not_written(self):
        p = mapping_proposal()
        p["evidence"]["rate_of_luck"] = 1.0
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "does not follow the proposal grammar"):
                write_proposals(Workspace(tmp), [p])
            self.assertFalse((Path(tmp) / "proposals").exists())

    def test_new_relationship_with_provisional_name_and_dependencies(self):
        m1, m2 = mapping_proposal(), mapping_proposal("dbx", "Database")
        r = relationship_proposal(m1["id"], m2["id"])
        self.assertEqual(r["kind"], "new_relationship")
        self.assertTrue(r["provisional_name"])
        self.assertEqual(r["relationship"], "LINKS_COMPUTE_DATABASE")
        self.assertEqual(r["depends_on"], sorted([m1["id"], m2["id"]]))

    def test_valid_diff_with_dependencies(self):
        m1, m2 = mapping_proposal(), mapping_proposal("dbx", "Database")
        r = relationship_proposal(m1["id"], m2["id"])
        by_id = {p["id"]: p for p in (m1, m2, r)}
        model, ads = validate.load_model(), validate.load_adapters()
        self.assertEqual(proposals.validate_diff(model, ads, r, by_id), [])
        m2_, a2 = proposals.apply_diff(model, ads, r, by_id)
        self.assertIn("LINKS_COMPUTE_DATABASE", m2_.relationships)
        self.assertNotIn("LINKS_COMPUTE_DATABASE", model.relationships)  # the original does not change
        self.assertEqual(sorted(a2["source_x"]["entities"]), ["dbx", "hx_ref"])
        self.assertNotIn("source_x", ads)

    def test_invalid_diff(self):
        p = mapping_proposal()
        p["diff"]["adapter"]["entities"]["hx_ref"]["type"] = "TypeThatDoesNotExist"
        errors = proposals.validate_diff(validate.load_model(), validate.load_adapters(), p)
        self.assertTrue(any("TypeThatDoesNotExist" in e for e in errors), errors)

    def test_mapping_of_facts_source_becomes_target(self):
        ads = validate.load_adapters()
        snyk = copy.deepcopy(ads["snyk"])
        del snyk["entities"]["repository"]
        snyk["fact"]["target"] = []
        classification = {"field": "project.name", "distinct": 4, "shape": "repo_path",
                          "measure": {"type": "Repository", "value": "repo_url", "key": "id", "rate": 1.0,
                                      "unique_rate": 1.0, "hits": {}, "ambiguous": [], "failures": []}}
        p = proposals.from_mapping("snyk", snyk, classification, validate.load_model(), {"samples": 5})
        self.assertTrue(p["diff"]["adapter"]["becomes_fact_target"])
        _, new_adapters = proposals.apply_diff(validate.load_model(), {"snyk": snyk}, p)
        self.assertEqual(new_adapters["snyk"]["fact"]["target"], ["project_name"])

    def test_rename(self):
        r = proposals.rename_relationship(relationship_proposal(None, None), "CONNECTS_TO")
        self.assertEqual((r["relationship"], r["diff"]["ontology"]["relationship"]["name"]), ("CONNECTS_TO", "CONNECTS_TO"))
        self.assertEqual(r["diff"]["adapter"]["relationships"][0]["relationship"], "CONNECTS_TO")
        self.assertEqual(r["diff"]["adapter"]["relationships"][0]["id"], "hx_ref_connects_to_dbx")
        self.assertFalse(r["provisional_name"])


class OntologyEditing(unittest.TestCase):
    def setUp(self):
        self.text = (ONTOLOGY_DIR / "ontology.yaml").read_text(encoding="utf-8")

    def test_adds_below_the_marker_in_language_1_0_and_keeps_comments(self):
        rel = {"name": "CONNECTS_TO", "from": ["Compute"], "to": ["Database"], "description": "Proposed: x -> y."}
        new, version = decision.edit_ontology(self.text, rel, "rel-0123456789")
        self.assertEqual(version, "0.3.0")
        comments = [l for l in self.text.splitlines() if l.lstrip().startswith("#")]
        self.assertTrue(all(c in new.splitlines() for c in comments))
        lines = new.splitlines()
        marker = lines.index(decision.MARKER)
        self.assertEqual(lines[marker + 3], "  - name: CONNECTS_TO")
        onto, errors = language.check_text(new)
        self.assertEqual(errors, [])
        self.assertEqual(onto["version"], "0.3.0")
        self.assertEqual(onto["relationships"][-1], {**rel, "proposal": "rel-0123456789"})

    def test_edit_with_an_unknown_type_fails_both_layers_check(self):
        rel = {"name": "CONNECTS_TO", "from": ["Compute"], "to": ["Nowhere"], "description": "x"}
        new, _ = decision.edit_ontology(self.text, rel, "rel-0123456789")
        self.assertEqual(decision.edited_ontology_errors(new),
                         ["relationship CONNECTS_TO: to: unknown type 'Nowhere'"])


class TemporaryWorkspace(unittest.TestCase):
    """A copy of the ontology in a temporary git repository."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        shutil.copytree(ONTOLOGY_DIR, root / "ontology")
        (root / "other.txt").write_text("before\n")
        for args in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "initial"]):
            subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)
        self.workspace = Workspace(root)

    def tearDown(self):
        self.tmp.cleanup()

    def add_pending(self, p):
        write_yaml(self.workspace.folder("pending") / f"{p['id']}.yaml", p)
        return p["id"]

    def log(self, *args):
        return subprocess.run(["git", "-C", str(self.workspace.root), *args], capture_output=True, text=True).stdout


class Approval(TemporaryWorkspace):
    def test_approves_mapping_committing_only_the_decision_files(self):
        (self.workspace.root / "other.txt").write_text("changed and outside the decision\n")
        id_ = self.add_pending(mapping_proposal())
        r = decision.approve(id_, REVIEWER, self.workspace, reprocess=False)
        self.assertEqual(self.log("log", "-1", "--format=%an <%ae>").strip(), REVIEWER)
        files = sorted(self.log("show", "--name-only", "--format=", "HEAD").split())
        self.assertEqual(files, ["ontology/adapters/source_x.yaml", "ontology/history.yaml",
                                 f"proposals/approved/{id_}.yaml"])
        self.assertIn("other.txt", self.log("status", "--short"))
        self.assertEqual(r["ontology_version"], "0.2.0")  # only the adapter changed
        ad = validate.load_adapters(self.workspace.ontology)["source_x"]
        self.assertEqual(ad["entities"]["hx_ref"]["proposal"], id_)
        self.assertEqual(self.workspace.locate(id_)[0], "approved")
        approved = self.workspace.read(id_)
        self.assertEqual((approved["state"], approved["decision"]["action"]), ("approved", "approved"))
        self.assertEqual(language.check_shape(approved, "proposal"), [])

    def approve_dependencies(self, rel):
        m1, m2 = mapping_proposal(), mapping_proposal("dbx", "Database")
        for p in (m1, m2, rel):
            self.add_pending(p)
        decision.approve(m1["id"], REVIEWER, self.workspace, reprocess=False)
        decision.approve(m2["id"], REVIEWER, self.workspace, reprocess=False)

    def test_new_relationship_requires_name_and_dependencies(self):
        m1, m2 = mapping_proposal(), mapping_proposal("dbx", "Database")
        rel = relationship_proposal(m1["id"], m2["id"])
        for p in (m1, m2, rel):
            self.add_pending(p)
        before = (self.workspace.ontology / "ontology.yaml").read_text(encoding="utf-8")
        with self.assertRaisesRegex(decision.Refusal, "depends on"):
            decision.approve(rel["id"], REVIEWER, self.workspace, relationship_name="CONNECTS_TO", reprocess=False)
        decision.approve(m1["id"], REVIEWER, self.workspace, reprocess=False)
        decision.approve(m2["id"], REVIEWER, self.workspace, reprocess=False)
        with self.assertRaisesRegex(decision.Refusal, "final name"):
            decision.approve(rel["id"], REVIEWER, self.workspace, reprocess=False)
        self.assertEqual((self.workspace.ontology / "ontology.yaml").read_text(encoding="utf-8"), before)
        r = decision.approve(rel["id"], REVIEWER, self.workspace, relationship_name="CONNECTS_TO", reprocess=False)
        self.assertEqual(r["ontology_version"], "0.3.0")
        text = (self.workspace.ontology / "ontology.yaml").read_text(encoding="utf-8")
        onto, errors = language.check_text(text)
        self.assertEqual(errors, [])
        self.assertEqual(onto["version"], "0.3.0")
        added = next(x for x in onto["relationships"] if x["name"] == "CONNECTS_TO")
        self.assertEqual(added, {"name": "CONNECTS_TO", "from": ["Compute"], "to": ["Database"],
                                 "description": "Proposed by discovery: source_x.hx_ref -> source_x.dbx.",
                                 "proposal": rel["id"]})
        lines = text.splitlines()
        self.assertEqual(lines[lines.index(decision.MARKER) + 3], "  - name: CONNECTS_TO")
        history = yaml.safe_load(self.workspace.history.read_text(encoding="utf-8"))
        self.assertEqual([h["version"] for h in history], ["0.2.0", "0.2.0", "0.3.0"])
        self.assertEqual(history[-1]["approved_by"], REVIEWER)
        self.assertEqual(validate.validate_all(self.workspace.ontology)[2], [])

    def test_relationship_with_a_nonexistent_type_is_refused_and_the_file_is_kept(self):
        rel = relationship_proposal(mapping_proposal()["id"], mapping_proposal("dbx", "Database")["id"])
        rel["diff"]["ontology"]["relationship"]["to"] = ["Nowhere"]
        self.approve_dependencies(rel)
        path = self.workspace.ontology / "ontology.yaml"
        before = path.read_text(encoding="utf-8")
        with self.assertRaisesRegex(decision.Refusal, "unknown type 'Nowhere'"):
            decision.approve(rel["id"], REVIEWER, self.workspace, relationship_name="CONNECTS_TO", reprocess=False)
        self.assertEqual(path.read_text(encoding="utf-8"), before)
        self.assertEqual(self.workspace.locate(rel["id"])[0], "pending")

    def test_edited_file_that_fails_the_check_is_restored(self):
        m1, m2 = mapping_proposal(), mapping_proposal("dbx", "Database")
        rel = relationship_proposal(m1["id"], m2["id"])
        self.approve_dependencies(rel)
        path = self.workspace.ontology / "ontology.yaml"
        before = path.read_text(encoding="utf-8")
        with mock.patch.object(decision, "edited_ontology_errors", return_value=["planted error"]):
            with self.assertRaisesRegex(decision.Refusal, "edited ontology does not pass the validator"):
                decision.approve(rel["id"], REVIEWER, self.workspace, relationship_name="CONNECTS_TO",
                                 reprocess=False)
        self.assertEqual(path.read_text(encoding="utf-8"), before)
        self.assertEqual(self.workspace.locate(rel["id"])[0], "pending")
        rules = validate.load_adapters(self.workspace.ontology)["source_x"]["relationships"]
        self.assertNotIn(rel["id"], [r.get("proposal") for r in rules])

    def test_reviewer_without_email_is_refused(self):
        id_ = self.add_pending(mapping_proposal())
        with self.assertRaisesRegex(decision.Refusal, "Name <email>"):
            decision.approve(id_, "ana", self.workspace, reprocess=False)

    def test_commit_failure_restores_the_files(self):
        id_ = self.add_pending(mapping_proposal())
        subprocess.run(["git", "-C", str(self.workspace.root), "update-ref", "-d", "HEAD"], check=True)
        with self.assertRaisesRegex(decision.Refusal, "initial commit"):
            decision.approve(id_, REVIEWER, self.workspace, reprocess=False)
        self.assertEqual(self.workspace.locate(id_)[0], "pending")
        self.assertFalse((self.workspace.adapters / "source_x.yaml").exists())
        self.assertFalse(self.workspace.history.exists())

    def test_parallel_approvals_make_two_commits(self):
        ids = [self.add_pending(mapping_proposal()), self.add_pending(mapping_proposal("dbx", "Database"))]
        errors = []

        def approve_one(i):
            try:
                decision.approve(i, REVIEWER, self.workspace, reprocess=False)
            except Exception as e:  # pragma: no cover
                errors.append(e)
        threads = [threading.Thread(target=approve_one, args=(i,)) for i in ids]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errors, [])
        self.assertEqual(len(self.log("log", "--format=%H").split()), 3)
        ad = validate.load_adapters(self.workspace.ontology)["source_x"]
        self.assertEqual(sorted(ad["entities"]), ["dbx", "hx_ref"])

    def test_rejection_with_reason_and_signature_filter(self):
        p = mapping_proposal()
        self.add_pending(p)
        with self.assertRaisesRegex(decision.Refusal, "reason"):
            decision.reject(p["id"], REVIEWER, " ", self.workspace)
        r = decision.reject(p["id"], REVIEWER, "o campo é um ID de log", self.workspace)
        self.assertTrue(r["commit"])
        self.assertEqual(self.workspace.locate(p["id"])[0], "rejected")
        rejected = self.workspace.read(p["id"])
        self.assertEqual((rejected["state"], rejected["decision"]["reason"]), ("rejected", "o campo é um ID de log"))
        self.assertEqual(language.check_shape(rejected, "proposal"), [])
        # The same proposal, with the same evidence, does not come back.
        self.assertEqual(write_proposals(self.workspace, [copy.deepcopy(p)]), [])
        # With other evidence, it comes back as pending.
        other = copy.deepcopy(p)
        other["evidence"]["rate"] = 0.9
        other["signature"] = proposals.signature(other)
        self.assertEqual(len(write_proposals(self.workspace, [other])), 1)
        self.assertEqual(self.workspace.locate(p["id"])[0], "pending")


class Git(TemporaryWorkspace):
    def test_invalid_author(self):
        with self.assertRaises(git.GitError):
            git.commit(self.workspace.root, [self.workspace.root / "other.txt"], "x", "no email")


if __name__ == "__main__":
    unittest.main()
