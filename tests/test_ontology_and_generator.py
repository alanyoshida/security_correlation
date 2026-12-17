import copy
import csv
import filecmp
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import yaml

from context import adapt
from context import verify
from context.adapt import EntityIndex
from ontology import validate
from synthetic import generate

ONTOLOGY = Path(__file__).resolve().parent.parent / "ontology"


class Validator(unittest.TestCase):
    def setUp(self):
        self.model = validate.load_model()
        self.pattern = validate.load_pattern("T1071")
        self.adapter = validate.load_adapters()["compute_inventory"]

    def errors(self, pattern):
        return validate.validate_pattern(self.model, pattern, "test")

    def hop(self, pattern, id_):
        return next(s for s in pattern["hops"] if s["id"] == id_)

    def test_valid_ontology_patterns_adapters_and_proposals(self):
        _, patterns, errors = validate.validate_all()
        self.assertEqual(errors, [])
        self.assertGreaterEqual(len(patterns), 2)

    def test_nonexistent_relationship(self):
        p = copy.deepcopy(self.pattern)
        self.hop(p, "repository")["relationship"] = "DOES_NOT_EXIST"
        self.assertEqual(self.errors(p)[0], "test: hops.repository: unknown relationship DOES_NOT_EXIST")

    def test_types_that_do_not_chain(self):
        p = copy.deepcopy(self.pattern)
        self.hop(p, "repository")["starts_from"] = "scope"
        self.assertIn("starts from Image, but 'scope' arrives at Scope", self.errors(p)[0])

    def test_hop_that_points_forward(self):
        p = copy.deepcopy(self.pattern)
        self.hop(p, "scope")["starts_from"] = "reach"
        self.assertIn("nonexistent or later", self.errors(p)[0])

    def test_wrong_direction(self):
        p = copy.deepcopy(self.pattern)
        self.hop(p, "resource")["direction"] = "forward"
        self.assertTrue(any("'start' arrives at NetworkAddress" in e for e in self.errors(p)))

    def test_fact_with_target_of_wrong_type(self):
        p = copy.deepcopy(self.pattern)
        p["facts"][0]["target"] = "business_unit"
        self.assertIn("looks for Resource, but 'business_unit' arrives at BusinessUnit", self.errors(p)[0])

    # --- grammar before meaning -----------------------------------------
    def test_wrong_key_in_a_hop(self):
        p = copy.deepcopy(self.pattern)
        self.hop(p, "scope")["relationshp"] = self.hop(p, "scope").pop("relationship")
        errors = self.errors(p)
        self.assertTrue(any("hops.2.relationshp: unknown key; did you mean 'relationship'?" in e for e in errors), errors)

    def test_missing_required_key(self):
        p = copy.deepcopy(self.pattern)
        del self.hop(p, "scope")["relationship"]
        self.assertEqual(self.errors(p), ["test: pattern: hops.2.relationship: missing"])

    def test_value_outside_the_list(self):
        p = copy.deepcopy(self.pattern)
        self.hop(p, "resource")["direction"] = "inverse"
        errors = self.errors(p)
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("'inverse' is not accepted; accepted: forward, reverse", errors[0])

    def test_wrong_key_in_an_adapter(self):
        ad = copy.deepcopy(self.adapter)
        ad["entities"]["compute"]["normalizaton"] = ad["entities"]["compute"].pop("normalization")
        errors = validate.validate_adapter(self.model, ad, "adapters/test.yaml")
        self.assertTrue(any(e.startswith("adapters/test.yaml: adapter: entities.compute.normalizaton: unknown key")
                            for e in errors), errors)

    def test_invalid_proposal_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copytree(ONTOLOGY, Path(tmp) / "ontology")
            folder = Path(tmp) / "proposals" / "pending"
            folder.mkdir(parents=True)
            (folder / "map-0000000000.yaml").write_text("id: map-0000000000\nkind: guess\n", encoding="utf-8")
            errors = validate.validate_all(Path(tmp) / "ontology")[2]
        self.assertTrue(any("proposals/pending/map-0000000000.yaml: proposal: kind: 'guess' is not accepted" in e
                            for e in errors), errors)
        self.assertTrue(any("proposal: summary: missing" in e for e in errors), errors)


