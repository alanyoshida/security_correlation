"""Normalizations, adapter validation and adapter application (without stores)."""
import copy
import unittest

from context import adapt
from context.adapt import EntityIndex
from ontology import normalizations as n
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

    def test_lowercase_and_identity(self):
        self.assertEqual(n.lowercase("ARN:AWS:X"), "arn:aws:x")
        self.assertEqual(n.identity("Ab"), "Ab")
        self.assertEqual(n.apply_value("identidade", 222222222201), "222222222201")
        self.assertIsNone(n.apply_value("identidade", None))

    def test_keys(self):
        e = {"id": "arn:aws:ec2:sa-east-1:1:instance/i-0Abc", "nome": "bastion"}
        self.assertEqual(n.key_id(e), e["id"])
        self.assertEqual(n.key_id_lowercase(e), e["id"].lower())
        self.assertEqual(n.key_last_segment(e), "i-0Abc")
        self.assertEqual(n.key_last_segment({"id": "//x.googleapis.com/projects/p1"}), "p1")
        self.assertEqual(n.key_name(e), "bastion")

    def test_combinations_start_with_the_simplest(self):
        self.assertEqual(n.COMBINATIONS[0], ("identidade", "id"))
        self.assertEqual(len(n.COMBINATIONS), len(n.VALUE) * len(n.KEY))


class AdapterValidation(unittest.TestCase):
    def setUp(self):
        self.onto = validate.load_ontology()
        self.ad = copy.deepcopy(validate.load_adapters()["inventario_computacao"])

    def errors(self):
        return validate.validate_adapter(self.onto, self.ad, "adapters/teste.yaml")

    def test_project_adapters_are_valid(self):
        for source, ad in validate.load_adapters().items():
            self.assertEqual(validate.validate_adapter(self.onto, ad, source), [], source)

    def test_nonexistent_type(self):
        self.ad["entidades"]["computacao"]["tipo"] = "Maquina"
        e = self.errors()
        self.assertTrue(any("adapters/teste.yaml" in x and "compute_id" in x and "Maquina" in x for x in e), e)

    def test_incompatible_relationship(self):
        self.ad["relacoes"][0]["rel"] = "RODA_EM"   # RODA_EM goes from Workload to Cluster
        e = self.errors()
        self.assertTrue(any("usa_identidade" in x and "RODA_EM" in x for x in e), e)

    def test_unknown_normalization(self):
        self.ad["entidades"]["identidade"]["normalizacao"]["valor"] = "regex_livre"
        e = self.errors()
        self.assertTrue(any("principal" in x and "regex_livre" in x for x in e), e)

    def test_nonexistent_local_entity(self):
        self.ad["relacoes"][0]["para"] = "pessoa"
        self.assertTrue(any("pessoa" in x for x in self.errors()))

    def test_facts_relationship_does_not_become_an_edge(self):
        self.ad["relacoes"][0]["rel"] = "AFETA"
        self.assertTrue(any("facts relationship" in x for x in self.errors()))


