"""The cogl command line: validate, verify and compare."""
import io
import json
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import yaml

from cogl import cli

DATA = Path(__file__).resolve().parent / "data"
EXAMPLE = DATA / "example"
GRAPH = DATA / "loaded_graph.json"


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = cli.main(list(argv))
    return code, out.getvalue(), err.getvalue()


class Copy(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name) / "ontology"
        shutil.copytree(EXAMPLE, self.folder)

    def tearDown(self):
        self.tmp.cleanup()

    def edit_ontology(self, edit, folder=None):
        path = (folder or self.folder) / "ontology.yaml"
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        edit(data)
        path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")


class Validate(Copy):
    def test_valid_folder(self):
        code, out, _ = run("validate", str(self.folder))
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "ok: 27 types, 16 relationships, 2 pattern(s), 4 adapter(s)")

    def test_adapter_with_unknown_type(self):
        path = self.folder / "adapters" / "tenable_vm.yaml"
        path.write_text(path.read_text(encoding="utf-8").replace("type: VirtualMachine", "type: Ghost"), encoding="utf-8")
        code, out, _ = run("validate", str(self.folder))
        self.assertEqual(code, 1)
        self.assertIn("error: adapters/tenable_vm.yaml: entities.machine (field asset.cloud.instance_id): unknown type Ghost",
                      out)

    def test_warnings_do_not_fail_unless_strict(self):
        code, out, _ = run("validate", str(self.folder), "--lint")
        self.assertEqual(code, 0)
        self.assertIn("warning: ontology.yaml: relationship AFFECTS: description: missing", out)
        self.assertEqual(run("validate", str(self.folder), "--strict")[0], 1)

    def test_folder_without_ontology(self):
        self.assertEqual(run("validate", self.tmp.name)[0], 2)


class Verify(Copy):
    def test_clean_graph(self):
        code, out, _ = run("verify", "--ontology", str(self.folder), "--graph", str(GRAPH))
        self.assertEqual((code, out.strip()), (0, "no defects"))

    def test_json_output_with_a_defect(self):
        graph = json.loads(GRAPH.read_text(encoding="utf-8"))
        graph["edges"][0]["props"].pop("source")
        path = Path(self.tmp.name) / "graph.json"
        path.write_text(json.dumps(graph), encoding="utf-8")
        code, out, _ = run("verify", "--ontology", str(self.folder), "--graph", str(path), "--json")
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(out)["summary"], {"D06": 1})

    def test_file_in_the_wrong_format(self):
        path = Path(self.tmp.name) / "graph.json"
        path.write_text('{"nodes": []}', encoding="utf-8")
        code, out, err = run("verify", "--ontology", str(self.folder), "--graph", str(path))
        self.assertEqual(code, 2)
        self.assertIn("missing list(s): edges", err)
        self.assertEqual(out, "")


class Compare(Copy):
    def other_version(self):
        other = Path(self.tmp.name) / "after"
        shutil.copytree(self.folder, other)
        return other

    def test_new_rule_shows_only_new_defects(self):
        after = self.other_version()

        def add_rule(data):
            data["types"]["Identity"]["rules"] = [{
                "description": "Identities must come from GCP.",
                "preconditions": {"slot_conditions": {"name": {"required": True}}},
                "postconditions": {"slot_conditions": {"cloud_provider": {"equals_string": "gcp"}}}}]
        self.edit_ontology(add_rule, after)
        code, out, _ = run("compare", "--ontology", str(self.folder), "--ontology", str(after),
                           "--graph", str(GRAPH), "--json")
        result = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual(result["only_a"], [])
        self.assertEqual(result["both"], 0)
        self.assertTrue(result["only_b"])
        self.assertEqual({d["class"] for d in result["only_b"]}, {"D13"})

    def test_descriptions_only(self):
        after = self.other_version()
        self.edit_ontology(lambda d: d["types"]["Image"].update(description="Another text."), after)
        code, out, _ = run("compare", "--ontology", str(self.folder), "--ontology", str(after), "--graph", str(GRAPH))
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("no difference in defects"))

    def test_needs_two_versions(self):
        self.assertEqual(run("compare", "--ontology", str(self.folder), "--graph", str(GRAPH))[0], 2)


if __name__ == "__main__":
    unittest.main()
