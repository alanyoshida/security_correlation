"""Normalizations, adapter validation and adapter application (without stores)."""
import copy
import unittest

from context import adapt
from context.adapt import EntityIndex
from cogl import normalizations as n
from ontology import validate


class Normalizations(unittest.TestCase):
    def test_repo_url_in_the_three_formats(self):
        expected = "https://github.com/org-sintetica/api-checkout"
        for raw in ("org-sintetica/api-checkout", "git@github.com:org-sintetica/api-checkout.git",
                      "https://github.com/org-sintetica/api-checkout.git", "https://github.com/org-sintetica/api-checkout"):
            self.assertEqual(n.repo_url(raw), expected, raw)
        self.assertIsNone(n.repo_url("api-checkout"))

    def test_digest_without_prefix(self):
        d = "sha256:" + "a" * 64
        self.assertEqual(n.strip_digest_prefix(f"registro.exemplo.test/x@{d}"), d)
        self.assertEqual(n.strip_digest_prefix(d), d)
        self.assertIsNone(n.strip_digest_prefix("x:1.0"))
        role = "arn:aws:iam::222222222201:role/worker-conciliacao-role"
        self.assertEqual(n.assumed_role_arn("arn:aws:sts::222222222201:assumed-role/worker-conciliacao-role/sessao-1"),
                         role)
        self.assertEqual(n.assumed_role_arn(role), role)  # a role or user ARN is kept as it is
        self.assertIsNone(n.assumed_role_arn("worker-conciliacao-role"))

    def test_lowercase_and_identity(self):
        self.assertEqual(n.lowercase("ARN:AWS:X"), "arn:aws:x")
        self.assertEqual(n.identity("Ab"), "Ab")
        self.assertEqual(n.apply_value("identity", 222222222201), "222222222201")
        self.assertIsNone(n.apply_value("identity", None))

    def test_keys(self):
        e = {"id": "arn:aws:ec2:sa-east-1:1:instance/i-0Abc", "name": "bastion"}
        self.assertEqual(n.key_id(e), e["id"])
        self.assertEqual(n.key_id_lowercase(e), e["id"].lower())
        self.assertEqual(n.key_last_segment(e), "i-0Abc")
        self.assertEqual(n.key_last_segment({"id": "//x.googleapis.com/projects/p1"}), "p1")
        self.assertEqual(n.key_name(e), "bastion")

    def test_combinations_start_with_the_simplest(self):
        self.assertEqual(n.COMBINATIONS[0], ("identity", "id"))
        self.assertEqual(len(n.COMBINATIONS), len(n.VALUE) * len(n.KEY))


class AdapterValidation(unittest.TestCase):
    def setUp(self):
        self.model = validate.load_model()
        self.ad = copy.deepcopy(validate.load_adapters()["compute_inventory"])

    def errors(self):
        return validate.validate_adapter(self.model, self.ad, "adapters/test.yaml")

    def test_project_adapters_are_valid(self):
        for source, ad in validate.load_adapters().items():
            self.assertEqual(validate.validate_adapter(self.model, ad, source), [], source)

    def test_nonexistent_type(self):
        self.ad["entities"]["compute"]["type"] = "Machine"
        e = self.errors()
        self.assertTrue(any("adapters/test.yaml" in x and "compute_id" in x and "Machine" in x for x in e), e)

    def test_incompatible_relationship(self):
        self.ad["relationships"][0]["relationship"] = "RUNS_ON"   # RUNS_ON goes from Workload to Cluster
        e = self.errors()
        self.assertTrue(any("compute_uses_identity_identity" in x and "RUNS_ON" in x for x in e), e)

    def test_unknown_normalization(self):
        self.ad["entities"]["identity"]["normalization"]["value"] = "free_regex"
        e = self.errors()
        self.assertTrue(any("principal" in x and "free_regex" in x for x in e), e)

    def test_nonexistent_local_entity(self):
        self.ad["relationships"][0]["to"] = "person"
        self.assertTrue(any("person" in x for x in self.errors()))

    def test_facts_relationship_does_not_become_an_edge(self):
        self.ad["relationships"][0]["relationship"] = "AFFECTS"
        self.assertTrue(any("facts relationship" in x for x in self.errors()))

    def test_entity_of_a_fact_type(self):
        self.ad["entities"]["compute"]["type"] = "CodeFinding"
        self.assertTrue(any("CodeFinding is not a graph entity" in x for x in self.errors()))


