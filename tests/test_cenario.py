"""Testes de integração do cenário do IP.

Precisam do Neo4j e do Elasticsearch locais no ar e com os dados carregados:
  docker compose up -d && python3 -m sintetico.gerar && python3 -m contexto.carga
São pulados se os armazenamentos não responderem.
"""
import json
import unittest
from pathlib import Path

from contexto.armazenamentos import ErroDeArmazenamento, Fatos, Grafo
from contexto.ferramentas import buscar_fatos, percorrer, resolver_observavel
from contexto.investigar import investigar, relatorio
from ontologia import validar

ORIGEM = Path(__file__).resolve().parent.parent / "dados" / "sintetico"


def ids(linhas):
    return sorted(l["no"]["id"] for l in linhas)


class Cenario(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (ORIGEM / "cenario.json").exists():
            raise unittest.SkipTest("dados sintéticos não gerados")
        cls.c = json.loads((ORIGEM / "cenario.json").read_text(encoding="utf-8"))
        cls.e = cls.c["esperado"]
        cls.grafo, cls.fatos = Grafo(), Fatos()
        try:
            carregados = cls.grafo.cypher("MATCH (n:Entidade) RETURN count(n) AS n")[0]["n"]
            cls.fatos.chamar("GET", "achados/_count")
        except ErroDeArmazenamento as erro:
            raise unittest.SkipTest(f"armazenamentos indisponíveis: {erro}")
        if not carregados:
            raise unittest.SkipTest("grafo vazio; rode python3 -m contexto.carga")
        cls.onto = validar.carregar_ontologia()
        cls.padrao = validar.carregar_padrao("T1071")
        cls.travessia = percorrer(cls.grafo, cls.padrao, [cls.e["endereco"]], cls.c["quando"])

    def resolver(self, quando, escopo="pagamentos-prod", ip=None, rede=None):
        return resolver_observavel(self.grafo, "EnderecoRede", ip or self.c["ip"], quando, escopo, rede)

    # --- resolver_observavel -------------------------------------------
    def test_ip_no_horario_do_alerta(self):
        achou = self.resolver(self.c["quando"])
        self.assertEqual([r["id"] for r in achou], [self.e["recurso"]])
        self.assertEqual(achou[0]["vinculo"]["pod"], self.e["pod"])
        self.assertEqual((achou[0]["rede"], achou[0]["endereco"]), (self.e["rede"], self.e["endereco"]))

    def test_rede_basta_para_desambiguar(self):
        achou = self.resolver(self.c["quando"], escopo=None, rede=self.e["rede"])
        self.assertEqual([r["id"] for r in achou], [self.e["recurso"]])

    def test_ip_reatribuido_antes_e_depois(self):
        for momento in ("antes", "depois"):
            armadilha = self.c["armadilhas"][momento]
            achou = self.resolver(armadilha["quando"])
            self.assertEqual([r["id"] for r in achou], [armadilha["recurso"]], momento)

    def test_intervalo_em_que_ninguem_tinha_o_ip(self):
        self.assertEqual(self.resolver(self.c["armadilhas"]["intervalo_sem_dono"]), [])

    def test_ip_desconhecido(self):
        self.assertEqual(self.resolver(self.c["quando"], ip=self.c["armadilhas"]["ip_desconhecido"]), [])

    def test_sem_escopo_o_ip_e_ambiguo(self):
        achou = self.resolver(self.c["quando"], escopo=None)
        self.assertEqual(sorted(r["id"] for r in achou), self.c["armadilhas"]["sem_dica_de_escopo"])

    def test_endereco_exige_horario(self):
        with self.assertRaises(ValueError):
            resolver_observavel(self.grafo, "EnderecoRede", self.c["ip"])

    # --- percorrer ------------------------------------------------------
    def test_travessia_devolve_o_gabarito(self):
        t, e = self.travessia, self.e
        self.assertEqual(ids(t["recurso"]), [e["recurso"]])
        self.assertEqual(ids(t["escopo"]), [e["escopo"]])
        self.assertEqual(ids(t["hierarquia"]), e["hierarquia"])
        self.assertEqual(ids(t["cluster"]), [e["cluster"]])
        self.assertEqual(ids(t["imagem"]), [e["imagem"]])
        self.assertEqual(ids(t["repo"]), [e["repo"]])
        self.assertEqual(ids(t["identidade"]), [e["identidade"]])
        self.assertEqual(ids(t["identidades_assumiveis"]), e["identidades_assumiveis"])
        self.assertEqual(ids(t["alcance"]), e["alcance"])

    def test_ambiente_e_cloud(self):
        escopo = self.travessia["escopo"][0]["no"]
        self.assertEqual((escopo["cloud_provider"], escopo["ambiente"]), (self.e["cloud"], self.e["ambiente"]))

    def test_dono_e_bu_com_nivel_de_origem(self):
        for salto in ("bu", "dono"):
            linha = self.travessia[salto][0]
            self.assertEqual(linha["no"]["id"], self.e[salto]["id"])
            self.assertEqual(linha["aresta"]["nivel_de_origem"], self.e[salto]["nivel_de_origem"])
            self.assertEqual(linha["aresta"]["fonte"], "planilha")

    def test_mesmo_ip_em_duas_redes_sao_dois_enderecos(self):
        enderecos = sorted({r["endereco"] for r in self.resolver(self.c["quando"], escopo=None)})
        self.assertEqual(len(enderecos), 2)
        self.assertIn(self.e["endereco"], enderecos)
        # Partindo do endereço da rede certa, o filtro de horário já escolhe um só recurso.
        self.assertEqual(ids(self.travessia["recurso"]), [self.e["recurso"]])
        # Partindo dos dois, a travessia segue os dois candidatos.
        livre = percorrer(self.grafo, self.padrao, enderecos, self.c["quando"])
        self.assertEqual(ids(livre["recurso"]), self.c["armadilhas"]["sem_dica_de_escopo"])

    def test_padrao_de_outro_cenario_roda_sem_codigo_novo(self):
        padrao = validar.carregar_padrao("T1078.004")
        t = percorrer(self.grafo, padrao, ["AKIASYNTEXEMPLO00001"], self.c["quando"])
        self.assertEqual([l["no"]["nome"] for l in t["identidade"]], ["ana.exemplo"])
        self.assertEqual([l["no"]["nome"] for l in t["alcance"]], ["comprovantes-pagamentos"])
        self.assertEqual([l["no"]["nome"] for l in t["bu"]], ["Pagamentos"])

    # --- buscar_fatos ---------------------------------------------------
    def test_fatos_devolvem_o_gabarito(self):
        achou = buscar_fatos(self.fatos, self.onto, self.padrao, self.travessia)
        obtido = {k: sorted(d["contexto"]["id"] for d in docs) for k, docs in achou.items()}
        self.assertEqual(obtido, self.e["fatos"])

    def test_achados_vem_ordenados_por_severidade(self):
        achou = buscar_fatos(self.fatos, self.onto, self.padrao, self.travessia)
        self.assertEqual(achou["achados_do_repo"][0]["vulnerability"]["severity"], "critical")

    def test_achados_carregam_bu_e_nivel(self):
        achou = buscar_fatos(self.fatos, self.onto, self.padrao, self.travessia)
        contexto = achou["achados_do_recurso"][0]["contexto"]
        self.assertEqual((contexto["bu"], contexto["nivel_de_origem_bu"]), ("Pagamentos", "escopo"))

    def test_codigo_herda_bu_de_quem_executa(self):
        achou = buscar_fatos(self.fatos, self.onto, self.padrao, self.travessia)
        for fato in ("achados_do_repo", "achados_da_imagem"):
            contexto = achou[fato][0]["contexto"]
            self.assertEqual((contexto["bu"], contexto["nivel_de_origem_bu"]), ("Pagamentos", "execucao"), fato)
        sem_bu = self.fatos.buscar("achados", {"size": 0, "query": {"bool": {
            "filter": [{"term": {"contexto.estado": "aberto"}},
                       {"terms": {"contexto.alvo.tipo": ["Repo", "Imagem"]}}],
            "must_not": [{"exists": {"field": "contexto.bu"}}]}}})
        self.assertEqual(sem_bu["hits"]["total"]["value"], 0)

    def test_codigo_tem_bu_no_grafo(self):
        linhas = self.grafo.cypher(
            "MATCH (:Repo {id: $repo})-[r:PERTENCE_A]->(b:BU) RETURN b.nome AS bu, r.fonte AS fonte",
            repo=self.e["repo"])
        self.assertEqual(linhas, [{"bu": "Pagamentos", "fonte": "derivado_da_execucao"}])

    def test_agregacao_por_bu(self):
        resposta = self.fatos.buscar("achados", {
            "size": 0, "query": {"term": {"contexto.estado": "aberto"}},
            "aggs": {"por_bu": {"terms": {"field": "contexto.bu", "missing": "(sem BU)"}}}})
        baldes = {b["key"]: b["doc_count"] for b in resposta["aggregations"]["por_bu"]["buckets"]}
        self.assertIn("Pagamentos", baldes)
        self.assertEqual(sum(baldes.values()), resposta["hits"]["total"]["value"])

    # --- investigação ponta a ponta ------------------------------------
    def test_relatorio_do_cenario(self):
        r = investigar(self.c["ip"], self.c["quando"], self.c["dica_de_escopo"])
        texto = relatorio(r)
        for esperado in ("api-checkout", "pagamentos-prod", "vpc-pagamentos-prod", "aws", "producao", "eks-pagamentos",
                         "tag: 1.8.2", "org-sintetica/api-checkout", "api-checkout-role",
                         "db-pagamentos", "logs-centralizados", "Pagamentos", "nivel de origem: escopo",
                         "fonte: planilha", "CVE-0000-10001", "exploit público", "RSK-SYNT-0001",
                         "INC-SYNT-0001"):
            self.assertIn(esperado, texto)

    def test_relatorio_ambiguo_e_sem_resultado(self):
        ambiguo = relatorio(investigar(self.c["ip"], self.c["quando"]))
        self.assertIn("Observável ambíguo", ambiguo)
        self.assertIn("etl-vendas", ambiguo)
        vazio = relatorio(investigar(self.c["armadilhas"]["ip_desconhecido"], self.c["quando"]))
        self.assertIn("Nenhuma entidade encontrada", vazio)


if __name__ == "__main__":
    unittest.main()
