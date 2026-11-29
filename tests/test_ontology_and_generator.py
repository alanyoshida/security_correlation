import copy
import filecmp
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from context import adapt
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