class Application(unittest.TestCase):
    NODES = [
        {"id": "arn:aws:ec2:r:1:instance/i-01", "type": "VirtualMachine", "name": "vm-a"},
        {"id": "arn:aws:iam::1:role/vm-a-role", "type": "WorkloadIdentity", "name": "vm-a-role"},
        {"id": "https://github.com/org/app", "type": "Repository", "name": "app"},
        {"id": "arn:aws:ec2:r:2:instance/i-02", "type": "VirtualMachine", "name": "dup"},
        {"id": "arn:aws:ec2:r:3:instance/i-03", "type": "VirtualMachine", "name": "dup"},
    ]

    def setUp(self):
        self.model = validate.load_model()
        self.index = EntityIndex(self.NODES, self.model)
        self.ad = {
            "source": "test", "index": "raw-test",
            "entities": {
                "vm": {"field": "host.id", "type": "Compute", "normalization": {"value": "identity", "key": "last_segment"}},
                "role": {"field": "host.role", "type": "Identity", "normalization": {"value": "identity", "key": "id"}},
                "by_name": {"field": "host.name", "type": "VirtualMachine", "normalization": {"value": "identity", "key": "name"}},
            },
            "fact": {"type": "InfraVulnerability", "id": "fid", "target": ["vm", "by_name"],
                     "fields": {"title": "t", "context.state": {"field": "s", "values": {"open": "open"}}},
                     "fixed": {"context.synthetic": True}},
            "relationships": [{"id": "r1", "from": "vm", "relationship": "USES_IDENTITY", "to": "role", "since": "seen"}],
        }

    def test_the_adapter_follows_its_grammar(self):
        self.assertEqual(validate.validate_adapter(self.model, self.ad, "test"), [])

    def test_fact_and_edge(self):
        docs = [{"fid": "F1", "t": "x", "s": "open", "seen": "2026-01-02T00:00:00Z",
                 "host": {"id": "i-01", "role": "arn:aws:iam::1:role/vm-a-role"}}]
        facts, edges, pending = adapt.apply(self.ad, docs, self.index, "0.1.0")
        self.assertEqual(facts[0]["context"]["target"], {"id": self.NODES[0]["id"], "type": "VirtualMachine", "name": "vm-a"})
        self.assertEqual(facts[0]["context"]["state"], "open")
        self.assertEqual(facts[0]["context"]["source"], "test")
        self.assertEqual(len(edges), 1)
        self.assertEqual((edges[0]["from"], edges[0]["relationship"], edges[0]["to"]),
                         (self.NODES[0]["id"], "USES_IDENTITY", self.NODES[1]["id"]))
        props = edges[0]["props"]
        self.assertEqual((props["source"], props["rule"], props["ontology_version"], props["since"]),
                         ("test", "r1", "0.1.0", "2026-01-02T00:00:00Z"))
        self.assertEqual(pending, {})

    def test_fact_with_actor(self):
        # A data access: the target is what was touched, the actor who acted (openspec/changes/data-access-logs).
        ad = {**self.ad, "fact": {**self.ad["fact"], "type": "DataAccess", "target": ["vm"], "actor": "role"},
              "relationships": []}
        self.assertEqual(validate.validate_adapter(self.model, ad, "test"), [])
        docs = [{"fid": "A1", "host": {"id": "i-01", "role": "arn:aws:iam::1:role/vm-a-role"}},
                {"fid": "A2", "host": {"id": "i-01", "role": "arn:aws:iam::1:role/ghost"}}]
        facts, edges, pending = adapt.apply(ad, docs, self.index, "0.1.0")
        self.assertEqual(facts[0]["context"]["target"]["id"], self.NODES[0]["id"])
        self.assertEqual(facts[0]["context"]["actor"],
                         {"id": self.NODES[1]["id"], "type": "WorkloadIdentity", "name": "vm-a-role"})
        self.assertNotIn("actor", facts[1]["context"])
        self.assertEqual(facts[1]["context"]["target"]["id"], self.NODES[0]["id"])
        self.assertEqual(edges, [])
        self.assertEqual(pending, {"test:host.role:unmatched": ["arn:aws:iam::1:role/ghost"]})

    def test_unmatched_value_becomes_pending(self):
        docs = [{"fid": "F2", "host": {"id": "i-99"}}]
        facts, edges, pending = adapt.apply(self.ad, docs, self.index, "0.1.0")
        self.assertNotIn("target", facts[0]["context"])
        self.assertEqual(pending, {"test:host.id:unmatched": ["i-99"]})

    def test_ambiguous_value_is_not_chosen(self):
        docs = [{"fid": "F3", "host": {"name": "dup"}}]
        facts, _, pending = adapt.apply(self.ad, docs, self.index, "0.1.0")
        self.assertNotIn("target", facts[0]["context"])
        self.assertEqual(pending, {"test:host.name:ambiguous": ["dup"]})

    def test_repeated_edge_keeps_the_earliest_start(self):
        base = {"host": {"id": "i-01", "role": "arn:aws:iam::1:role/vm-a-role"}}
        docs = [{**base, "fid": "a", "seen": "2026-03-01T00:00:00Z"}, {**base, "fid": "b", "seen": "2026-02-01T00:00:00Z"}]
        _, edges, _ = adapt.apply(self.ad, docs, self.index, "0.1.0")
        self.assertEqual([a["props"]["since"] for a in edges], ["2026-02-01T00:00:00Z"])

    def test_trial_mark(self):
        docs = [{"fid": "F1", "host": {"id": "i-01", "role": "arn:aws:iam::1:role/vm-a-role"}}]
        facts, edges, _ = adapt.apply(self.ad, docs, self.index, "0.1.0", {"load_state": "in_trial", "proposal": "p1"})
        self.assertEqual((edges[0]["props"]["load_state"], edges[0]["props"]["proposal"]), ("in_trial", "p1"))
        self.assertEqual((facts[0]["context"]["load_state"], facts[0]["context"]["proposal"]), ("in_trial", "p1"))


