"""Grammars of the adapter, pattern and proposal files.

The examples in tests/data/files are the project's files converted to COGL 1.0.
"""
import copy
import unittest
from pathlib import Path

import yaml

import discovery  # noqa: F401  registers the proposal grammar
from cogl import language

FILES = Path(__file__).resolve().parent / "data" / "files"
KINDS = {"adapters": "adapter", "patterns": "pattern", "proposals": "proposal"}


def examples():
    for folder, kind in KINDS.items():
        for path in sorted((FILES / folder).glob("*.yaml")):
            yield kind, path, yaml.safe_load(path.read_text(encoding="utf-8"))


def key_paths(data):
    """Paths of every key in the first two levels; lists count their first item."""
    paths = []
    for key, value in data.items():
        paths.append((key,))
        if isinstance(value, dict):
            if value and all(isinstance(v, dict) for v in value.values()) and key in ("entities",):
                first = next(iter(value))
                paths += [(key, first, k) for k in value[first]]
            else:
                paths += [(key, k) for k in value]
        elif isinstance(value, list) and value and isinstance(value[0], dict):
            paths += [(key, 0, k) for k in value[0]]
    return paths


class RealFiles(unittest.TestCase):
    def test_every_example_is_accepted(self):
        seen = 0
        for kind, path, data in examples():
            with self.subTest(file=path.name):
                self.assertEqual(language.check_shape(data, kind), [])
            seen += 1
        self.assertEqual(seen, 13)


class Mistakes(unittest.TestCase):
    def setUp(self):
        self.adapter = yaml.safe_load((FILES / "adapters" / "tenable_vm.yaml").read_text(encoding="utf-8"))
        self.pattern = yaml.safe_load((FILES / "patterns" / "T1078.004.yaml").read_text(encoding="utf-8"))

    def test_misspelled_key(self):
        self.adapter["entities"]["machine"]["normalizaton"] = self.adapter["entities"]["machine"].pop("normalization")
        found = language.check_shape(self.adapter, "adapter")
        self.assertIn("adapter: entities.machine.normalizaton: unknown key; did you mean 'normalization'?", found)
        # normalization is optional in the grammar (an entity declares it or address): the validator asks for one

    def test_required_key_missing(self):
        del self.pattern["hops"][0]["relationship"]
        self.assertEqual(language.check_shape(self.pattern, "pattern"), ["pattern: hops.1.relationship: missing"])

    def test_value_outside_the_list(self):
        self.pattern["hops"][0]["direction"] = "backwards"
        self.assertEqual(language.check_shape(self.pattern, "pattern"),
                         ["pattern: hops.1.direction: 'backwards' is not accepted; accepted: forward, reverse"])

    def test_old_keyword(self):
        self.pattern["saltos"] = self.pattern.pop("hops")
        found = language.check_shape(self.pattern, "pattern")
        self.assertIn("pattern: saltos: keyword of the old format; use 'hops'", found)

    def test_one_value_or_a_list(self):
        hop = self.pattern["hops"][1]
        for value, accepted in (("start", True), (["identity", "assumable_identities"], True), (3, False), ({"a": 1}, False)):
            with self.subTest(value=value):
                hop["starts_from"] = value
                self.assertEqual(language.check_shape(self.pattern, "pattern") == [], accepted)

    def test_free_text_in_any_language(self):
        self.pattern["hops"][0]["question"] = "De quem é esta credencial?"
        self.assertEqual(language.check_shape(self.pattern, "pattern"), [])


class Typos(unittest.TestCase):
    """Every key of the first two levels, renamed one at a time, is refused."""

    def test_every_renamed_key_is_refused(self):
        escaped, total = [], 0
        for kind, path, data in examples():
            for key_path in key_paths(data):
                mutant = copy.deepcopy(data)
                target = mutant
                for step in key_path[:-1]:
                    target = target[step]
                target[str(key_path[-1]) + "x"] = target.pop(key_path[-1])
                total += 1
                if not language.check_shape(mutant, kind):
                    escaped.append(f"{path.name}: {'.'.join(map(str, key_path))}")
        self.assertEqual(escaped, [])
        self.assertGreater(total, 250)


if __name__ == "__main__":
    unittest.main()
