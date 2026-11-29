"""Descoberta, teste isolado e aprovação contra os armazenamentos locais.

Precisa do Neo4j e do Elasticsearch carregados (python3 -m context.load); é pulado sem eles.
A classe CicloNaCopia recarrega os bancos com uma cópia da ontologia e restaura o estado
normal no fim.
"""
import filecmp
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from context.adapt import IndiceDeEntidades
from context.stores import ErroDeArmazenamento, Fatos, Grafo
from context.load import carregar
from context.tools import buscar_fatos, percorrer
from context.investigate import investigar
from discovery import __main__ as cli
from discovery import decision as decisao, mappings as mapeamentos, profile as perfil, trial as teste
from discovery.evaluate import preparar_copia
from discovery.discover import descobrir
from discovery.workspace import Espaco, limites
from ontology import validate as validar

RAIZ = Path(__file__).resolve().parent.parent
ORIGEM = RAIZ / "data" / "synthetic"
REVISOR = "Ana Revisora <ana@exemplo.test>"


def armazenamentos():
    grafo, fatos = Grafo(), Fatos()
    try:
        grafo.cypher("RETURN 1")
        fatos.chamar("GET", "bruto-fonte_x/_count")
    except ErroDeArmazenamento as erro:
        raise unittest.SkipTest(f"armazenamentos indisponíveis ou sem fontes brutas: {erro}")
    if not (ORIGEM / "descoberta_gabarito.json").exists():
        raise unittest.SkipTest("dados sintéticos não gerados")
    return grafo, fatos


def contagem(grafo, fatos):
    g = grafo.cypher("MATCH (n:Entidade) WITH count(n) AS n MATCH ()-[r]->() RETURN n, count(r) AS r")[0]
    return g, {i: fatos.chamar("GET", f"{i}/_count")["count"] for i in ("achados", "incidentes", "riscos")}


def ids(linhas):
    return sorted(l["no"]["id"] for l in linhas)


