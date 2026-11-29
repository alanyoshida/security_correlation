import unittest

from context import cascade as cascata

ESCOPOS = {
    "org": {"nome": "org", "nivel": "organizacao", "pai": None},
    "pasta": {"nome": "pasta", "nivel": "agrupador", "pai": "org"},
    "proj-a": {"nome": "proj-a", "nivel": "escopo", "pai": "pasta"},
    "proj-b": {"nome": "proj-b", "nivel": "escopo", "pai": "pasta"},
    "proj-c": {"nome": "proj-c", "nivel": "escopo", "pai": "org"},
    "org2": {"nome": "org2", "nivel": "organizacao", "pai": None},
    "proj-d": {"nome": "proj-d", "nivel": "escopo", "pai": "org2"},
}
RECURSOS = [
    {"id": "r-direto", "nome": "api", "escopo": "proj-a"},
    {"id": "r-escopo", "nome": "banco", "escopo": "proj-a"},
    {"id": "r-agrupador", "nome": "fila", "escopo": "proj-b"},
    {"id": "r-organizacao", "nome": "vm", "escopo": "proj-c"},
    {"id": "r-orfao", "nome": "vm", "escopo": "proj-d"},
]


def linha(tipo, escopo, nome="", bu="", dono=""):
    return {"tipo_alvo": tipo, "escopo": escopo, "nome": nome, "bu": bu, "dono": dono,
            "atualizado_em": "2026-01-01"}


PLANILHA = [
    linha("recurso", "proj-a", "api", bu="Direta", dono="dono-direto"),
    linha("escopo", "proj-a", bu="DoProjeto", dono="dono-projeto"),
    linha("agrupador", "pasta", bu="DaPasta"),
    linha("organizacao", "org", bu="DaOrg", dono="dono-org"),
]


class Cascata(unittest.TestCase):
    def setUp(self):
        self.resolvidos, self.pendencias = cascata.resolver(RECURSOS, ESCOPOS, PLANILHA)

    def nivel(self, recurso, atributo):
        return self.resolvidos[recurso][atributo]["nivel_de_origem"]

    def test_o_mais_especifico_vence(self):
        self.assertEqual(self.resolvidos["r-direto"]["bu"]["valor"], "Direta")
        self.assertEqual(self.nivel("r-direto", "bu"), "direto")

    def test_herda_do_escopo(self):
        self.assertEqual(self.resolvidos["r-escopo"]["bu"]["valor"], "DoProjeto")
        self.assertEqual(self.nivel("r-escopo", "bu"), "escopo")

    def test_herda_do_agrupador(self):
        self.assertEqual(self.resolvidos["r-agrupador"]["bu"]["valor"], "DaPasta")
        self.assertEqual(self.nivel("r-agrupador", "bu"), "agrupador")

    def test_herda_da_organizacao(self):
        self.assertEqual(self.resolvidos["r-organizacao"]["bu"]["valor"], "DaOrg")
        self.assertEqual(self.nivel("r-organizacao", "bu"), "organizacao")

    def test_cada_atributo_sobe_por_conta_propria(self):
        # A pasta define a BU mas não o dono, então o dono vem da organização.
        self.assertEqual(self.nivel("r-agrupador", "bu"), "agrupador")
        self.assertEqual(self.resolvidos["r-agrupador"]["dono"]["valor"], "dono-org")
        self.assertEqual(self.nivel("r-agrupador", "dono"), "organizacao")

    def test_sem_resposta_vira_pendencia(self):
        self.assertEqual(self.resolvidos["r-orfao"], {})
        self.assertIn("r-orfao", self.pendencias["sem_bu"])
        self.assertIn("r-orfao", self.pendencias["sem_dono"])

    def test_linhas_sem_correspondencia(self):
        planilha = PLANILHA + [linha("recurso", "proj-a", "nao-existe", bu="X"),
                               linha("escopo", "proj-fantasma", bu="Y")]
        _, pendencias = cascata.resolver(RECURSOS, ESCOPOS, planilha)
        motivos = {l["nome"] or l["escopo"]: l["motivo"] for l in pendencias["linhas_sem_correspondencia"]}
        self.assertEqual(motivos, {"nao-existe": "recurso não encontrado no escopo",
                                   "proj-fantasma": "escopo desconhecido"})

    def test_nome_so_casa_dentro_do_escopo(self):
        # "vm" existe em proj-c e proj-d; a linha de proj-c não pode valer para proj-d.
        planilha = [linha("recurso", "proj-c", "vm", bu="SoDoC")]
        resolvidos, _ = cascata.resolver(RECURSOS, ESCOPOS, planilha)
        self.assertEqual(resolvidos["r-organizacao"]["bu"]["valor"], "SoDoC")
        self.assertNotIn("bu", resolvidos["r-orfao"])

    def test_resumo_por_nivel(self):
        self.assertEqual(cascata.resumo_por_nivel(self.resolvidos, "bu"),
                         {"direto": 1, "escopo": 1, "agrupador": 1, "organizacao": 1, "sem_resposta": 1})


