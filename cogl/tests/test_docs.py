"""The documentation site: navigation, the strict build and the marked examples of the pages."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

from cogl import docpages

PACKAGE = Path(__file__).resolve().parent.parent
DOCS = PACKAGE / "docs"
CONFIG = PACKAGE / "mkdocs.yml"
EXAMPLE = Path(__file__).resolve().parent / "data" / "example"
GUIDES = sorted((DOCS / "guides").glob("*.md"))


def written_pages():
    """Every page written by hand (the reference pages are generated and hold only fragments)."""
    return [p for p in sorted(DOCS.rglob("*.md")) if p.relative_to(DOCS).parts[0] != "reference"
            or p.name == "index.md"]


def nav_files(nav):
    for entry in nav:
        if isinstance(entry, str):
            yield entry
        else:
            for value in entry.values():
                yield from ([value] if isinstance(value, str) else nav_files(value))


class Navigation(unittest.TestCase):
    def setUp(self):
        self.config = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))

    def test_every_page_is_in_the_menu_and_exists(self):
        listed = list(nav_files(self.config["nav"]))
        on_disk = sorted(p.relative_to(DOCS).as_posix() for p in DOCS.rglob("*.md"))
        self.assertEqual(sorted(listed), on_disk)

    def test_menu_has_every_section_of_the_spec(self):
        titles = {next(iter(e)) for e in self.config["nav"] if isinstance(e, dict)}
        self.assertTrue({"Quick start", "Conceitos", "Guias", "Referência", "Editor",
                         "Diferenças do LinkML e do STIX", "Versões"} <= titles, titles)
        guides = next(e["Guias"] for e in self.config["nav"] if isinstance(e, dict) and "Guias" in e)
        self.assertEqual(len(guides), 4)
        self.assertIn("search", [p if isinstance(p, str) else next(iter(p)) for p in self.config["plugins"]])
        self.assertEqual(self.config["theme"]["name"], "material")


class Build(unittest.TestCase):
    def test_strict_build_has_no_warnings(self):
        try:
            import material  # noqa: F401
            import mkdocs  # noqa: F401
        except ImportError:
            self.skipTest("mkdocs is not installed (pip install -e './cogl[docs]')")
        tmp = tempfile.mkdtemp()
        try:
            result = subprocess.run([sys.executable, "-m", "mkdocs", "build", "--strict", "-q",
                                     "-f", str(CONFIG), "-d", tmp], capture_output=True, text=True,
                                    env={**os.environ, "NO_MKDOCS_2_WARNING": "1"})
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertNotIn("WARNING", result.stdout + result.stderr)
            page = (Path(tmp) / "reference" / "ontology" / "index.html").read_text(encoding="utf-8")
            self.assertIn('id="single_source"', page)
        finally:
            shutil.rmtree(tmp)


class Examples(unittest.TestCase):
    def test_every_marked_example_is_valid(self):
        self.assertEqual(docpages.check_pages(written_pages(), EXAMPLE, root=DOCS), [])

    def test_every_yaml_example_of_the_guides_is_marked(self):
        for path in GUIDES + [DOCS / "quickstart.md", DOCS / "concepts.md"]:
            with self.subTest(page=path.name):
                unmarked = docpages.unmarked_yaml(path.read_text(encoding="utf-8"))
                self.assertEqual([b.line for b in unmarked], [], "YAML blocks without <!-- check: ... -->")

    def test_guides_show_each_extension(self):
        kinds = {p.stem: [b.check for b in docpages.examples(p.read_text(encoding="utf-8"))] for p in GUIDES}
        self.assertEqual(kinds["extend-ontology"], ["ontology"] * 6)
        self.assertEqual(kinds["adapter"], ["adapter"])
        self.assertEqual(kinds["pattern"], ["pattern"])
        extend = (DOCS / "guides" / "extend-ontology.md").read_text(encoding="utf-8")
        for heading in ("## Um tipo", "## Uma relação", "## Uma lista de valores", "## Um mixin",
                        "## Uma regra", "## Uma restrição de relação"):
            self.assertIn(heading, extend)

    def test_examples_build_on_each_other(self):
        base = yaml.safe_load((EXAMPLE / "ontology.yaml").read_text(encoding="utf-8"))
        errors, ontology = docpages.check_page((DOCS / "guides" / "extend-ontology.md").read_text(encoding="utf-8"), base)
        self.assertEqual(errors, [])
        manager = next(r for r in ontology["relationships"] if r["name"] == "MANAGED_BY")
        self.assertEqual(manager["required_from"], ["Laptop"])
        self.assertEqual(ontology["types"]["Laptop"]["mixins"], ["Patchable"])
        self.assertEqual(len(ontology["relationships"]), len(base["relationships"]) + 2)


class BrokenExample(unittest.TestCase):
    """A deliberately broken example fails, naming the page and the example."""

    def check(self, page, old, new):
        text = (DOCS / page).read_text(encoding="utf-8")
        self.assertIn(old, text)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / page
            path.parent.mkdir(parents=True)
            path.write_text(text.replace(old, new, 1), encoding="utf-8")
            return docpages.check_pages([path], EXAMPLE, root=tmp)

    def test_broken_ontology_example(self):
        errors = self.check("guides/extend-ontology.md", "{is_a: Compute,", "{is_a: Computer,")
        self.assertTrue(errors)
        self.assertRegex(errors[0], r"^guides/extend-ontology\.md: example 1 \(line \d+, ontology\): "
                                    r"type Laptop: is_a: unknown type 'Computer'$")

    def test_broken_adapter_example(self):
        errors = self.check("guides/adapter.md", "type: Workload", "type: Ghost")
        self.assertEqual(len(errors), 1)
        self.assertRegex(errors[0], r"^guides/adapter\.md: example 1 \(line \d+, adapter\): adapter example: "
                                    r"entities\.workload \(field resource\.workload_id\): unknown type Ghost$")

    def test_broken_pattern_example(self):
        errors = self.check("guides/pattern.md", "starts_from: [identity, assumable_identities]", "starts_from: owner")
        self.assertEqual(errors, [
            "guides/pattern.md: example 1 (line 10, pattern): pattern example: hops.reach: "
            "starts_from points to a nonexistent or later hop: owner"])

    def test_yaml_syntax_error(self):
        errors = self.check("guides/pattern.md", "technique: T1552.001", "technique: [T1552.001")
        self.assertTrue(errors[0].startswith("guides/pattern.md: example 1 (line 10, pattern): yaml: "), errors)


class Merge(unittest.TestCase):
    def test_merge_rules(self):
        base = {"types": {"A": {"attributes": {"x": {}}}}, "relationships": [{"name": "R", "from": ["A"]}]}
        piece = {"types": {"A": {"attributes": {"y": {}}}, "B": {}},
                 "relationships": [{"name": "R", "from": ["A", "B"]}, {"name": "S"}]}
        self.assertEqual(docpages.merge(base, piece), {
            "types": {"A": {"attributes": {"x": {}, "y": {}}}, "B": {}},
            "relationships": [{"name": "R", "from": ["A", "B"]}, {"name": "S"}]})
        self.assertEqual(base["relationships"][0]["from"], ["A"])

    def test_blocks_and_sessions(self):
        text = "\n".join([
            "<!-- check: ontology file=x/ontology.yaml -->", "```yaml", "a: 1", "```", "",
            "```yaml", "b: 2", "```",
            "<!-- run -->", "```console", "$ echo hi", "hi", "$ true", "```",
            "<!-- run: install -->", "```console", "$ make", "```"])
        found = docpages.blocks(text)
        self.assertEqual([(b.check, b.file, b.run, b.line) for b in found],
                         [("ontology", "x/ontology.yaml", None, 2), (None, None, None, 6),
                          (None, None, "default", 10), (None, None, "install", 16)])
        self.assertEqual([b.line for b in docpages.unmarked_yaml(text)], [6])
        self.assertEqual(docpages.sessions(text), [("echo hi", "hi"), ("true", "")])
        self.assertEqual(docpages.sessions(text, "install"), [("make", "")])


if __name__ == "__main__":
    unittest.main()
