import copy
import filecmp
import json
import tempfile
import unittest
from pathlib import Path

from context import adapt as adaptar
from context.adapt import IndiceDeEntidades
from ontology import validate as validar
from synthetic import generate as gerar


class Validador(unittest.TestCase):
    def setUp(self):
        self.onto = validar.carregar_ontologia()
        self.padrao = validar.carregar_padrao("T1071")

    def erros(self, padrao):
        return validar.validar_padrao(self.onto, padrao, "teste")

    def salto(self, padrao, id_):
        return next(s for s in padrao["saltos"] if s["id"] == id_)

    def test_ontologia_e_padroes_validos(self):
        _, padroes, erros = validar.validar_tudo()
        self.assertEqual(erros, [])
        self.assertGreaterEqual(len(padroes), 2)

    def test_relacao_inexistente(self):
        p = copy.deepcopy(self.padrao)
        self.salto(p, "repo")["relacao"] = "NAO_EXISTE"
        self.assertIn("relação desconhecida", self.erros(p)[0])

    def test_tipos_que_nao_encadeiam(self):
        p = copy.deepcopy(self.padrao)
        self.salto(p, "repo")["a_partir_de"] = "escopo"
        self.assertIn("parte de Imagem, mas 'escopo' chega em Escopo", self.erros(p)[0])

    def test_salto_que_aponta_para_frente(self):
        p = copy.deepcopy(self.padrao)
        self.salto(p, "escopo")["a_partir_de"] = "alcance"
        self.assertIn("inexistente ou posterior", self.erros(p)[0])

    def test_sentido_errado(self):
        p = copy.deepcopy(self.padrao)
        self.salto(p, "recurso")["sentido"] = "direto"
        self.assertTrue(any("'inicio' chega em EnderecoRede" in e for e in self.erros(p)))

    def test_fato_com_alvo_de_tipo_errado(self):
        p = copy.deepcopy(self.padrao)
        p["fatos"][0]["alvo"] = "bu"
        self.assertIn("busca por Recurso, mas 'bu' chega em BU", self.erros(p)[0])


