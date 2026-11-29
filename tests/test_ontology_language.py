"""This project's side of the language: the proposal grammar it registers, the
name map of the old Portuguese format, and the reference document.
"""
import re
import unittest
from pathlib import Path

import yaml

import discovery  # noqa: F401  registers the proposal grammar
from cogl import language

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(__file__).resolve().parent / "data"
REFERENCE = ROOT / "docs" / "ontology-language.md"


def walk_properties(schema, path=""):
    """(path, key, subschema) for every entry of every 'properties' map of a grammar."""
    if isinstance(schema, dict):
        for key, sub in (schema.get("properties") or {}).items():
            yield f"{path}.{key}", key, sub
        for key, sub in schema.items():
            if key in ("properties",):
                for k, s in sub.items():
                    yield from walk_properties(s, f"{path}.{k}")
            elif isinstance(sub, (dict, list)):
                yield from walk_properties(sub, f"{path}.{key}")
    elif isinstance(schema, list):
        for i, sub in enumerate(schema):
            yield from walk_properties(sub, f"{path}[{i}]")


class ProposalGrammar(unittest.TestCase):
    def test_registered_closed_and_described(self):
        self.assertIn("proposal", language.kinds())
        schema = language.grammar("proposal")
        for path, key, sub in walk_properties(schema):
            with self.subTest(key=path):
                self.assertTrue("description" in sub or "$ref" in sub, f"{key} has no description")


class NameMap(unittest.TestCase):
    def setUp(self):
        self.m = yaml.safe_load((ROOT / "ontology" / "name_map.yaml").read_text(encoding="utf-8"))

    def test_new_names_do_not_repeat(self):
        for section in ("types", "relationships", "node_properties", "edge_properties", "fact_fields",
                        "indices", "sources", "local_names", "key_names"):
            with self.subTest(section=section):
                new = list(self.m[section].values())
                self.assertEqual(len(new), len(set(new)))
        for group, values in self.m["values"].items():
            with self.subTest(group=group):
                self.assertEqual(len(values.values()), len(set(values.values())))

    def test_every_old_name_has_a_new_one(self):
        old = yaml.safe_load((DATA / "old_format" / "ontology.yaml").read_text(encoding="utf-8"))
        self.assertEqual(sorted(set(old["tipos"]) - set(self.m["types"])), [])
        self.assertEqual(sorted({r["nome"] for r in old["relacoes"]} - set(self.m["relationships"])), [])
        self.assertEqual(sorted(set(old) - set(self.m["keys"]["ontology"])), [])
        for spec in old["tipos"].values():
            for key in spec or {}:
                self.assertIn(key, self.m["keys"]["ontology"])
            if (spec or {}).get("chave"):
                self.assertIn(spec["chave"], self.m["key_names"])
        for path in (DATA / "old_format" / "patterns").glob("*.yaml"):
            pattern = yaml.safe_load(path.read_text(encoding="utf-8"))
            for entry in pattern["saltos"] + pattern.get("fatos", []):
                for key in entry:
                    self.assertIn(key, self.m["keys"]["pattern"], path.name)
                self.assertIn(entry["id"], self.m["local_names"], path.name)


class Reference(unittest.TestCase):
    """docs/ontology-language.md documents exactly the keywords of the grammars."""

    def test_documented_keywords_match_the_grammars(self):
        text = REFERENCE.read_text(encoding="utf-8")
        documented = set()
        for block in re.findall(r"<!-- keywords: (\w+) -->(.*?)<!-- /keywords -->", text, re.S):
            kind, body = block
            documented |= {(kind, k) for k in re.findall(r"^\| `([a-z_]+)`", body, re.M)}
        in_grammar = set()
        for kind in language.kinds():
            in_grammar |= {(kind, key) for _, key, _ in walk_properties(language.grammar(kind))}
        self.assertEqual(sorted(in_grammar - documented), [], "keywords missing from the reference")
        self.assertEqual(sorted(documented - in_grammar), [], "documented keywords not in the grammar")


if __name__ == "__main__":
    unittest.main()
