"""Cursor context read from the lines, for the three kinds of file, broken YAML included."""
import unittest

from cogl.lsp.context import cursor_context, outline


def at(text):
    """cursor_context of a text where '|' marks the cursor."""
    lines = text.split("\n")
    for number, line in enumerate(lines):
        if "|" in line:
            column = line.index("|")
            lines[number] = line.replace("|", "", 1)
            return cursor_context("\n".join(lines), number, column)
    raise AssertionError("no cursor in the text")


ONTOLOGY = """language: "1.0"
types:
  Resource:
    storage: graph
    attributes:
      level: {range: AccessLevel}
    rules:
      - description: A rule.
        preconditions: {slot_conditions: {level: {equals_string: re|}}}
"""


class Ontology(unittest.TestCase):
    def test_new_line_inside_a_type(self):
        ctx = at("types:\n  Resource:\n    storage: graph\n    |\n    key: id\n")
        self.assertEqual((ctx.mode, ctx.path, ctx.prefix), ("key", ("types", "Resource"), ""))
        self.assertEqual(ctx.siblings, {"storage", "key"})

    def test_key_being_typed(self):
        ctx = at("types:\n  Resource:\n    stor|\n")
        self.assertEqual((ctx.mode, ctx.path, ctx.prefix, ctx.start), ("key", ("types", "Resource"), "stor", 4))
        self.assertNotIn("stor", ctx.siblings)

    def test_value_after_the_colon(self):
        ctx = at("types:\n  Resource:\n    storage: gr|\n")
        self.assertEqual((ctx.mode, ctx.path, ctx.key, ctx.prefix), ("value", ("types", "Resource"), "storage", "gr"))
        self.assertEqual(ctx.value_path, ("types", "Resource", "storage"))

    def test_nested_flow_mappings(self):
        ctx = at(ONTOLOGY)
        self.assertEqual(ctx.mode, "value")
        self.assertEqual(ctx.path, ("types", "Resource", "rules", 0, "preconditions", "slot_conditions", "level"))
        self.assertEqual((ctx.key, ctx.prefix), ("equals_string", "re"))
        self.assertTrue(ctx.flow)

    def test_key_of_a_flow_mapping(self):
        ctx = at("types:\n  Zone: {is_a: Resource, |}\n")
        self.assertEqual((ctx.mode, ctx.path), ("key", ("types", "Zone")))
        self.assertEqual(ctx.siblings, {"is_a"})

    def test_flow_list(self):
        ctx = at("relationships:\n  - name: RUNS_ON\n    from: [Compute, Wo|\n")
        self.assertEqual((ctx.mode, ctx.path, ctx.index, ctx.prefix), ("item", ("relationships", 0, "from"), 1, "Wo"))
        self.assertEqual(ctx.items, ("Compute",))

    def test_broken_line_does_not_hide_the_rest(self):
        text = "types:\n  Zone: {is_a: Res\n  Scope:\n    |\n"
        ctx = at(text)
        self.assertEqual((ctx.mode, ctx.path), ("key", ("types", "Scope")))
        self.assertEqual(at("types:\n  Zone: {is_a: Res|\n  Scope: {}\n").key, "is_a")

    def test_root_keys(self):
        ctx = at("language: '1.0'\n|\ntypes: {}\n")
        self.assertEqual((ctx.mode, ctx.path), ("key", ()))
        self.assertEqual(ctx.siblings, {"language", "types"})

    def test_comment(self):
        self.assertIsNone(at("types:  # the types |\n"))

    def test_block_scalar_is_skipped(self):
        text = "types:\n  Resource:\n    description: >\n      Anything: provisioned.\n    |\n"
        ctx = at(text)
        self.assertEqual((ctx.mode, ctx.path), ("key", ("types", "Resource")))
        self.assertEqual(ctx.siblings, {"description"})


PATTERN = """technique: T1
start_type: Credential
hops:
  - id: identity
    starts_from: start
    from: Credential
    relationship: AUTHENTICATES_AS
    to: Identity
  - id: reach
    starts_from:
      - identity
      - |
"""


class Pattern(unittest.TestCase):
    def test_block_list_item(self):
        ctx = at(PATTERN)
        self.assertEqual((ctx.mode, ctx.path, ctx.index), ("item", ("hops", 1, "starts_from"), 1))
        self.assertEqual(ctx.items, ("identity",))

    def test_new_hop(self):
        ctx = at("hops:\n  - id: a\n    from: X\n  - |\n")
        self.assertEqual((ctx.mode, ctx.path, ctx.index), ("item", ("hops",), 1))
        self.assertEqual(ctx.value_path, ("hops", 1))

    def test_key_inside_a_hop(self):
        ctx = at("hops:\n  - id: a\n    from: X\n    |\n  - id: b\n")
        self.assertEqual((ctx.mode, ctx.path), ("key", ("hops", 0)))
        self.assertEqual(ctx.siblings, {"id", "from"})

    def test_first_key_after_the_dash(self):
        ctx = at("hops:\n  - id: a\n  - starts_from: |\n")
        self.assertEqual((ctx.mode, ctx.path, ctx.key), ("value", ("hops", 1), "starts_from"))

    def test_outline_of_hops(self):
        tree = outline(PATTERN.replace("|", ""))
        self.assertEqual(tree.item_count(("hops",)), 2)
        self.assertEqual(tree.value(("hops", 1), "id"), "reach")
        self.assertEqual(tree.entry(("hops", 0), "relationship").line, 6)


ADAPTER = """source: x
entities:
  machine:
    field: a.b
    type: VirtualMachine
    normalization: {value: |, key: id}
fact:
  type: InfraVulnerability
  target: [machine]
  fields:
    '@timestamp': '@timestamp'
"""


class Adapter(unittest.TestCase):
    def test_value_in_a_flow_mapping(self):
        ctx = at(ADAPTER)
        self.assertEqual((ctx.mode, ctx.path, ctx.key), ("value", ("entities", "machine", "normalization"), "value"))

    def test_quoted_keys(self):
        tree = outline(ADAPTER.replace("|", ""))
        self.assertEqual(tree.keys(("fact", "fields")), ["@timestamp"])
        self.assertEqual(tree.value(("fact",), "target"), ["machine"])
        self.assertEqual(tree.keys(("entities",)), ["machine"])

    def test_incomplete_line(self):
        ctx = at("entities:\n  machine:\n    type: Virt|\n    field\n")
        self.assertEqual((ctx.mode, ctx.key, ctx.prefix), ("value", "type", "Virt"))


if __name__ == "__main__":
    unittest.main()