class Gerador(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.a, cls.b = Path(cls.tmp.name, "a"), Path(cls.tmp.name, "b")
        gerar.gerar(cls.a)
        gerar.gerar(cls.b)
        cls.grafo = json.loads((cls.a / "grafo.json").read_text(encoding="utf-8"))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_deterministico(self):
        nomes = sorted(str(p.relative_to(self.a)) for p in self.a.rglob("*") if p.is_file())
        self.assertIn("brutos/fonte_x.json", nomes)
        _, diferentes, erros = filecmp.cmpfiles(self.a, self.b, nomes, shallow=False)
        self.assertEqual((diferentes, erros), ([], []))

    def test_segue_a_ontologia(self):
        onto = validar.carregar_ontologia()
        tipos = onto["tipos"]
        relacoes = {r["nome"]: r for r in onto["relacoes"]}
        tipo_do_no = {n["id"]: n["tipo"] for n in self.grafo["nos"]}
        for no in self.grafo["nos"]:
            self.assertIn(no["tipo"], tipos)
            self.assertFalse(tipos[no["tipo"]].get("abstrato"), f"{no['tipo']} é abstrato")
        for a in self.grafo["arestas"]:
            rel = relacoes[a["rel"]]
            self.assertTrue(validar.compativel(tipos, tipo_do_no[a["de"]], rel["de"]), a)
            self.assertTrue(validar.compativel(tipos, tipo_do_no[a["para"]], rel["para"]), a)
            self.assertIn("fonte", a["props"])
            self.assertIn("desde", a["props"])

    def test_alvos_dos_fatos_existem(self):
        ids = {n["id"] for n in self.grafo["nos"]}
        for doc in json.loads((self.a / "gabarito_achados.json").read_text(encoding="utf-8")):
            self.assertIn(doc["contexto"]["alvo"]["id"], ids)

    def test_adaptadores_reconstroem_os_achados(self):
        """As fontes brutas, passadas pelos adaptadores, voltam ao formato canônico sem diferença."""
        onto = validar.carregar_ontologia()
        indice = IndiceDeEntidades.de_arquivo(self.grafo["nos"], onto["tipos"])
        obtidos = {}
        for fonte, ad in validar.carregar_adaptadores().items():
            brutos = json.loads((self.a / "brutos" / f"{fonte}.json").read_text(encoding="utf-8"))
            for fato in adaptar.aplicar(ad, brutos, indice, onto["versao"])[0]:
                self.assertEqual(fato["contexto"].pop("fonte"), fonte)
                obtidos[fato["contexto"]["id"]] = fato
        esperados = json.loads((self.a / "gabarito_achados.json").read_text(encoding="utf-8"))
        self.assertEqual(len(obtidos), len(esperados))
        for doc in esperados:
            self.assertEqual(obtidos.get(doc["contexto"]["id"]), doc)

    def test_usa_identidade_vem_do_inventario(self):
        self.assertFalse([a for a in self.grafo["arestas"] if a["rel"] == "USA_IDENTIDADE"])
        onto = validar.carregar_ontologia()
        indice = IndiceDeEntidades.de_arquivo(self.grafo["nos"], onto["tipos"])
        brutos = json.loads((self.a / "brutos" / "inventario_computacao.json").read_text(encoding="utf-8"))
        ad = validar.carregar_adaptadores()["inventario_computacao"]
        _, arestas, pendencias = adaptar.aplicar(ad, brutos, indice, onto["versao"])
        self.assertEqual(len(arestas), len(brutos))
        self.assertEqual(pendencias, {})
        self.assertEqual({a["props"]["regra"] for a in arestas}, {"usa_identidade"})

    def test_gabarito_da_descoberta_cita_a_ontologia(self):
        onto = validar.carregar_ontologia()
        g = json.loads((self.a / "descoberta_gabarito.json").read_text(encoding="utf-8"))
        relacoes = {r["nome"] for r in onto["relacoes"]}
        for m in g["mapeamentos"] + g["redescoberta"]["mapeamentos"] + g["aceitaveis"]["mapeamentos"]:
            self.assertIn(m["tipo"], onto["tipos"])
        for r in g["relacoes"] + g["redescoberta"]["relacoes"]:
            self.assertIn(r["de"], onto["tipos"])
            self.assertIn(r["para"], onto["tipos"])
            if r["especie"] == "regra":
                self.assertIn(r["rel"], relacoes)
        self.assertIn(g["redescoberta"]["remover"]["relacao"], relacoes)

    def test_defeitos_plantados(self):
        cenario = json.loads((self.a / "cenario.json").read_text(encoding="utf-8"))
        enderecos = {n["id"] for n in self.grafo["nos"]
                     if n["tipo"] == "EnderecoRede" and n["props"]["valor"] == cenario["ip"]}
        self.assertEqual(len(enderecos), 2)  # o mesmo IP em duas redes são dois endereços
        donos_do_ip = [a for a in self.grafo["arestas"] if a["rel"] == "TEM_ENDERECO" and a["para"] in enderecos]
        self.assertEqual(len(donos_do_ip), 4)  # três na mesma rede, um em outra cloud
        com_imagem = {a["de"] for a in self.grafo["arestas"] if a["rel"] == "EXECUTA"}
        imagens_com_repo = {a["de"] for a in self.grafo["arestas"] if a["rel"] == "CONSTRUIDA_DE"}
        imagens = {a["para"] for a in self.grafo["arestas"] if a["rel"] == "EXECUTA"}
        self.assertTrue(imagens - imagens_com_repo, "deveria haver imagem sem repositório")
        maquinas = {n["id"] for n in self.grafo["nos"] if n["tipo"] == "MaquinaVirtual"}
        self.assertFalse(maquinas & com_imagem, "máquina virtual não tem imagem conhecida")


if __name__ == "__main__":
    unittest.main()
