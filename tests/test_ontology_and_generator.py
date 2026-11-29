import copy
import filecmp
import json
import tempfile
import unittest
from pathlib import Path

from context import adapt
from context.adapt import EntityIndex
from ontology import validate
from synthetic import generate


class Validator(unittest.TestCase):
    def setUp(self):
        self.onto = validate.load_ontology()
        self.pattern = validate.load_pattern("T1071")

    def errors(self, pattern):
        return validate.validate_pattern(self.onto, pattern, "teste")

    def hop(self, pattern, id_):
        return next(s for s in pattern["saltos"] if s["id"] == id_)

    def test_valid_ontology_and_patterns(self):
        _, patterns, errors = validate.validate_all()
        self.assertEqual(errors, [])
        self.assertGreaterEqual(len(patterns), 2)

    def test_nonexistent_relationship(self):
        p = copy.deepcopy(self.pattern)
        self.hop(p, "repo")["relacao"] = "NAO_EXISTE"
        self.assertIn("unknown relationship", self.errors(p)[0])

    def test_types_that_do_not_chain(self):
        p = copy.deepcopy(self.pattern)
        self.hop(p, "repo")["a_partir_de"] = "escopo"
        self.assertIn("starts from Imagem, but 'escopo' arrives at Escopo", self.errors(p)[0])

    def test_hop_that_points_forward(self):
        p = copy.deepcopy(self.pattern)
        self.hop(p, "escopo")["a_partir_de"] = "alcance"
        self.assertIn("nonexistent or later", self.errors(p)[0])

    def test_wrong_direction(self):
        p = copy.deepcopy(self.pattern)
        self.hop(p, "recurso")["sentido"] = "direto"
        self.assertTrue(any("'inicio' arrives at EnderecoRede" in e for e in self.errors(p)))

    def test_fact_with_target_of_wrong_type(self):
        p = copy.deepcopy(self.pattern)
        p["fatos"][0]["alvo"] = "bu"
        self.assertIn("looks for Recurso, but 'bu' arrives at BU", self.errors(p)[0])


class Generator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.a, cls.b = Path(cls.tmp.name, "a"), Path(cls.tmp.name, "b")
        generate.generate(cls.a)
        generate.generate(cls.b)
        cls.graph = json.loads((cls.a / "grafo.json").read_text(encoding="utf-8"))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_deterministic(self):
        names = sorted(str(p.relative_to(self.a)) for p in self.a.rglob("*") if p.is_file())
        self.assertIn("brutos/fonte_x.json", names)
        _, different, errors = filecmp.cmpfiles(self.a, self.b, names, shallow=False)
        self.assertEqual((different, errors), ([], []))

    def test_follows_the_ontology(self):
        onto = validate.load_ontology()
        types = onto["tipos"]
        relationships = {r["nome"]: r for r in onto["relacoes"]}
        type_of_node = {n["id"]: n["tipo"] for n in self.graph["nos"]}
        for node in self.graph["nos"]:
            self.assertIn(node["tipo"], types)
            self.assertFalse(types[node["tipo"]].get("abstrato"), f"{node['tipo']} is abstract")
        for a in self.graph["arestas"]:
            rel = relationships[a["rel"]]
            self.assertTrue(validate.compatible(types, type_of_node[a["de"]], rel["de"]), a)
            self.assertTrue(validate.compatible(types, type_of_node[a["para"]], rel["para"]), a)
            self.assertIn("fonte", a["props"])
            self.assertIn("desde", a["props"])

    def test_fact_targets_exist(self):
        ids = {n["id"] for n in self.graph["nos"]}
        for doc in json.loads((self.a / "gabarito_achados.json").read_text(encoding="utf-8")):
            self.assertIn(doc["contexto"]["alvo"]["id"], ids)

    def test_adapters_rebuild_the_findings(self):
        """The raw sources, passed through the adapters, return to the canonical format with no difference."""
        onto = validate.load_ontology()
        index = EntityIndex.from_file(self.graph["nos"], onto["tipos"])
        obtained = {}
        for source, ad in validate.load_adapters().items():
            raw = json.loads((self.a / "brutos" / f"{source}.json").read_text(encoding="utf-8"))
            for fact in adapt.apply(ad, raw, index, onto["versao"])[0]:
                self.assertEqual(fact["contexto"].pop("fonte"), source)
                obtained[fact["contexto"]["id"]] = fact
        expected = json.loads((self.a / "gabarito_achados.json").read_text(encoding="utf-8"))
        self.assertEqual(len(obtained), len(expected))
        for doc in expected:
            self.assertEqual(obtained.get(doc["contexto"]["id"]), doc)

    def test_usa_identidade_comes_from_the_inventory(self):
        self.assertFalse([a for a in self.graph["arestas"] if a["rel"] == "USA_IDENTIDADE"])
        onto = validate.load_ontology()
        index = EntityIndex.from_file(self.graph["nos"], onto["tipos"])
        raw = json.loads((self.a / "brutos" / "inventario_computacao.json").read_text(encoding="utf-8"))
        ad = validate.load_adapters()["inventario_computacao"]
        _, edges, pending = adapt.apply(ad, raw, index, onto["versao"])
        self.assertEqual(len(edges), len(raw))
        self.assertEqual(pending, {})
        self.assertEqual({a["props"]["regra"] for a in edges}, {"usa_identidade"})

    def test_discovery_answer_key_cites_the_ontology(self):
        onto = validate.load_ontology()
        g = json.loads((self.a / "descoberta_gabarito.json").read_text(encoding="utf-8"))
        relationships = {r["nome"] for r in onto["relacoes"]}
        for m in g["mapeamentos"] + g["redescoberta"]["mapeamentos"] + g["aceitaveis"]["mapeamentos"]:
            self.assertIn(m["tipo"], onto["tipos"])
        for r in g["relacoes"] + g["redescoberta"]["relacoes"]:
            self.assertIn(r["de"], onto["tipos"])
            self.assertIn(r["para"], onto["tipos"])
            if r["especie"] == "regra":
                self.assertIn(r["rel"], relationships)
        self.assertIn(g["redescoberta"]["remover"]["relacao"], relationships)

    def test_planted_defects(self):
        scenario = json.loads((self.a / "cenario.json").read_text(encoding="utf-8"))
        addresses = {n["id"] for n in self.graph["nos"]
                     if n["tipo"] == "EnderecoRede" and n["props"]["valor"] == scenario["ip"]}
        self.assertEqual(len(addresses), 2)  # the same IP in two networks is two addresses
        ip_owners = [a for a in self.graph["arestas"] if a["rel"] == "TEM_ENDERECO" and a["para"] in addresses]
        self.assertEqual(len(ip_owners), 4)  # three in the same network, one in another cloud
        with_image = {a["de"] for a in self.graph["arestas"] if a["rel"] == "EXECUTA"}
        images_with_repo = {a["de"] for a in self.graph["arestas"] if a["rel"] == "CONSTRUIDA_DE"}
        images = {a["para"] for a in self.graph["arestas"] if a["rel"] == "EXECUTA"}
        self.assertTrue(images - images_with_repo, "there should be an image without a repository")
        machines = {n["id"] for n in self.graph["nos"] if n["tipo"] == "MaquinaVirtual"}
        self.assertFalse(machines & with_image, "a virtual machine has no known image")


if __name__ == "__main__":
    unittest.main()
