"""The "Estender a ontologia" guide of the COGL docs works on this project's ontology.

Applies all its examples, in order, to a copy of the project ontology (the docs
test applies them to the package's example folder), checks the result with both
layers, and confirms that the graph verifier then enforces what the guide says,
with no code change.
"""
import unittest
from pathlib import Path

import yaml

from cogl import docpages, language, model, verify
from ontology import migrate

ROOT = Path(__file__).resolve().parent.parent
GUIDE = (ROOT / "cogl" / "docs" / "guides" / "extend-ontology.md").read_text(encoding="utf-8")
ONTOLOGY = (ROOT / "ontology" / "ontology.yaml").read_text(encoding="utf-8")
EDGE = {"source": "human", "since": "2026-01-01T00:00:00Z"}


def extended():
    data = yaml.safe_load(ONTOLOGY)
    for example in docpages.examples(GUIDE):
        data = docpages.merge(data, yaml.safe_load(example.text))
    return data


class ExtensionGuide(unittest.TestCase):
    def setUp(self):
        self.m = model.build(extended())

    def test_guide_has_the_six_examples(self):
        self.assertEqual([e.check for e in docpages.examples(GUIDE)], ["ontology"] * 6)

    def test_relationship_example_goes_above_the_marker(self):
        self.assertIn(migrate.MARKER, GUIDE)
        self.assertIn(migrate.MARKER, ONTOLOGY)

    def test_extended_ontology_is_valid(self):
        data = extended()
        self.assertEqual(language.check_shape(data, "ontology"), [])
        self.assertEqual(language.check_meaning(data), [])

    def test_new_type_inherits_and_is_accepted(self):
        self.assertEqual(self.m.ancestors("Laptop"), ["Laptop", "Compute", "Resource"])
        self.assertTrue(self.m.accepts(self.m.relationships["USES_IDENTITY"].sources, "Laptop"))
        self.assertTrue(self.m.accepts(self.m.relationships["MANAGED_BY"].sources, "Laptop"))
        self.assertIn("os_version", self.m.types["Laptop"].attributes)

    def graph(self, **laptop_props):
        laptop = {"id": "l1", "type": "Laptop", "props": {"name": "laptop 1", "environment": "production", **laptop_props}}
        scope = {"id": "s1", "type": "Scope", "props": {"name": "scope 1", "level": "scope"}}
        owner = {"id": "o1", "type": "Owner", "props": {"name": "team"}}
        edges = [{"from": "l1", "relationship": "LOCATED_IN", "to": "s1", "props": dict(EDGE)},
                 {"from": "l1", "relationship": "MANAGED_BY", "to": "o1", "props": dict(EDGE)}]
        return [laptop, scope, owner], edges

    def classes(self, nodes, edges):
        return [code for code, _, _ in verify.verify(self.m, nodes, edges)]

    def test_new_list_and_rule_are_checked_in_the_data(self):
        self.assertEqual(self.classes(*self.graph()), ["D13"])
        self.assertEqual(self.classes(*self.graph(criticality="extreme")), ["D16"])
        self.assertEqual(self.classes(*self.graph(criticality="high")), [])

    def test_new_restrictions_are_checked_in_the_data(self):
        nodes, edges = self.graph(criticality="high")
        self.assertEqual(self.classes(nodes, edges[:1]), ["D17"])
        nodes.append({"id": "p1", "type": "HumanIdentity", "props": {"name": "person"}})
        nodes.append({"id": "l2", "type": "Laptop", "props": {"name": "laptop 2"}})
        edges += [{"from": "l2", "relationship": "LOCATED_IN", "to": "s1", "props": dict(EDGE)},
                  {"from": "l2", "relationship": "MANAGED_BY", "to": "o1", "props": dict(EDGE)},
                  {"from": "l1", "relationship": "ASSIGNED_TO", "to": "p1", "props": dict(EDGE)},
                  {"from": "l2", "relationship": "ASSIGNED_TO", "to": "p1", "props": dict(EDGE)}]
        self.assertEqual(self.classes(nodes, edges), ["D18"])


if __name__ == "__main__":
    unittest.main()
