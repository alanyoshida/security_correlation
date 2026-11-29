"""The reference pages generated from the grammars (cogl.refdocs) and their metadata."""
import copy
import io
import re
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import yaml

from cogl import language, refdocs

DOCS = Path(__file__).resolve().parent.parent / "docs"


class Metadata(unittest.TestCase):
    def test_every_keyword_has_metadata(self):
        self.assertEqual(refdocs.metadata_problems(), [])

    def test_keyword_without_metadata_is_named(self):
        schema = copy.deepcopy(language.grammar("ontology"))
        schema["$defs"]["relationship"]["properties"]["symmetric"] = {
            "description": "The relationship holds both ways.", "type": "boolean"}
        problems = refdocs.metadata_problems({"ontology": schema})
        self.assertEqual(problems, ["ontology: keyword 'symmetric' has no entry in keywords.yaml"])

    def test_metadata_of_a_removed_keyword_is_reported(self):
        meta = copy.deepcopy(refdocs.metadata())
        meta["pattern"]["weight"] = {"origin": "cogl", "example": None}
        self.assertEqual(refdocs.metadata_problems(meta=meta),
                         ["pattern: keywords.yaml has 'weight', which is not in the grammar"])

    def test_bad_origin_is_reported(self):
        meta = copy.deepcopy(refdocs.metadata())
        meta["adapter"]["fact"]["origin"] = "stix"
        self.assertEqual(refdocs.metadata_problems(meta=meta),
                         ["adapter: fact: origin must be one of linkml, cogl"])

    def test_examples_are_yaml_and_show_their_keyword(self):
        for kind, entries in refdocs.metadata().items():
            for keyword, info in entries.items():
                with self.subTest(kind=kind, keyword=keyword):
                    self.assertTrue(info["example"], "no example")
                    yaml.safe_load(info["example"])
                    self.assertRegex(info["example"], rf"\b{keyword}\b")

    def test_walk_reaches_every_keyword_of_the_grammar(self):
        for kind in refdocs.KINDS:
            schema = language.grammar(kind)
            with self.subTest(kind=kind):
                reached = {k for k, _, _, _ in refdocs.occurrences(schema)}
                self.assertEqual(reached, refdocs.all_keywords(schema))


class Pages(unittest.TestCase):
    def test_pages_on_disk_are_up_to_date(self):
        self.assertEqual(refdocs.stale_pages(DOCS / "reference"), [],
                         "reference pages are stale; run python -m cogl.refdocs")

    def test_changed_description_makes_the_page_stale(self):
        schema = copy.deepcopy(language.grammar("ontology"))
        schema["$defs"]["relationship"]["properties"]["single_source"]["description"] = "Changed."
        self.assertEqual(refdocs.stale_pages(DOCS / "reference", {"ontology": schema}), ["ontology"])

    def test_check_command(self):
        err = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp, redirect_stderr(err), redirect_stdout(io.StringIO()):
            self.assertEqual(refdocs.main(["--check", "--out", tmp]), 1)
            self.assertIn("ontology.md is stale", err.getvalue())
            self.assertEqual(refdocs.main(["--out", tmp]), 0)
            self.assertEqual(refdocs.main(["--check", "--out", tmp]), 0)

    def test_one_anchor_per_keyword(self):
        for kind in refdocs.KINDS:
            page = refdocs.render(kind)
            anchors = re.findall(r"^## `([a-z_]+)` \{ #([a-z_]+) \}$", page, re.M)
            with self.subTest(kind=kind):
                self.assertTrue(all(a == b for a, b in anchors))
                self.assertEqual(sorted(a for a, _ in anchors), sorted(refdocs.metadata()[kind]))

    def test_entry_content(self):
        page = refdocs.render("ontology")
        entry = page[page.index("## `single_source`"):page.index("## `slot_conditions`")]
        self.assertIn("**Origem:** COGL (própria)", entry)
        self.assertIn("**Onde aparece:** `relationships[].single_source`", entry)
        self.assertIn("- **Descrição:** A target can have only one origin at a time", entry)
        self.assertIn("- **Valor:** booleano", entry)
        self.assertIn("- **Obrigatória:** não", entry)
        self.assertIn("single_source: true", entry)
        storage = page[page.index("## `storage`"):page.index("## `stores`")]
        self.assertIn("um de `graph`, `facts`, `events`", storage)
        self.assertIn("um de `graph`, `facts`", storage)
        rules = page[page.index("## `rules`"):page.index("## `single_source`")]
        self.assertIn("**Diferença em relação ao LinkML:** Only six conditions", rules)
        relationship = refdocs.render("pattern")
        self.assertIn("**Onde aparece:** `hops[].relationship`", relationship)
        name = page[page.index("## `name`"):page.index("## `notes`")]
        self.assertIn("- **Obrigatória:** sim", name)


if __name__ == "__main__":
    unittest.main()