class Generator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.a, cls.b = Path(cls.tmp.name, "a"), Path(cls.tmp.name, "b")
        generate.generate(cls.a)
        generate.generate(cls.b)
        cls.graph = json.loads((cls.a / "graph.json").read_text(encoding="utf-8"))
        cls.model = validate.load_model()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_deterministic(self):
        names = sorted(str(p.relative_to(self.a)) for p in self.a.rglob("*") if p.is_file())
        self.assertIn("raw/source_x.json", names)
        _, different, errors = filecmp.cmpfiles(self.a, self.b, names, shallow=False)
        self.assertEqual((different, errors), ([], []))

    def test_follows_the_ontology(self):
        """The generated graph has no defect for the verifier (before the load adds the cascade)."""
        self.assertEqual(verify.verify(self.model, self.graph["nodes"], self.graph["edges"]), [])
        type_of_node = {n["id"]: n["type"] for n in self.graph["nodes"]}
        for a in self.graph["edges"]:
            rel = self.model.relationships[a["relationship"]]
            self.assertTrue(self.model.accepts(rel.sources, type_of_node[a["from"]]), a)
            self.assertTrue(self.model.accepts(rel.targets, type_of_node[a["to"]]), a)

    def test_fact_targets_exist(self):
        ids = {n["id"] for n in self.graph["nodes"]}
        for doc in json.loads((self.a / "findings_answer_key.json").read_text(encoding="utf-8")):
            self.assertIn(doc["context"]["target"]["id"], ids)

    def test_adapters_rebuild_the_findings(self):
        """The raw sources, passed through the adapters, return to the canonical format with no difference."""
        index = EntityIndex.from_file(self.graph["nodes"], self.model, self.graph["edges"])
        obtained = {}
        for source, ad in validate.load_adapters().items():
            if (ad.get("fact") or {}).get("type") in ("DataAccess", "ApiCall", "NetworkFlow", "ConfigChange"):
                continue  # logs, not findings (checked in tests/test_scenario.py, test_api_calls.py, test_network_flows.py)
            raw = json.loads((self.a / "raw" / f"{source}.json").read_text(encoding="utf-8"))
            for fact in adapt.apply(ad, raw, index, self.model.version)[0]:
                self.assertEqual(fact["context"].pop("source"), source)
                obtained[fact["context"]["id"]] = fact
        expected = json.loads((self.a / "findings_answer_key.json").read_text(encoding="utf-8"))
        self.assertEqual(len(obtained), len(expected))
        for doc in expected:
            self.assertEqual(obtained.get(doc["context"]["id"]), doc)

    def test_uses_identity_comes_from_the_inventory(self):
        self.assertFalse([a for a in self.graph["edges"] if a["relationship"] == "USES_IDENTITY"])
        index = EntityIndex.from_file(self.graph["nodes"], self.model, self.graph["edges"])
        raw = json.loads((self.a / "raw" / "compute_inventory.json").read_text(encoding="utf-8"))
        ad = validate.load_adapters()["compute_inventory"]
        _, edges, pending = adapt.apply(ad, raw, index, self.model.version)
        self.assertEqual(len(edges), len(raw))
        self.assertEqual(pending, {})
        self.assertEqual({a["props"]["rule"] for a in edges}, {"compute_uses_identity_identity"})

    def test_discovery_answer_key_cites_the_ontology(self):
        g = json.loads((self.a / "discovery_answer_key.json").read_text(encoding="utf-8"))
        types, relationships = self.model.types, self.model.relationships
        for m in g["mappings"] + g["rediscovery"]["mappings"] + g["acceptable"]["mappings"]:
            self.assertIn(m["type"], types)
        for r in g["relationships"] + g["rediscovery"]["relationships"]:
            self.assertIn(r["from"], types)
            self.assertIn(r["to"], types)
        for r in g["acceptable"]["relationships"]:
            self.assertIn(r["relationship"], relationships)
        self.assertIn(g["rediscovery"]["remove"]["relationship"], relationships)
        source, rule = g["rediscovery"]["remove"]["rule"]
        self.assertIn(rule, [r["id"] for r in validate.load_adapters()[source]["relationships"]])

    def test_planted_defects(self):
        scenario = json.loads((self.a / "scenario.json").read_text(encoding="utf-8"))
        addresses = {n["id"] for n in self.graph["nodes"]
                     if n["type"] == "NetworkAddress" and n["props"]["value"] == scenario["ip"]}
        self.assertEqual(len(addresses), 2)  # the same IP in two networks is two addresses
        ip_owners = [a for a in self.graph["edges"] if a["relationship"] == "HAS_ADDRESS" and a["to"] in addresses]
        self.assertEqual(len(ip_owners), 4)  # three in the same network, one in another cloud
        with_image = {a["from"] for a in self.graph["edges"] if a["relationship"] == "RUNS_IMAGE"}
        images_with_repo = {a["from"] for a in self.graph["edges"] if a["relationship"] == "BUILT_FROM"}
        images = {a["to"] for a in self.graph["edges"] if a["relationship"] == "RUNS_IMAGE"}
        self.assertTrue(images - images_with_repo, "there should be an image without a repository")
        machines = {n["id"] for n in self.graph["nodes"] if n["type"] == "VirtualMachine"}
        self.assertFalse(machines & with_image, "a virtual machine has no known image")


class GeneratedNames(unittest.TestCase):
    """The generated files use none of the old data names of ontology/name_map.yaml."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dest = Path(cls.tmp.name)
        generate.generate(cls.dest)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_no_old_name_in_the_generated_files(self):
        old = old_data_names()
        self.assertIn("EnderecoRede", old)
        self.assertIn("contexto.alvo.id", old)
        found = set()
        for path in sorted(self.dest.rglob("*")):
            if path.suffix == ".json":
                found |= {(path.name, w) for w in words_of(json.loads(path.read_text(encoding="utf-8"))) if w in old}
            elif path.suffix == ".csv":
                with open(path, encoding="utf-8") as f:
                    found |= {(path.name, cell) for row in csv.reader(f) for cell in row if cell in old}
            if path.name in old or f"{path.name}/" in old:
                found.add((path.name, path.name))
        self.assertEqual(sorted(found), [])


def old_data_names():
    """Old names of types, relationships, properties, fact fields, indices, sources and values
    (only the ones that changed)."""
    m = yaml.safe_load((ONTOLOGY / "name_map.yaml").read_text(encoding="utf-8"))
    pairs = []
    for section in ("types", "relationships", "node_properties", "edge_properties", "fact_fields",
                    "indices", "sources", "spreadsheet_columns", "synthetic_files"):
        pairs += list(m[section].items())
    for group in m["values"].values():
        pairs += list(group.items())
    return {old for old, new in pairs if old != new}


def words_of(data, prefix=""):
    """Every key (also as a dotted path), every string value and the parts of a "prefix-..." value."""
    if isinstance(data, dict):
        for key, value in data.items():
            path = f"{prefix}{key}"
            yield key
            yield path
            yield from words_of(value, f"{path}.")
    elif isinstance(data, list):
        for item in data:
            yield from words_of(item, prefix)
    elif isinstance(data, str):
        yield data
        if "-" in data:
            yield data.split("-", 1)[0] + "-"


if __name__ == "__main__":
    unittest.main()