class Descoberta(unittest.TestCase):
    """Sobre o estado normal dos bancos, sem alterá-lo."""

    @classmethod
    def setUpClass(cls):
        cls.grafo, cls.fatos = armazenamentos()
        cls.onto = validar.carregar_ontologia()
        cls.limites = limites()
        cls.indice = IndiceDeEntidades.do_grafo(cls.grafo, cls.onto["tipos"])
        cls.perfis = {f: perfil.perfilar(cls.fatos, f"bruto-{f}", cls.limites)[0] for f in ("tenable_vm", "fonte_x")}

    def classe(self, fonte, campo, ja=()):
        return mapeamentos.classificar(self.perfis[fonte][campo], self.indice, self.onto["tipos"], self.limites, ja)

    def test_perfil(self):
        self.assertEqual(self.perfis["tenable_vm"]["asset.cloud.instance_id"]["forma"], "id_instancia_aws")
        self.assertEqual(self.perfis["fonte_x"]["tier"]["distintos"], 2)
        self.assertEqual(perfil.perfilar(self.fatos, "bruto-fonte_x", self.limites)[0], self.perfis["fonte_x"])

    def test_baixa_cardinalidade_e_descartada(self):
        r = self.classe("fonte_x", "tier")
        self.assertEqual(r["classe"], mapeamentos.CARDINALIDADE)
        self.assertIn("2 valores distintos", r["motivo"])

    def test_casamento_por_normalizacao(self):
        r = self.classe("tenable_vm", "asset.cloud.instance_id")
        self.assertEqual((r["classe"], r["medida"]["tipo"], r["medida"]["chave"]),
                         (mapeamentos.PROPOSTA, "MaquinaVirtual", "ultimo_segmento"))
        amostra = self.perfis["tenable_vm"]["asset.cloud.instance_id"]["valores"][0]
        self.assertEqual(self.indice.candidatos(amostra, "identidade", "id", "MaquinaVirtual"), [])
        self.assertEqual(self.classe("tenable_vm", "asset.ipv4")["classe"], mapeamentos.VALORES_AMBIGUOS)

    def test_decisao_de_mapeamento(self):
        r = self.classe("fonte_x", "hx_ref")
        self.assertEqual((r["classe"], r["medida"]["tipo"], r["medida"]["valor"]),
                         (mapeamentos.PROPOSTA, "Computacao", "minusculas"))
        r = self.classe("fonte_x", "nm")
        self.assertEqual(r["classe"], mapeamentos.AMBIGUO)
        self.assertTrue({"Repo", "Workload"} <= set(r["tipos"]))
        self.assertEqual(self.classe("tenable_vm", "asset.uuid")["classe"], mapeamentos.SEM_CASAMENTO)
        self.assertEqual(self.classe("tenable_vm", "asset.cloud.instance_id", {"asset.cloud.instance_id"})["classe"],
                         mapeamentos.JA_MAPEADO)

    def test_relacao_nova_da_fonte_x_e_nao_escreve(self):
        antes = contagem(self.grafo, self.fatos)
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copytree(RAIZ / "ontology", Path(tmp) / "ontology")
            relatorio, geradas = descobrir(Espaco(tmp), self.grafo, self.fatos, gravar=False)
        self.assertEqual(contagem(self.grafo, self.fatos), antes)
        rel = next(p for p in geradas if p["fonte"] == "fonte_x" and p["especie"] == "relacao_nova")
        self.assertEqual((rel["de"]["tipo"], rel["para"]["tipo"]), ("Computacao", "Banco"))
        self.assertEqual(rel["evidencia"]["tipos_observados"]["de"], ["Funcao", "Workload"])
        self.assertEqual(rel["evidencia"]["suporte"], 36)
        self.assertEqual(rel["evidencia"]["cardinalidade"]["rotulo"], "muitos_para_um")
        self.assertEqual(len(rel["depende_de"]), 2)
        self.assertTrue(rel["nome_provisorio"])

    def test_duas_descobertas_gravam_arquivos_identicos(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            for d in (a, b):
                shutil.copytree(RAIZ / "ontology", Path(d) / "ontology")
                descobrir(Espaco(d), self.grafo, self.fatos)
            nomes = sorted(str(p.relative_to(Path(a) / "proposals")) for p in (Path(a) / "proposals").rglob("*.yaml"))
            self.assertTrue(nomes)
            _, dif, erro = filecmp.cmpfiles(Path(a) / "proposals", Path(b) / "proposals", nomes, shallow=False)
            self.assertEqual((dif, erro), ([], []))


class CicloNaCopia(unittest.TestCase):
    """Na cópia da avaliação: USA_IDENTIDADE e o mapeamento do Snyk removidos."""

    @classmethod
    def setUpClass(cls):
        cls.grafo, cls.fatos = armazenamentos()
        cls.gabarito = json.loads((ORIGEM / "descoberta_gabarito.json").read_text(encoding="utf-8"))
        cls.cenario = json.loads((ORIGEM / "cenario.json").read_text(encoding="utf-8"))

    @classmethod
    def tearDownClass(cls):
        assert carregar(ORIGEM, cls.grafo, cls.fatos)["confere"]

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.espaco = preparar_copia(Path(self.tmp.name) / "espaco", self.gabarito)
        self.assertTrue(carregar(ORIGEM, self.grafo, self.fatos, self.espaco.ontologia)["confere"])
        _, self.geradas = descobrir(self.espaco, self.grafo, self.fatos)

    def tearDown(self):
        self.tmp.cleanup()

    def achar(self, fonte, especie, campo=None):
        return next(p for p in self.geradas if p["fonte"] == fonte and p["especie"] == especie
                    and (campo is None or p.get("campo") == campo))

    def investigar(self, proposta=None):
        return investigar(self.cenario["ip"], self.cenario["quando"], rede="vpc-pagamentos-prod",
                          grafo=self.grafo, fatos=self.fatos, proposta=proposta)

    def test_ordem_por_impacto(self):
        primeira = self.geradas[0]
        self.assertEqual((primeira["fonte"], primeira["campo"]), ("snyk", "project.name"))
        self.assertGreater(primeira["impacto"]["achados_que_ganham_bu"], 0)

    def test_teste_isolado(self):
        inv = self.achar("inventario_computacao", "relacao_nova")
        fx = self.achar("fonte_x", "relacao_nova")
        teste.preparar(inv["id"], self.espaco, self.grafo, self.fatos, nome_relacao="USA_IDENTIDADE")
        teste.preparar(fx["id"], self.espaco, self.grafo, self.fatos, nome_relacao="CONECTA_A")
        e = self.cenario["esperado"]
        self.assertEqual(self.investigar()["travessia"]["identidade"], [])
        com = self.investigar(inv["id"])["travessia"]
        self.assertEqual(ids(com["identidade"]), [e["identidade"]])
        self.assertEqual(ids(com["alcance"]), e["alcance"])
        self.assertEqual(self.investigar(fx["id"])["travessia"]["identidade"], [])  # só os dados dela
        self.assertEqual(teste.descartar(inv["id"], self.espaco, self.grafo, self.fatos)["arestas"], 14)
        teste.descartar(fx["id"], self.espaco, self.grafo, self.fatos)
        resto = self.grafo.cypher("MATCH ()-[r {estado: 'em_teste'}]->() RETURN count(r) AS n")[0]["n"]
        self.assertEqual(resto, 0)

    def test_fatos_em_teste(self):
        snyk = self.achar("snyk", "mapeamento", "project.name")
        onto, padrao = validar.carregar_ontologia(), validar.carregar_padrao("T1071")
        travessia = percorrer(self.grafo, padrao, [self.cenario["esperado"]["endereco"]], self.cenario["quando"])
        self.assertEqual(buscar_fatos(self.fatos, onto, padrao, travessia)["achados_do_repo"], [])
        resumo = teste.preparar(snyk["id"], self.espaco, self.grafo, self.fatos)
        self.assertEqual(resumo["fatos"], 63)
        com = buscar_fatos(self.fatos, onto, padrao, travessia, proposta=snyk["id"])
        self.assertEqual(sorted(d["contexto"]["id"] for d in com["achados_do_repo"]),
                         self.cenario["esperado"]["fatos"]["achados_do_repo"])
        self.assertEqual(com["achados_do_repo"][0]["contexto"]["nivel_de_origem_bu"], "execucao")
        self.assertEqual(buscar_fatos(self.fatos, onto, padrao, travessia)["achados_do_repo"], [])

    def test_ciclo_da_fonte_nova(self):
        antes = contagem(self.grafo, self.fatos)[1]
        m1 = self.achar("fonte_x", "mapeamento", "hx_ref")
        m2 = self.achar("fonte_x", "mapeamento", "dbx")
        rel = self.achar("fonte_x", "relacao_nova")
        teste.preparar(rel["id"], self.espaco, self.grafo, self.fatos, nome_relacao="CONECTA_A")
        with self.assertRaises(decisao.Recusa):
            decisao.aprovar(rel["id"], REVISOR, self.espaco, self.grafo, self.fatos, nome_relacao="CONECTA_A")
        decisao.aprovar(m1["id"], REVISOR, self.espaco, self.grafo, self.fatos)
        decisao.aprovar(m2["id"], REVISOR, self.espaco, self.grafo, self.fatos)
        r = decisao.aprovar(rel["id"], REVISOR, self.espaco, self.grafo, self.fatos, nome_relacao="CONECTA_A")
        self.assertEqual(r["ontologia_versao"], "0.2.0")
        arestas = self.grafo.cypher("MATCH ()-[r:CONECTA_A]->() RETURN r.estado AS estado, r.proposta AS p, "
                                    "r.ontologia_versao AS v")
        self.assertEqual(len(arestas), 6)
        self.assertEqual({(a["estado"], a["p"], a["v"]) for a in arestas}, {(None, rel["id"], "0.2.0")})
        padrao = {"parte_de": "Computacao", "saltos": [
            {"id": "banco", "a_partir_de": "inicio", "de": "Computacao", "relacao": "CONECTA_A", "para": "Banco"}]}
        t = percorrer(self.grafo, padrao, [self.cenario["esperado"]["recurso"]], self.cenario["quando"])
        self.assertEqual([l["no"]["nome"] for l in t["banco"]], ["db-pagamentos"])
        self.assertEqual(contagem(self.grafo, self.fatos)[1], antes)

    def test_aprovar_relacao_redescoberta_vale_sem_proposta(self):
        inv = self.achar("inventario_computacao", "relacao_nova")
        teste.preparar(inv["id"], self.espaco, self.grafo, self.fatos, nome_relacao="USA_IDENTIDADE")
        codigo = cli.main(["--espaco", str(self.espaco.raiz), "aprovar", inv["id"], "--revisor", REVISOR,
                           "--nome-relacao", "USA_IDENTIDADE"])
        self.assertEqual(codigo, 0)
        e = self.cenario["esperado"]
        t = self.investigar()["travessia"]
        self.assertEqual(ids(t["identidade"]), [e["identidade"]])
        self.assertEqual(ids(t["alcance"]), e["alcance"])
        n = self.grafo.cypher("MATCH ()-[r:USA_IDENTIDADE {estado: 'em_teste'}]->() RETURN count(r) AS n")[0]["n"]
        self.assertEqual(n, 0)

    def test_rejeitar_descarta_o_teste(self):
        regra = self.achar("tenable_cs", "regra")
        teste.preparar(regra["id"], self.espaco, self.grafo, self.fatos)
        decisao.rejeitar(regra["id"], REVISOR, "a conta já vem do inventário", self.espaco, self.grafo, self.fatos)
        n = self.grafo.cypher("MATCH ()-[r {proposta: $p}]->() RETURN count(r) AS n", p=regra["id"])[0]["n"]
        self.assertEqual(n, 0)
        _, de_novo = descobrir(self.espaco, self.grafo, self.fatos)
        self.assertNotIn(regra["id"], [p["id"] for p in de_novo])


if __name__ == "__main__":
    unittest.main()
