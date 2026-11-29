"""Normalizações, validação de adaptadores e aplicação de adaptadores (sem armazenamentos)."""
import copy
import unittest

from context import adapt as adaptar
from context.adapt import IndiceDeEntidades
from ontology import normalizations as n
from ontology import validate as validar


class Normalizacoes(unittest.TestCase):
    def test_url_repo_nos_tres_formatos(self):
        esperado = "https://github.com/org-sintetica/api-checkout"
        for bruto in ("org-sintetica/api-checkout", "git@github.com:org-sintetica/api-checkout.git",
                      "https://github.com/org-sintetica/api-checkout.git", "https://github.com/org-sintetica/api-checkout"):
            self.assertEqual(n.url_repo(bruto), esperado, bruto)
        self.assertIsNone(n.url_repo("api-checkout"))

    def test_digest_sem_prefixo(self):
        d = "sha256:" + "a" * 64
        self.assertEqual(n.sem_prefixo_digest(f"registro.exemplo.test/x@{d}"), d)
        self.assertEqual(n.sem_prefixo_digest(d), d)
        self.assertIsNone(n.sem_prefixo_digest("x:1.0"))

    def test_minusculas_e_identidade(self):
        self.assertEqual(n.minusculas("ARN:AWS:X"), "arn:aws:x")
        self.assertEqual(n.identidade("Ab"), "Ab")
        self.assertEqual(n.aplicar_valor("identidade", 222222222201), "222222222201")
        self.assertIsNone(n.aplicar_valor("identidade", None))

    def test_chaves(self):
        e = {"id": "arn:aws:ec2:sa-east-1:1:instance/i-0Abc", "nome": "bastion"}
        self.assertEqual(n.chave_id(e), e["id"])
        self.assertEqual(n.chave_id_minusculo(e), e["id"].lower())
        self.assertEqual(n.chave_ultimo_segmento(e), "i-0Abc")
        self.assertEqual(n.chave_ultimo_segmento({"id": "//x.googleapis.com/projects/p1"}), "p1")
        self.assertEqual(n.chave_nome(e), "bastion")

    def test_combinacoes_comecam_pela_mais_simples(self):
        self.assertEqual(n.COMBINACOES[0], ("identidade", "id"))
        self.assertEqual(len(n.COMBINACOES), len(n.VALOR) * len(n.CHAVE))


class ValidacaoDeAdaptador(unittest.TestCase):
    def setUp(self):
        self.onto = validar.carregar_ontologia()
        self.ad = copy.deepcopy(validar.carregar_adaptadores()["inventario_computacao"])

    def erros(self):
        return validar.validar_adaptador(self.onto, self.ad, "adapters/teste.yaml")

    def test_adaptadores_do_projeto_sao_validos(self):
        for fonte, ad in validar.carregar_adaptadores().items():
            self.assertEqual(validar.validar_adaptador(self.onto, ad, fonte), [], fonte)

    def test_tipo_inexistente(self):
        self.ad["entidades"]["computacao"]["tipo"] = "Maquina"
        e = self.erros()
        self.assertTrue(any("adapters/teste.yaml" in x and "compute_id" in x and "Maquina" in x for x in e), e)

    def test_relacao_incompativel(self):
        self.ad["relacoes"][0]["rel"] = "RODA_EM"   # RODA_EM vai de Workload para Cluster
        e = self.erros()
        self.assertTrue(any("usa_identidade" in x and "RODA_EM" in x for x in e), e)

    def test_normalizacao_desconhecida(self):
        self.ad["entidades"]["identidade"]["normalizacao"]["valor"] = "regex_livre"
        e = self.erros()
        self.assertTrue(any("principal" in x and "regex_livre" in x for x in e), e)

    def test_entidade_local_inexistente(self):
        self.ad["relacoes"][0]["para"] = "pessoa"
        self.assertTrue(any("pessoa" in x for x in self.erros()))

    def test_relacao_de_fatos_nao_vira_aresta(self):
        self.ad["relacoes"][0]["rel"] = "AFETA"
        self.assertTrue(any("relação de fatos" in x for x in self.erros()))