class Application(unittest.TestCase):
    NODES = [
        {"id": "arn:aws:ec2:r:1:instance/i-01", "tipo": "MaquinaVirtual", "nome": "vm-a"},
        {"id": "arn:aws:iam::1:role/vm-a-role", "tipo": "IdentidadeDeWorkload", "nome": "vm-a-role"},
        {"id": "https://github.com/org/app", "tipo": "Repo", "nome": "app"},
        {"id": "arn:aws:ec2:r:2:instance/i-02", "tipo": "MaquinaVirtual", "nome": "dup"},
        {"id": "arn:aws:ec2:r:3:instance/i-03", "tipo": "MaquinaVirtual", "nome": "dup"},
    ]

    def setUp(self):
        self.onto = validate.load_ontology()
        self.index = EntityIndex(self.NODES, self.onto["tipos"])
        self.ad = {
            "fonte": "teste", "indice": "bruto-teste",
            "entidades": {
                "vm": {"campo": "host.id", "tipo": "Computacao", "normalizacao": {"valor": "identidade", "chave": "ultimo_segmento"}},
                "papel": {"campo": "host.role", "tipo": "Identidade", "normalizacao": {"valor": "identidade", "chave": "id"}},
                "por_nome": {"campo": "host.name", "tipo": "MaquinaVirtual", "normalizacao": {"valor": "identidade", "chave": "nome"}},
            },
            "fato": {"tipo": "VulnDeInfra", "id": "fid", "alvo": ["vm", "por_nome"],
                     "campos": {"titulo": "t", "contexto.estado": {"campo": "s", "valores": {"open": "aberto"}}},
                     "fixos": {"contexto.sintetico": True}},
            "relacoes": [{"id": "r1", "de": "vm", "rel": "USA_IDENTIDADE", "para": "papel", "desde": "visto"}],
        }

    def test_fact_and_edge(self):
        docs = [{"fid": "F1", "t": "x", "s": "open", "visto": "2026-01-02T00:00:00Z",
                 "host": {"id": "i-01", "role": "arn:aws:iam::1:role/vm-a-role"}}]
        facts, edges, pending = adapt.apply(self.ad, docs, self.index, "0.1.0")
        self.assertEqual(facts[0]["contexto"]["alvo"], {"id": self.NODES[0]["id"], "tipo": "MaquinaVirtual", "nome": "vm-a"})
        self.assertEqual(facts[0]["contexto"]["estado"], "aberto")
        self.assertEqual(facts[0]["contexto"]["fonte"], "teste")
        self.assertEqual(len(edges), 1)
        props = edges[0]["props"]
        self.assertEqual((props["fonte"], props["regra"], props["ontologia_versao"], props["desde"]),
                         ("teste", "r1", "0.1.0", "2026-01-02T00:00:00Z"))
        self.assertEqual(pending, {})

    def test_unmatched_value_becomes_pending(self):
        docs = [{"fid": "F2", "host": {"id": "i-99"}}]
        facts, edges, pending = adapt.apply(self.ad, docs, self.index, "0.1.0")
        self.assertNotIn("alvo", facts[0]["contexto"])
        self.assertEqual(pending, {"teste:host.id:sem_correspondencia": ["i-99"]})

    def test_ambiguous_value_is_not_chosen(self):
        docs = [{"fid": "F3", "host": {"name": "dup"}}]
        facts, _, pending = adapt.apply(self.ad, docs, self.index, "0.1.0")
        self.assertNotIn("alvo", facts[0]["contexto"])
        self.assertEqual(pending, {"teste:host.name:ambiguo": ["dup"]})

    def test_repeated_edge_keeps_the_earliest_start(self):
        base = {"host": {"id": "i-01", "role": "arn:aws:iam::1:role/vm-a-role"}}
        docs = [{**base, "fid": "a", "visto": "2026-03-01T00:00:00Z"}, {**base, "fid": "b", "visto": "2026-02-01T00:00:00Z"}]
        _, edges, _ = adapt.apply(self.ad, docs, self.index, "0.1.0")
        self.assertEqual([a["props"]["desde"] for a in edges], ["2026-02-01T00:00:00Z"])

    def test_trial_mark(self):
        docs = [{"fid": "F1", "host": {"id": "i-01", "role": "arn:aws:iam::1:role/vm-a-role"}}]
        facts, edges, _ = adapt.apply(self.ad, docs, self.index, "0.1.0",
                                            {"estado": "em_teste", "estado_carga": "em_teste", "proposta": "p1"})
        self.assertEqual((edges[0]["props"]["estado"], edges[0]["props"]["proposta"]), ("em_teste", "p1"))
        self.assertEqual((facts[0]["contexto"]["estado_carga"], facts[0]["contexto"]["proposta"]), ("em_teste", "p1"))


if __name__ == "__main__":
    unittest.main()