if __name__ == "__main__":
    unittest.main()


class Scope(unittest.TestCase):
    """An entity resolved within the document's account or project (openspec/changes/adapter-scope-field)."""
    NODES = [
        {"id": "//cloudresourcemanager.googleapis.com/projects/a", "type": "Scope", "name": "a"},
        {"id": "//cloudresourcemanager.googleapis.com/projects/b", "type": "Scope", "name": "b"},
        {"id": "//compute.googleapis.com/projects/a/zones/z/instances/worker-01", "type": "VirtualMachine",
         "name": "worker-01"},
        {"id": "//compute.googleapis.com/projects/b/zones/z/instances/worker-01", "type": "VirtualMachine",
         "name": "worker-01"},
        {"id": "//compute.googleapis.com/projects/a/zones/z/instances/only-a", "type": "VirtualMachine",
         "name": "only-a"},
    ]
    LOCATED = [(NODES[2]["id"], NODES[0]["id"]), (NODES[3]["id"], NODES[1]["id"]), (NODES[4]["id"], NODES[0]["id"])]

    def setUp(self):
        self.model = validate.load_model()
        self.index = EntityIndex(self.NODES, self.model, self.LOCATED)
        self.ad = {
            "source": "t", "index": "raw-t",
            "entities": {"machine": {"field": "vm", "type": "VirtualMachine",
                                     "normalization": {"value": "identity", "key": "last_segment"},
                                     "scope": {"field": "project", "value": "identity", "key": "last_segment"}}},
            "fact": {"type": "InfraVulnerability", "id": "fid", "target": ["machine"]},
            "relationships": [],
        }

    def run_on(self, doc):
        facts, _, pending = adapt.apply(self.ad, [{"fid": "F", **doc}], self.index, "0.1.0")
        return (facts[0]["context"].get("target") or {}).get("id"), pending

    def test_grammar_and_meaning(self):
        self.assertEqual(validate.validate_adapter(self.model, self.ad, "t"), [])

    def test_same_name_in_two_projects_resolves_by_the_scope(self):
        self.assertEqual(self.run_on({"vm": "worker-01", "project": "b"})[0], self.NODES[3]["id"])
        target, pending = self.run_on({"vm": "worker-01"})  # without the scope field: ambiguous, as before
        self.assertIsNone(target)
        self.assertIn("t:vm:ambiguous", pending)

    def test_single_candidate_in_another_scope_is_left_pending(self):
        target, pending = self.run_on({"vm": "only-a", "project": "b"})
        self.assertIsNone(target)
        self.assertEqual(pending, {"t:vm:out_of_scope": ["only-a (scope b)"]})
        self.assertEqual(self.run_on({"vm": "only-a", "project": "a"})[0], self.NODES[4]["id"])


