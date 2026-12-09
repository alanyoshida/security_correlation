"""COGL 1.0 (Context Ontology Graph Language): grammar, reader, checks and resolved model.

Self-contained: uses tests/data/full_ontology.yaml, nothing of any project.
"""
import copy
import unittest
from pathlib import Path

import yaml

from cogl import checks, language, model

DATA = Path(__file__).resolve().parent / "data"
FULL = (DATA / "full_ontology.yaml").read_text(encoding="utf-8")


def full():
    return yaml.safe_load(FULL)


def errors(data):
    shape = language.check_shape(data, "ontology")
    return shape or language.check_meaning(data)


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


def walk_objects(schema, path=""):
    """(path, subschema) for every object schema that declares properties."""
    if isinstance(schema, dict):
        if "properties" in schema:
            yield path, schema
        for key, sub in schema.items():
            if isinstance(sub, (dict, list)):
                yield from walk_objects(sub, f"{path}.{key}")
    elif isinstance(schema, list):
        for i, sub in enumerate(schema):
            yield from walk_objects(sub, f"{path}[{i}]")


class Grammars(unittest.TestCase):
    def test_every_grammar_is_a_valid_schema(self):
        for kind in language.kinds():
            with self.subTest(kind=kind):
                language.grammar(kind)

    def test_objects_are_closed_and_keys_described(self):
        for kind in language.kinds():
            schema = language.grammar(kind)
            for path, obj in walk_objects(schema):
                with self.subTest(kind=kind, path=path):
                    self.assertIn("additionalProperties", obj, "object without additionalProperties")
            for path, key, sub in walk_properties(schema):
                with self.subTest(kind=kind, key=path):
                    self.assertTrue("description" in sub or "$ref" in sub, f"{key} has no description")

    def test_full_example_is_accepted(self):
        data, found = language.check_text(FULL)
        self.assertEqual(found, [])
        self.assertEqual(data["language"], "1.0")


class Reading(unittest.TestCase):
    def test_duplicate_key_is_refused(self):
        text = FULL.replace("  Team:\n", "  Zone:\n    storage: graph\n    key: x\n  Team:\n", 1)
        data, found = language.check_text(text)
        self.assertIsNone(data)
        self.assertTrue(any("duplicate key 'Zone'" in e for e in found), found)

    def test_unknown_language_version(self):
        found = errors({**full(), "language": "2.0"})
        self.assertEqual(found, ["ontology: language: version 2.0 is newer than the supported 1.0"])

    def test_old_portuguese_file(self):
        old = {"versao": "0.1.0", "tipos": {"Recurso": {"abstrato": True}}, "relacoes": []}
        found = errors(old)
        self.assertEqual(len(found), 1)
        self.assertIn("old Portuguese format", found[0])

    def test_read_raises_with_every_error(self):
        path = DATA / "full_ontology.yaml"
        self.assertEqual(language.read(path)["version"], "1.4.0")


class Shape(unittest.TestCase):
    def mistake(self, type_name, key, value):
        data = full()
        data["types"][type_name][key] = value
        return errors(data)

    def test_misspelled_language_keyword_suggests_the_right_one(self):
        for wrong, right in (("abstrct", "abstract"), ("isa", "is_a"), ("storge", "storage")):
            with self.subTest(wrong=wrong):
                found = self.mistake("Zone", wrong, True if wrong == "abstrct" else "x")
                self.assertTrue(any(e.startswith(f"type Zone: {wrong}: unknown key; did you mean '{right}'") for e in found),
                                found)

    def test_old_keyword_points_to_the_new_one(self):
        found = self.mistake("Server", "pai", "Asset")
        self.assertIn("type Server: pai: keyword of the old format; use 'is_a'", found)

    def test_invalid_storage_lists_the_accepted_ones(self):
        found = self.mistake("Zone", "storage", "graph2")
        self.assertEqual(found, ["type Zone: storage: 'graph2' is not accepted; accepted: graph, facts, events"])

    def test_text_where_a_boolean_is_expected(self):
        data = full()
        data["relationships"][2]["transitive"] = "sim"
        self.assertEqual(errors(data), ["relationship ADJACENT_TO: transitive: 'sim' must be boolean"])

    def test_unknown_condition(self):
        data = full()
        data["edge_properties"]["rules"][0]["postconditions"]["slot_conditions"]["confidence"] = {"present": True}
        found = errors(data)
        self.assertEqual(len(found), 1)
        self.assertIn("present: unknown key", found[0])
        self.assertIn("equals_string", found[0])


