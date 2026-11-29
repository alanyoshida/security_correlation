"""The "how to extend the ontology" guide of docs/ontology-language.md works as written.

Applies its four examples (a type, a relationship, a value list and a rule) to a
copy of the project ontology, using the YAML snippets taken from the document.
"""
import re
import unittest
from pathlib import Path

import yaml

from context import verify
from cogl import language, model
from ontology import migrate

ROOT = Path(__file__).resolve().parent.parent
GUIDE = (ROOT / "docs" / "ontology-language.md").read_text(encoding="utf-8")
ONTOLOGY = (ROOT / "ontology" / "ontology.yaml").read_text(encoding="utf-8")


def snippets():
    section = GUIDE[GUIDE.index("## Como estender a ontologia"):GUIDE.index("## Nomes antigos")]
    return re.findall(r"```yaml\n(.*?)```", section, re.S)


def extended():
    type_, relationship, value_list, rule = snippets()
    data = yaml.safe_load(ONTOLOGY)
    data["types"].update(yaml.safe_load(type_))
    data["relationships"] += yaml.safe_load(relationship)
    lists = yaml.safe_load(value_list)
    data["enums"].update(lists["enums"])
    data["types"]["Resource"]["attributes"].update(lists["types"]["Resource"]["attributes"])
    data["types"]["Resource"]["rules"] = yaml.safe_load(rule)["rules"]
    return data


class ExtensionGuide(unittest.TestCase):
    def test_guide_has_the_four_examples(self):
        self.assertEqual(len(snippets()), 4)

    def test_relationship_example_goes_above_the_marker(self):
        self.assertIn(migrate.MARKER, GUIDE)
        self.assertIn(migrate.MARKER, ONTOLOGY)

    def test_extended_ontology_is_valid(self):
        data = extended()
        self.assertEqual(language.check_shape(data, "ontology"), [])
        self.assertEqual(language.check_meaning(data), [])

    def test_new_type_inherits_and_is_accepted(self):
        m = model.build(extended())
        self.assertEqual(m.ancestors("Laptop"), ["Laptop", "Compute", "Resource"])
        self.assertTrue(m.accepts(m.relationships["USES_IDENTITY"].sources, "Laptop"))
        self.assertTrue(m.accepts(m.relationships["MANAGED_BY"].sources, "Laptop"))

    def test_new_list_and_rule_are_checked_in_the_data(self):
        m = model.build(extended())
        laptop = {"id": "l1", "type": "Laptop", "props": {"name": "laptop 1", "environment": "production"}}
        scope = {"id": "s1", "type": "Scope", "props": {"name": "scope 1", "level": "scope"}}
        edge = {"from": "l1", "relationship": "LOCATED_IN", "to": "s1",
                "props": {"source": "human", "since": "2026-01-01T00:00:00Z"}}
        found = verify.verify(m, [laptop, scope], [edge])
        self.assertEqual([c for c, _, _ in found], ["D13"])
        laptop["props"]["criticality"] = "extreme"
        self.assertEqual([c for c, _, _ in verify.verify(m, [laptop, scope], [edge])], ["D16"])
        laptop["props"]["criticality"] = "high"
        self.assertEqual(verify.verify(m, [laptop, scope], [edge]), [])


if __name__ == "__main__":
    unittest.main()