class DerivacaoPorExecucao(unittest.TestCase):
    """Imagens e repositórios herdam de quem executa o código."""

    def setUp(self):
        self.resolvidos, _ = cascata.resolver(RECURSOS, ESCOPOS, PLANILHA)

    def derivar(self, executa, construida_de=()):
        return cascata.derivar_por_execucao(self.resolvidos, executa, list(construida_de))

    def test_imagem_herda_de_quem_a_executa(self):
        derivados, _ = self.derivar([("r-escopo", "img")])
        bu = derivados["img"]["bu"]
        self.assertEqual(bu["valores"], ["DoProjeto"])
        self.assertEqual(bu["nivel_de_origem"], "execucao")
        self.assertEqual(bu["origem"], ["r-escopo"])

    def test_repo_herda_pela_imagem(self):
        derivados, _ = self.derivar([("r-escopo", "img")], [("img", "repo")])
        self.assertEqual(derivados["repo"]["bu"]["valores"], ["DoProjeto"])

    def test_executores_que_concordam_dao_um_valor(self):
        derivados, _ = self.derivar([("r-direto", "img"), ("r-direto", "img2")], [("img", "repo"), ("img2", "repo")])
        self.assertEqual(derivados["repo"]["bu"]["valores"], ["Direta"])
        self.assertEqual(derivados["repo"]["bu"]["origem"], ["r-direto"])

    def test_executores_que_divergem_mantem_todos_os_valores(self):
        derivados, _ = self.derivar([("r-escopo", "img"), ("r-agrupador", "img")])
        self.assertEqual(derivados["img"]["bu"]["valores"], ["DaPasta", "DoProjeto"])
        self.assertEqual(derivados["img"]["bu"]["origem"], ["r-agrupador", "r-escopo"])

    def test_executor_sem_valor_e_ignorado(self):
        derivados, _ = self.derivar([("r-escopo", "img"), ("r-orfao", "img")])
        self.assertEqual(derivados["img"]["bu"]["origem"], ["r-escopo"])

    def test_codigo_sem_execucao_vira_pendencia(self):
        derivados, pendencias = self.derivar([], [("img-parada", "repo-parado")])
        self.assertEqual(derivados["repo-parado"], {})
        self.assertEqual(pendencias["codigo_sem_bu"], ["img-parada", "repo-parado"])

    def test_codigo_executado_so_por_orfaos_vira_pendencia(self):
        _, pendencias = self.derivar([("r-orfao", "img")])
        self.assertEqual(pendencias["codigo_sem_bu"], ["img"])
        self.assertEqual(pendencias["codigo_sem_dono"], ["img"])

    def test_valores_de_entrada_direta_e_derivada(self):
        self.assertEqual(cascata.valores(self.resolvidos["r-direto"]["bu"]), ["Direta"])
        derivados, _ = self.derivar([("r-escopo", "img"), ("r-agrupador", "img")])
        self.assertEqual(cascata.valores(derivados["img"]["bu"]), ["DaPasta", "DoProjeto"])


if __name__ == "__main__":
    unittest.main()