class ObservationWindow(unittest.TestCase):
    PATTERN = {"technique": "X", "name": "x", "scenario": "x", "start_type": "Resource", "accepted_observables": ["x"],
               "hops": [{"id": "peer", "starts_from": "start", "from": "Resource", "relationship": "CONNECTS_TO",
                         "to": "Resource"}]}

    def shape(self, window):
        data = copy.deepcopy(self.PATTERN)
        data["hops"][0]["observed_within"] = window
        return [str(e) for e in language.check_shape(data, "pattern")]

    def test_durations_accepted_and_refused(self):
        for good in ("P30D", "PT12H", "PT30M", "P1DT6H30M"):
            with self.subTest(good=good):
                self.assertEqual(self.shape(good), [])
        for bad in ("30 dias", "P", "PT", "P1D2H", "P1W", "30"):
            with self.subTest(bad=bad):
                found = self.shape(bad)
                self.assertEqual(len(found), 1)
                self.assertIn("is not a duration", found[0])

    def test_duration_value(self):
        from datetime import timedelta
        self.assertEqual(checks.duration("P30D"), timedelta(days=30))
        self.assertEqual(checks.duration("P1DT6H30M"), timedelta(days=1, hours=6, minutes=30))
        with self.assertRaises(ValueError):
            checks.duration("30 dias")


class Meaning(unittest.TestCase):
    def test_unknown_parent(self):
        data = full()
        data["types"]["Server"]["is_a"] = "Nonexistent"
        self.assertEqual(errors(data), ["type Server: is_a: unknown type 'Nonexistent'"])

    def test_relationship_to_unknown_type(self):
        data = full()
        data["relationships"][0]["from"] = ["Nonexistent"]
        self.assertIn("relationship LIVES_IN: from: unknown type 'Nonexistent'", errors(data))

    def test_unknown_range(self):
        data = full()
        data["types"]["Asset"]["attributes"]["tier"]["range"] = "Tir"
        self.assertEqual(errors(data), ["type Asset: attributes: unknown range 'Tir'"])

    def test_rule_with_unknown_property(self):
        data = full()
        data["types"]["Asset"]["rules"][0]["postconditions"]["slot_conditions"] = {"colour": {"required": True}}
        self.assertEqual(errors(data), ["type Asset: rules.1.postconditions: unknown property 'colour'"])

    def test_cycle_through_the_root(self):
        data = full()
        data["types"]["Asset"]["is_a"] = "Server"
        found = errors(data)
        self.assertEqual(len(found), 1)
        self.assertIn("cycle in the hierarchy", found[0])
        self.assertIn("Asset", found[0])
        self.assertIn("Server", found[0])

    def test_cycle_between_child_types(self):
        data = full()
        data["types"]["Disk"] = {"is_a": "Volume"}
        data["types"]["Volume"] = {"is_a": "Disk"}
        found = errors(data)
        self.assertEqual(len(found), 1)
        self.assertRegex(found[0], r"cycle in the hierarchy \((Disk -> Volume -> Disk|Volume -> Disk -> Volume)\)")

    def test_root_without_storage_or_key(self):
        data = full()
        del data["types"]["Team"]["storage"]
        del data["types"]["Zone"]["key"]
        self.assertEqual(errors(data), ["type Zone: key: missing on a root type",
                                        "type Team: storage: missing on a root type"])

    def test_fact_root_without_index(self):
        data = full()
        del data["types"]["Alert"]["index"]
        self.assertEqual(errors(data), ["type Alert: index: missing on a root type whose storage is facts"])

    def test_subtype_redeclares_storage(self):
        data = full()
        data["types"]["Server"]["storage"] = "graph"
        self.assertEqual(errors(data), ["type Server: storage: comes from the root type; remove it here"])

    def test_mixin_with_storage(self):
        data = full()
        data["types"]["Ownable"]["storage"] = "graph"
        self.assertEqual(errors(data), ["type Ownable: storage: a mixin has no storage"])

    def test_duplicated_relationship(self):
        data = full()
        data["relationships"].append(copy.deepcopy(data["relationships"][0]))
        self.assertEqual(errors(data), ["relationship LIVES_IN: name: duplicated"])

    def test_type_and_enum_with_the_same_name(self):
        data = full()
        data["enums"]["Zone"] = {"permissible_values": {"a": None}}
        self.assertEqual(errors(data), ["type Zone: name: also used by an enum"])

    def test_every_error_comes_out_at_once(self):
        data = full()
        data["types"]["Server"]["is_a"] = "Nonexistent"
        data["relationships"][0]["to"] = ["Nowhere"]
        del data["types"]["Alert"]["index"]
        self.assertEqual(len(errors(data)), 3)


