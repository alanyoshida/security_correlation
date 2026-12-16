"""Every problem says where it is: a path that exists in the file, or the whole document."""
import copy
import unittest
from pathlib import Path

import yaml

from cogl import checks, language, model
from cogl.problems import Problem

DATA = Path(__file__).resolve().parent / "data"
EXAMPLE = DATA / "example"


def at_path(data, path):
    for step in path:
        data = data[step]
    return data


class Located(unittest.TestCase):
    def assert_located(self, data, problems):
        self.assertTrue(problems, "expected at least one problem")
        for problem in problems:
            with self.subTest(problem=str(problem)):
                self.assertIsInstance(problem, Problem)
                if problem.target == "document":
                    continue
                if problem.target == "key":
                    self.assertIn(problem.path[-1], at_path(data, problem.path[:-1]))
                else:
                    at_path(data, problem.path)

    def ontology(self):
        return yaml.safe_load((DATA / "full_ontology.yaml").read_text(encoding="utf-8"))

    def test_shape_problems(self):
        data = self.ontology()
        data["types"]["Zone"]["storge"] = "graph"
        data["types"]["Team"]["storage"] = "graph2"
        data["relationships"][2]["transitive"] = "sim"
        del data["relationships"][0]["to"]
        self.assert_located(data, language.check_shape(data, "ontology"))

    def test_meaning_problems(self):
        data = self.ontology()
        data["types"]["Server"]["is_a"] = "Ghost"
        data["types"]["Bucket"]["mixins"] = ["Zone"]
        data["types"]["Team"].pop("storage")
        data["types"]["Asset"]["attributes"]["tier"]["range"] = "Tir"
        data["types"]["Bucket"]["unique_keys"] = {"k": ["nope"]}
        data["types"]["Asset"]["rules"][0]["postconditions"]["slot_conditions"] = {"colour": {"required": True}}
        data["relationships"][1]["from"] = ["Ghost"]
        data["relationships"].append(copy.deepcopy(data["relationships"][0]))
        self.assert_located(data, language.check_meaning(data))

    def test_cycle_problem(self):
        data = self.ontology()
        data["types"]["Asset"]["is_a"] = "Server"
        self.assert_located(data, language.check_meaning(data))

    def test_pattern_and_adapter_problems(self):
        m = model.load(EXAMPLE)
        pattern = yaml.safe_load((EXAMPLE / "patterns" / "T1078.004.yaml").read_text(encoding="utf-8"))
        pattern["hops"][1]["relationship"] = "NOPE"
        pattern["hops"][2]["starts_from"] = ["identity", "later"]
        pattern["facts"][0]["target"] = "nowhere"
        self.assert_located(pattern, checks.validate_pattern(m, pattern, "T1078.004.yaml"))
        adapter = yaml.safe_load((EXAMPLE / "adapters" / "tenable_vm.yaml").read_text(encoding="utf-8"))
        adapter["entities"]["machine"]["type"] = "Ghost"
        adapter["entities"]["image"]["normalization"]["value"] = "nope"
        adapter["fact"]["target"] = ["machine", "nowhere"]
        self.assert_located(adapter, checks.validate_adapter(m, adapter, "tenable_vm.yaml"))

    def test_adapter_scope(self):
        m = model.load(EXAMPLE)
        adapter = yaml.safe_load((EXAMPLE / "adapters" / "tenable_vm.yaml").read_text(encoding="utf-8"))
        adapter["entities"]["machine"]["scope"] = {"field": "cloud.account.id", "value": "identity", "key": "last_segment"}
        self.assertEqual(checks.validate_adapter(m, adapter, "tenable_vm.yaml"), [])
        bad = copy.deepcopy(adapter)
        bad["entities"]["machine"]["scope"].update(value="nope", key="arn_suffix")
        found = [str(p) for p in checks.validate_adapter(m, bad, "tenable_vm.yaml")]
        self.assertTrue(any("unknown value normalization nope in scope" in p for p in found), found)
        self.assertTrue(any("unknown key normalization arn_suffix in scope" in p for p in found), found)
        self.assert_located(bad, checks.validate_adapter(m, bad, "tenable_vm.yaml"))
        image = copy.deepcopy(adapter)  # an Image is not LOCATED_IN anything
        image["entities"]["image"]["scope"] = {"field": "cloud.account.id", "value": "identity", "key": "last_segment"}
        self.assertTrue(any("cannot be LOCATED_IN" in str(p) for p in checks.validate_adapter(m, image, "tenable_vm.yaml")))
        missing = copy.deepcopy(adapter)
        del missing["entities"]["machine"]["scope"]["key"]
        self.assertTrue(checks.validate_adapter(m, missing, "tenable_vm.yaml"))

    def test_adapter_actor(self):
        m = model.load(EXAMPLE)
        adapter = yaml.safe_load((EXAMPLE / "adapters" / "tenable_vm.yaml").read_text(encoding="utf-8"))
        adapter["fact"]["actor"] = "image"
        self.assertEqual(checks.validate_adapter(m, adapter, "tenable_vm.yaml"), [])
        adapter["fact"]["actor"] = "usuario"
        found = checks.validate_adapter(m, adapter, "tenable_vm.yaml")
        self.assertTrue(any("fact.actor names a nonexistent entity usuario" in str(p) for p in found), found)
        self.assert_located(adapter, found)

    def test_adapter_address(self):
        """An entity resolved by address and instant: declared instead of normalization, on a type that holds
        addresses, without scope, with an external type kept in the graph."""
        m = model.load(EXAMPLE)
        adapter = yaml.safe_load((EXAMPLE / "adapters" / "tenable_vm.yaml").read_text(encoding="utf-8"))
        machine = adapter["entities"]["machine"]
        del machine["normalization"]
        machine.update(field="host.ip", address={"network": "network", "at": "@timestamp", "external": "Image"})
        self.assertEqual(checks.validate_adapter(m, adapter, "tenable_vm.yaml"), [])
        cases = {
            "declare exactly one of normalization, address, fixed, create": lambda e: e.update(
                normalization={"value": "identity", "key": "id"}),
            "Identity does not hold addresses": lambda e: e.update(type="Identity"),
            "address and scope cannot go together": lambda e: e.update(
                scope={"field": "cloud.account.id", "value": "identity", "key": "last_segment"}),
            "external type InfraVulnerability is not a graph entity": lambda e: e["address"].update(
                external="InfraVulnerability"),
            "unknown external type Nowhere": lambda e: e["address"].update(external="Nowhere"),
        }
        for message, change in cases.items():
            with self.subTest(message):
                bad = copy.deepcopy(adapter)
                change(bad["entities"]["machine"])
                found = checks.validate_adapter(m, bad, "tenable_vm.yaml")
                self.assertTrue(any(message in str(p) for p in found), found)
                self.assert_located(bad, found)
        neither = copy.deepcopy(adapter)
        del neither["entities"]["machine"]["address"]
        self.assertTrue(any("declare exactly one of" in str(p)
                            for p in checks.validate_adapter(m, neither, "tenable_vm.yaml")))
        missing = copy.deepcopy(adapter)
        del missing["entities"]["machine"]["address"]["at"]
        self.assertTrue(checks.validate_adapter(m, missing, "tenable_vm.yaml"))

    def exposure_model(self):
        """The example with an Internet type (fixed key) and EXPOSES, as the project's ontology has them."""
        import tempfile
        folder = Path(tempfile.mkdtemp())
        text = (EXAMPLE / "ontology.yaml").read_text(encoding="utf-8")
        text = text.replace("types:\n", "types:\n  Internet:\n    storage: graph\n    key: fixed_id\n"
                            "    attributes:\n      name: {required: true}\n", 1)
        text = text.replace("  - name: HAS_ADDRESS\n", "  - name: EXPOSES\n    from: [Internet]\n    to: [Resource]\n"
                            "    attributes:\n      port: {}\n      protocol: {}\n  - name: HAS_ADDRESS\n", 1)
        (folder / "ontology.yaml").write_text(text, encoding="utf-8")
        return model.load(folder)

    def test_adapter_fixed_create_until_and_properties(self):
        """openspec/changes/exposure-adapters: a fixed entity, an entity created from the document, and until and
        attributes on a rule."""
        m = self.exposure_model()
        adapter = {
            "source": "cloud_exposure", "index": "raw-cloud_exposure", "description": "Exposure.",
            "entities": {
                "internet": {"type": "Internet", "fixed": "internet"},
                "machine": {"field": "instance.arn", "type": "VirtualMachine",
                            "create": {"attributes": {"name": "instance.name",
                                                      "environment": {"field": "env", "values": {"p": "prod"}}}}},
            },
            "relationships": [{"id": "internet_exposes", "from": "internet", "relationship": "EXPOSES",
                               "to": "machine", "since": "added_at", "until": "removed_at",
                               "attributes": {"port": "from_port", "protocol": "ip_protocol"}}],
        }
        self.assertEqual(checks.validate_adapter(m, adapter, "cloud_exposure.yaml"), [])
        entity = lambda name: lambda a: a["entities"][name]
        rule = lambda a: a["relationships"][0]
        cases = {
            "declare exactly one of normalization, address, fixed, create (found normalization, create)":
                lambda a: entity("machine")(a).update(normalization={"value": "identity", "key": "id"}),
            "VirtualMachine has no fixed key, so it cannot be fixed (allowed: Internet)":
                lambda a: a["entities"].update(other={"type": "VirtualMachine", "fixed": "x"}),
            "a fixed entity has no field": lambda a: entity("internet")(a).update(field="x"),
            "field is required unless the entity is fixed": lambda a: entity("machine")(a).pop("field"),
            "VirtualMachine has no attribute region":
                lambda a: entity("machine")(a)["create"]["attributes"].update(region="r"),
            "create must read the required attribute name of VirtualMachine":
                lambda a: entity("machine")(a)["create"]["attributes"].pop("name"),
            "until and summary cannot go together": lambda a: rule(a).update(
                summary={"by": {"port": "from_port"}, "count": "n"}),
            "attribute source is reserved": lambda a: rule(a)["attributes"].update(source="x"),
            "EXPOSES has no attribute opened": lambda a: rule(a)["attributes"].update(opened="x"),
        }
        for message, change in cases.items():
            with self.subTest(message):
                bad = copy.deepcopy(adapter)
                change(bad)
                found = checks.validate_adapter(m, bad, "cloud_exposure.yaml")
                self.assertTrue(any(message in str(p) for p in found), found)

    def test_adapter_links_title_and_summary(self):
        m = model.load(EXAMPLE)
        adapter = yaml.safe_load((EXAMPLE / "adapters" / "tenable_vm.yaml").read_text(encoding="utf-8"))
        adapter["fact"].update(links={"image": "image"}, title="{plugin.name} em {asset.name}")
        adapter["relationships"] = [{
            "id": "machine_runs_image", "from": "machine", "relationship": "RUNS_IMAGE", "to": "image",
            "since": "@timestamp", "summary": {"until": "@timestamp", "by": {"port": "port"}, "count": "scans",
                                               "sum": {"bytes": "bytes"}}}]
        self.assertEqual(checks.validate_adapter(m, adapter, "tenable_vm.yaml"), [])
        bad = copy.deepcopy(adapter)
        bad["fact"]["links"]["peer"] = "usuario"
        found = checks.validate_adapter(m, bad, "tenable_vm.yaml")
        self.assertTrue(any("fact.links.peer names a nonexistent entity usuario" in str(p) for p in found), found)
        self.assert_located(bad, found)
        for key in ("by", "count"):
            with self.subTest(key):
                bad = copy.deepcopy(adapter)
                del bad["relationships"][0]["summary"][key]
                self.assertTrue(checks.validate_adapter(m, bad, "tenable_vm.yaml"))

    def test_event_log_without_graph_edges(self):
        """A log of events (fact with actor) keeps the pair in the fact; other adapters may create edges."""
        m = model.load(EXAMPLE)
        rule = {"id": "machine_runs_image_image", "from": "machine", "relationship": "RUNS_IMAGE", "to": "image",
                "since": "@timestamp", "proposal": None}
        findings = yaml.safe_load((EXAMPLE / "adapters" / "tenable_vm.yaml").read_text(encoding="utf-8"))
        findings["relationships"] = [rule]
        self.assertFalse(checks.is_event_log(findings))
        self.assertEqual(checks.validate_adapter(m, findings, "tenable_vm.yaml"), [])
        events = copy.deepcopy(findings)
        events["fact"]["actor"] = "image"
        self.assertTrue(checks.is_event_log(events))
        found = checks.validate_adapter(m, events, "tenable_vm.yaml")
        self.assertTrue(any("a log of events (fact with actor) does not create graph edges" in str(p) for p in found),
                        found)
        self.assert_located(events, found)
        events["relationships"] = []
        self.assertEqual(checks.validate_adapter(m, events, "tenable_vm.yaml"), [])
        inventory = yaml.safe_load((EXAMPLE / "adapters" / "compute_inventory.yaml").read_text(encoding="utf-8"))
        self.assertFalse(checks.is_event_log(inventory))
        self.assertEqual(checks.validate_adapter(m, inventory, "compute_inventory.yaml"), [])

    def test_facts_window(self):
        m = model.load(EXAMPLE)
        pattern = yaml.safe_load((EXAMPLE / "patterns" / "T1078.004.yaml").read_text(encoding="utf-8"))
        pattern["facts"][0]["within"] = "P1D"
        self.assertEqual(checks.validate_pattern(m, pattern, "T1078.004.yaml"), [])
        pattern["facts"][0]["within"] = "um dia"
        found = checks.validate_pattern(m, pattern, "T1078.004.yaml")
        self.assertEqual(len(found), 1)
        self.assertIn("within: 'um dia' is not a duration", str(found[0]))
        self.assertEqual(found[0].path, ("facts", 0, "within"))
        self.assert_located(pattern, found)

    def test_yaml_error_has_a_line(self):
        _, found = language.check_text("types:\n  Zone: [\n")
        self.assertEqual(found[0].target, "document")
        self.assertIsNotNone(found[0].line)

    def test_text_is_unchanged(self):
        problem = Problem("type Zone: storge: unknown key", ("types", "Zone", "storge"), "key")
        self.assertEqual(problem, "type Zone: storge: unknown key")
        self.assertEqual(problem.with_prefix("f.yaml: ").path, ("types", "Zone", "storge"))


if __name__ == "__main__":
    unittest.main()