class Aplicacao(unittest.TestCase):
    NOS = [
        {"id": "arn:aws:ec2:r:1:instance/i-01", "tipo": "MaquinaVirtual", "nome": "vm-a"},
        {"id": "arn:aws:iam::1:role/vm-a-role", "tipo": "IdentidadeDeWorkload", "nome": "vm-a-role"},
        {"id": "https://github.com/org/app", "tipo": "Repo", "nome": "app"},
        {"id": "arn:aws:ec2:r:2:instance/i-02", "tipo": "MaquinaVirtual", "nome": "dup"},
        {"id": "arn:aws:ec2:r:3:instance/i-03", "tipo": "MaquinaVirtual", "nome": "dup"},
    ]

    def setUp(self):
        self.onto = validar.carregar_ontologia()
        self.indice = IndiceDeEntidades(self.NOS, self.onto["tipos"])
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

    def test_fato_e_aresta(self):
        docs = [{"fid": "F1", "t": "x", "s": "open", "visto": "2026-01-02T00:00:00Z",
                 "host": {"id": "i-01", "role": "arn:aws:iam::1:role/vm-a-role"}}]
        fatos, arestas, pend = adaptar.aplicar(self.ad, docs, self.indice, "0.1.0")
        self.assertEqual(fatos[0]["contexto"]["alvo"], {"id": self.NOS[0]["id"], "tipo": "MaquinaVirtual", "nome": "vm-a"})
        self.assertEqual(fatos[0]["contexto"]["estado"], "aberto")
        self.assertEqual(fatos[0]["contexto"]["fonte"], "teste")
        self.assertEqual(len(arestas), 1)
        props = arestas[0]["props"]
        self.assertEqual((props["fonte"], props["regra"], props["ontologia_versao"], props["desde"]),
                         ("teste", "r1", "0.1.0", "2026-01-02T00:00:00Z"))
        self.assertEqual(pend, {})

    def test_valor_sem_correspondencia_vira_pendencia(self):
        docs = [{"fid": "F2", "host": {"id": "i-99"}}]
        fatos, arestas, pend = adaptar.aplicar(self.ad, docs, self.indice, "0.1.0")
        self.assertNotIn("alvo", fatos[0]["contexto"])
        self.assertEqual(pend, {"teste:host.id:sem_correspondencia": ["i-99"]})

    def test_valor_ambiguo_nao_e_escolhido(self):
        docs = [{"fid": "F3", "host": {"name": "dup"}}]
        fatos, _, pend = adaptar.aplicar(self.ad, docs, self.indice, "0.1.0")
        self.assertNotIn("alvo", fatos[0]["contexto"])
        self.assertEqual(pend, {"teste:host.name:ambiguo": ["dup"]})

    def test_aresta_repetida_fica_com_o_inicio_mais_antigo(self):
        base = {"host": {"id": "i-01", "role": "arn:aws:iam::1:role/vm-a-role"}}
        docs = [{**base, "fid": "a", "visto": "2026-03-01T00:00:00Z"}, {**base, "fid": "b", "visto": "2026-02-01T00:00:00Z"}]
        _, arestas, _ = adaptar.aplicar(self.ad, docs, self.indice, "0.1.0")
        self.assertEqual([a["props"]["desde"] for a in arestas], ["2026-02-01T00:00:00Z"])

    def test_marca_de_teste(self):
        docs = [{"fid": "F1", "host": {"id": "i-01", "role": "arn:aws:iam::1:role/vm-a-role"}}]
        fatos, arestas, _ = adaptar.aplicar(self.ad, docs, self.indice, "0.1.0",
                                            {"estado": "em_teste", "estado_carga": "em_teste", "proposta": "p1"})
        self.assertEqual((arestas[0]["props"]["estado"], arestas[0]["props"]["proposta"]), ("em_teste", "p1"))
        self.assertEqual((fatos[0]["contexto"]["estado_carga"], fatos[0]["contexto"]["proposta"]), ("em_teste", "p1"))


if __name__ == "__main__":
    unittest.main()