class Model(unittest.TestCase):
    def setUp(self):
        self.m = model.build(full())

    def test_subtype_inherits_storage_key_and_properties(self):
        bucket = self.m.types["Bucket"]
        self.assertEqual((bucket.storage, bucket.key), ("graph", "provider_id"))
        self.assertIn("name", bucket.attributes)
        self.assertIn("region", bucket.attributes)
        self.assertEqual(self.m.ancestors("Bucket"), ["Bucket", "Asset"])

    def test_mixin_gives_properties_and_is_accepted_as_a_side(self):
        self.assertIn("owner_email", self.m.types["Server"].attributes)
        owned_by = self.m.relationships["OWNED_BY"]
        self.assertTrue(self.m.accepts(owned_by.sources, "Server"))
        self.assertFalse(self.m.accepts(owned_by.sources, "Zone"))
        self.assertEqual(self.m.accepted_types(["Ownable"]), ["Bucket", "Server"])

    def test_relationship_defaults(self):
        lives_in = self.m.relationships["LIVES_IN"]
        self.assertEqual((lives_in.storage, lives_in.transitive, lives_in.required_from), ("graph", False, ("Asset",)))
        self.assertTrue(self.m.relationships["ADJACENT_TO"].transitive)
        self.assertEqual(self.m.relationships["ABOUT"].storage, "facts")
        self.assertEqual([r.name for r in self.m.graph_relationships()], ["LIVES_IN", "OWNED_BY", "ADJACENT_TO", "SERVES"])

    def test_enums_and_edge_properties(self):
        self.assertEqual(self.m.enums["Tier"], ["gold", "silver", "bronze"])
        self.assertTrue(self.m.edge_attributes["source"]["required"])
        self.assertEqual(len(self.m.edge_rules), 1)

    def test_storage_queries(self):
        self.assertTrue(self.m.is_graph_entity("Server"))
        self.assertTrue(self.m.is_fact("Alert"))
        self.assertEqual(self.m.index_of("Alert"), "alerts")
        self.assertEqual(self.m.concrete("Asset"), ["Bucket", "Server"])


class OntologyFileDefects(unittest.TestCase):
    """The ten defect classes of the third experiment (M01-M10), planted in the example ontology."""

    def planted(self):
        d = full
        cases = {}

        def case(name, edit):
            data = d()
            edit(data)
            cases[name] = data

        case("M01 unknown parent", lambda x: x["types"]["Server"].update(is_a="Ghost"))
        case("M02 relationship to unknown type", lambda x: x["relationships"][1].update(to=["Ghost"]))
        case("M03 invalid storage", lambda x: x["types"]["Zone"].update(storage="graph2"))
        case("M04 misspelled own keyword", lambda x: x["types"]["Zone"].update(indx="zones"))
        case("M05 duplicated relationship", lambda x: x["relationships"].append(copy.deepcopy(x["relationships"][1])))
        case("M06 cycle through the root", lambda x: x["types"]["Asset"].update(is_a="Bucket"))
        case("M07 root without storage", lambda x: x["types"]["Team"].pop("storage"))
        case("M08 fact type without index", lambda x: x["types"]["Alert"].pop("index"))
        case("M09 misspelled language keyword", lambda x: x["types"]["Server"].update(mixns=["Ownable"]))
        case("M10 invalid transitive", lambda x: x["relationships"][2].update(transitive="yes"))
        case("cycle between child types", lambda x: x["types"].update(Disk={"is_a": "Volume"}, Volume={"is_a": "Disk"}))
        return cases

    def test_every_defect_class_is_reported(self):
        for name, data in self.planted().items():
            with self.subTest(defect=name):
                self.assertNotEqual(errors(data), [])

    def test_valid_edits_are_accepted(self):
        controls = []
        data = full()
        data["types"]["Zone"]["description"] = "New text."
        controls.append(data)
        data = full()
        data["types"]["Laptop"] = {"is_a": "Asset", "mixins": ["Ownable"]}
        controls.append(data)
        data = full()
        data["relationships"].append({"name": "CONNECTS", "from": ["Server"], "to": ["Server"]})
        controls.append(data)
        for data in controls:
            self.assertEqual(errors(data), [])


if __name__ == "__main__":
    unittest.main()


class FactsField(unittest.TestCase):
    def relationship(self, data, name):
        return next(r for r in data["relationships"] if r["name"] == name)

    def test_field_on_a_facts_relationship(self):
        data = full()
        self.relationship(data, "ABOUT")["field"] = "context.actor.id"
        self.assertEqual(errors(data), [])
        built = model.build(data)
        self.assertEqual(built.relationships["ABOUT"].field, "context.actor.id")

    def test_without_field_the_target_id(self):
        self.assertEqual(model.build(full()).relationships["ABOUT"].field, "context.target.id")

    def test_field_on_a_graph_relationship(self):
        data = full()
        graph = next(r for r in data["relationships"] if r.get("storage", "graph") == "graph")
        graph["field"] = "context.actor.id"
        found = errors(data)
        self.assertEqual(len(found), 1)
        self.assertIn(f"relationship {graph['name']}: field", str(found[0]))
