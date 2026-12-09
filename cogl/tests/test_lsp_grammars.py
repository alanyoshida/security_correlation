"""Extra grammars of a project's own files in the language server (lsp-registered-grammars)."""
import shutil
import tempfile
import unittest
from pathlib import Path

from cogl.lsp import analysis
from cogl.lsp.workspace import Workspace
from tests.test_lsp_server import Client

DATA = Path(__file__).resolve().parent / "data"
TEAMS = "teams:\n  - id: pagamentos\n    owner: time@exemplo.test\n    level: high\n"


class Grammars(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        shutil.copytree(DATA / "example", self.root / "ontology")
        shutil.copytree(DATA / "grammars", self.root / "grammars")
        self.teams = self.root / "config" / "teams.yaml"
        self.teams.parent.mkdir()
        self.teams.write_text(TEAMS, encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def workspace(self, *grammars):
        return Workspace(grammars=list(grammars) or [
            {"kind": "teams", "schema": "grammars/team.schema.yaml", "files": ["**/config/teams.yaml"]}], root=self.root)

    def test_covered_file_and_order_with_the_cogl_kinds(self):
        ws = self.workspace({"kind": "teams", "schema": "grammars/team.schema.yaml", "files": ["**/*.yaml"]})
        self.assertEqual(ws.kind_of(self.teams), "teams")
        self.assertEqual(ws.kind_of(self.root / "ontology" / "patterns" / "T1071.yaml"), "pattern")
        self.assertEqual(ws.kind_of(self.root / "ontology" / "ontology.yaml"), "ontology")

    def test_without_extra_grammars(self):
        ws = Workspace(root=self.root)
        self.assertIsNone(ws.kind_of(self.teams))
        self.assertFalse(ws.is_cogl(self.teams))
        self.assertEqual(ws.kind_of(self.root / "ontology" / "ontology.yaml"), "ontology")

    def test_valid_file_has_no_diagnostics(self):
        self.assertEqual(analysis.diagnostics(self.teams, self.workspace()), [])

    def test_unknown_key_and_bad_value_while_typing(self):
        ws = self.workspace()
        ws.set_text(self.teams, TEAMS.replace("owner:", "manager:").replace("level: high", "level: urgent"))
        found = analysis.diagnostics(self.teams, ws)
        messages = [d.message for d in found]
        self.assertTrue(any("manager" in m and m.startswith("teams.yaml: ") for m in messages), messages)
        self.assertTrue(any("urgent" in m for m in messages), messages)
        self.assertTrue(all(d.severity == "error" for d in found))
        self.assertIn(2, {d.range[0][0] for d in found})  # the line of the unknown key
        self.assertFalse(any("ontology" in m for m in messages))

    def test_yaml_error_and_repeated_key(self):
        ws = self.workspace()
        ws.set_text(self.teams, TEAMS + "teams: []\n")
        self.assertIn("duplicate key", analysis.diagnostics(self.teams, ws)[0].message)

    def test_key_completion_and_hover(self):
        ws = self.workspace()
        ws.set_text(self.teams, "teams:\n  - id: pagamentos\n    \n")
        labels = [c.label for c in analysis.completions(self.teams, 2, 4, ws)]
        self.assertEqual(labels, ["level", "owner"])
        ws.set_text(self.teams, TEAMS)
        found = analysis.hover(self.teams, 2, 6, ws)
        self.assertIn("E-mail of who answers for the team.", found.markdown)
        self.assertNotIn("/reference/", found.markdown)
        self.assertIsNone(analysis.definition(self.teams, 1, 5, ws))

    def test_missing_and_invalid_grammar(self):
        (self.root / "grammars" / "broken.schema.yaml").write_text("type: 12\n", encoding="utf-8")
        ws = self.workspace(
            {"kind": "missing", "schema": "grammars/none.yaml", "files": ["**/config/missing.yaml"]},
            {"kind": "broken", "schema": "grammars/broken.schema.yaml", "files": ["**/config/broken.yaml"]},
            {"kind": "pattern", "schema": "grammars/team.schema.yaml", "files": ["**/config/own.yaml"]},
            {"kind": "teams", "schema": "grammars/team.schema.yaml", "files": ["**/config/teams.yaml"]})
        for name, expected in (("missing", "not found"), ("broken", "not a valid JSON Schema"),
                               ("own", "belongs to the language")):
            path = self.root / "config" / f"{name}.yaml"
            path.write_text("anything: [\n", encoding="utf-8")
            found = analysis.diagnostics(path, ws)
            self.assertEqual(len(found), 1, found)
            self.assertEqual(found[0].severity, "warning")
            self.assertIn(expected, found[0].message)
            self.assertEqual(analysis.completions(path, 0, 0, ws), [])
        self.assertEqual(analysis.diagnostics(self.teams, ws), [])


class Protocol(unittest.TestCase):
    """The options of a real server process."""

    def test_extra_grammar_over_the_protocol(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(DATA / "grammars", root / "grammars")
            path = root / "teams.yaml"
            path.write_text(TEAMS, encoding="utf-8")
            client = Client(root, {"grammars": [
                {"kind": "teams", "schema": "grammars/team.schema.yaml", "files": ["**/teams.yaml"]},
                {"kind": "missing", "schema": "grammars/none.yaml", "files": ["**/other.yaml"]}]})
            try:
                uri = client.open(path, TEAMS.replace("owner:", "manager:"))
                found = client.diagnostics(uri, predicate=bool)
                self.assertIn("manager", found[0]["message"])
                other = root / "other.yaml"
                other.write_text("a: 1\n", encoding="utf-8")
                found = client.diagnostics(client.open(other), predicate=bool)
                self.assertIn("grammar missing: not found", found[0]["message"])
            finally:
                client.close()


if __name__ == "__main__":
    unittest.main()