class Address(unittest.TestCase):
    """Entities resolved by address and instant (openspec/changes/adapter-time-resolution)."""

    def setUp(self):
        from ontology import validate
        self.model = validate.load_model()
        self.index = EntityIndex([{"id": "vm", "type": "VirtualMachine"}, {"id": "u", "type": "HumanIdentity"}],
                                 self.model, addresses=[("n/10.0.0.1", "vm", "2026-01-01T00:00:00Z", None),
                                                        ("n/10.0.0.2", "u", "2026-01-01T00:00:00Z", None)])
        self.ad = {"source": "firewall", "entities": {"host": {
            "field": "ip", "type": "Resource", "address": {"network": "net", "at": "@timestamp"}}},
            "fact": {"type": "Finding", "id": "id", "target": "host", "title": "{ip} em {rule.name}"},
            "relationships": []}

    def run_doc(self, **doc):
        return adapt.apply(self.ad, [{"id": "e1", "net": "n", "@timestamp": "2026-02-01T00:00:00Z", **doc}],
                           self.index, "0.1.0")

    def test_holder_before_its_time_and_of_another_type(self):
        facts, _, pending = self.run_doc(ip="10.0.0.1", **{"@timestamp": "2025-12-31T00:00:00Z"})
        self.assertNotIn("target", facts[0]["context"])
        self.assertEqual(pending, {"firewall:ip:no_holder": ["10.0.0.1"]})
        facts, _, _ = self.run_doc(ip="10.0.0.1")
        self.assertEqual(facts[0]["context"]["target"]["id"], "vm")
        _, _, pending = self.run_doc(ip="10.0.0.2")  # held by an identity, not a Resource
        self.assertEqual(pending, {"firewall:ip:no_holder": ["10.0.0.2"]})

    def test_outside_address_without_external_is_unmatched(self):
        facts, _, pending = self.run_doc(ip="203.0.113.9")
        self.assertEqual((pending, self.index.external), ({"firewall:ip:unmatched": ["203.0.113.9"]}, {}))
        _, _, pending = self.run_doc(ip="not-an-ip")
        self.assertEqual(pending, {"firewall:ip:unmatched": ["not-an-ip"]})

    def test_title_with_missing_field(self):
        facts, _, _ = self.run_doc(ip="10.0.0.1", rule={"name": "allow-web"})
        self.assertEqual(facts[0]["title"], "10.0.0.1 em allow-web")
        facts, _, _ = self.run_doc(ip="10.0.0.1")
        self.assertEqual(facts[0]["title"], "10.0.0.1 em ")


class CreatedAndFixed(unittest.TestCase):
    """Fixed entities, entities created from the document, and until and attributes on a rule
    (openspec/changes/exposure-adapters)."""

    def setUp(self):
        self.model = validate.load_model()
        self.index = EntityIndex([{"id": "vm", "type": "VirtualMachine", "name": "vm"}], self.model)
        self.ad = {"source": "cloud_exposure", "entities": {
            "internet": {"type": "Internet", "fixed": "internet"},
            "entry": {"field": "lb.arn", "type": "EntryPoint", "create": {"attributes": {
                "name": "lb.name", "kind": {"field": "lb.type", "values": {"application": "load_balancer"}}}}},
            "target": {"field": "target", "type": "Compute", "normalization": {"value": "identity", "key": "id"}}},
            "relationships": [
                {"id": "exposes", "from": "internet", "relationship": "EXPOSES", "to": "entry", "since": "added",
                 "until": "removed", "attributes": {"port": "from_port", "protocol": "proto", "opened_by": "sg"}},
                {"id": "routes", "from": "entry", "relationship": "ROUTES_TO", "to": "target", "since": "added"}]}

    def doc(self, **extra):
        return {"lb": {"arn": "arn:lb/1", "name": "lb-1", "type": "application"}, "target": "vm",
                "added": "2026-01-01T00:00:00Z", "from_port": 443, "proto": "tcp", "sg": "sg-1", **extra}

    def test_fixed_and_created_nodes_with_until_and_attributes(self):
        _, edges, pending = adapt.apply(self.ad, [self.doc(), self.doc(removed="")], self.index, "0.1.0")
        self.assertEqual(pending, {})
        self.assertEqual(self.index.created["internet"], {"id": "internet", "type": "Internet",
                                                          "props": {"name": "internet"}})
        self.assertEqual(self.index.created["arn:lb/1"]["props"],
                         {"name": "lb-1", "kind": "load_balancer", "source": "cloud_exposure"})
        exposes = [e for e in edges if e["relationship"] == "EXPOSES"]
        self.assertEqual(len(exposes), 1)  # the two documents are the same exposure
        props = exposes[0]["props"]
        self.assertEqual((exposes[0]["from"], exposes[0]["to"]), ("internet", "arn:lb/1"))
        self.assertEqual((props["port"], props["protocol"], props["opened_by"], props["until"], props["rule"]),
                         ("443", "tcp", "sg-1", None, "exposes"))
        self.assertIn(("arn:lb/1", "ROUTES_TO", "vm"), [(e["from"], e["relationship"], e["to"]) for e in edges])

    def test_closed_and_reopened_exposure(self):
        docs = [self.doc(removed="2026-02-01T00:00:00Z"), self.doc(added="2026-03-01T00:00:00Z")]
        _, edges, _ = adapt.apply(self.ad, docs, self.index, "0.1.0")
        exposes = sorted((e["props"]["since"], e["props"]["until"]) for e in edges if e["relationship"] == "EXPOSES")
        self.assertEqual(exposes, [("2026-01-01T00:00:00Z", "2026-02-01T00:00:00Z"), ("2026-03-01T00:00:00Z", None)])

    def test_missing_attribute_and_existing_node(self):
        _, edges, pending = adapt.apply(self.ad, [self.doc(lb={"arn": "arn:lb/2", "name": "x", "type": "network"})],
                                        self.index, "0.1.0")
        self.assertEqual(pending, {"cloud_exposure:lb.arn:missing_attribute": ["arn:lb/2 (kind)"]})
        self.assertNotIn("arn:lb/2", self.index.created)
        self.assertEqual(edges, [])
        _, edges, _ = adapt.apply(self.ad, [self.doc(lb={"arn": "vm", "name": "other", "type": "application"})],
                                  self.index, "0.1.0")
        self.assertNotIn("vm", self.index.created)  # the inventory node is used as it is
        self.assertEqual(self.index.touched["cloud_exposure"], {"vm"})
