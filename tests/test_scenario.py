"""Integration tests of the IP scenario.

They need the local Neo4j and Elasticsearch up and with the data loaded:
  docker compose up -d && python3 -m synthetic.generate && python3 -m context.load
They are skipped if the stores do not respond.
"""
import json
import unittest
from pathlib import Path

from context.stores import StoreError, Facts, Graph
from context.tools import search_facts, traverse, resolve_observable
from context.investigate import investigate, report
from ontology import validate

SOURCE_DIR = Path(__file__).resolve().parent.parent / "data" / "synthetic"


def ids(rows):
    return sorted(l["no"]["id"] for l in rows)


class Scenario(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (SOURCE_DIR / "cenario.json").exists():
            raise unittest.SkipTest("synthetic data not generated")
        cls.c = json.loads((SOURCE_DIR / "cenario.json").read_text(encoding="utf-8"))
        cls.e = cls.c["esperado"]
        cls.graph, cls.facts = Graph(), Facts()
        try:
            loaded = cls.graph.cypher("MATCH (n:Entidade) RETURN count(n) AS n")[0]["n"]
            cls.facts.call("GET", "achados/_count")
        except StoreError as error:
            raise unittest.SkipTest(f"stores unavailable: {error}")
        if not loaded:
            raise unittest.SkipTest("empty graph; run python3 -m context.load")
        cls.onto = validate.load_ontology()
        cls.pattern = validate.load_pattern("T1071")
        cls.traversal = traverse(cls.graph, cls.pattern, [cls.e["endereco"]], cls.c["quando"])

    def resolve_ip(self, at, scope="pagamentos-prod", ip=None, network=None):
        return resolve_observable(self.graph, "EnderecoRede", ip or self.c["ip"], at, scope, network)

    # --- resolve_observable -------------------------------------------
    def test_ip_at_the_alert_time(self):
        found = self.resolve_ip(self.c["quando"])
        self.assertEqual([r["id"] for r in found], [self.e["recurso"]])
        self.assertEqual(found[0]["vinculo"]["pod"], self.e["pod"])
        self.assertEqual((found[0]["rede"], found[0]["endereco"]), (self.e["rede"], self.e["endereco"]))

    def test_network_is_enough_to_disambiguate(self):
        found = self.resolve_ip(self.c["quando"], scope=None, network=self.e["rede"])
        self.assertEqual([r["id"] for r in found], [self.e["recurso"]])

    def test_ip_reassigned_before_and_after(self):
        for moment in ("antes", "depois"):
            trap = self.c["armadilhas"][moment]
            found = self.resolve_ip(trap["quando"])
            self.assertEqual([r["id"] for r in found], [trap["recurso"]], moment)

    def test_interval_when_nobody_had_the_ip(self):
        self.assertEqual(self.resolve_ip(self.c["armadilhas"]["intervalo_sem_dono"]), [])

    def test_unknown_ip(self):
        self.assertEqual(self.resolve_ip(self.c["quando"], ip=self.c["armadilhas"]["ip_desconhecido"]), [])

    def test_without_scope_the_ip_is_ambiguous(self):
        found = self.resolve_ip(self.c["quando"], scope=None)
        self.assertEqual(sorted(r["id"] for r in found), self.c["armadilhas"]["sem_dica_de_escopo"])

    def test_address_requires_a_time(self):
        with self.assertRaises(ValueError):
            resolve_observable(self.graph, "EnderecoRede", self.c["ip"])

    # --- traverse ------------------------------------------------------
    def test_traversal_returns_the_answer_key(self):
        t, e = self.traversal, self.e
        self.assertEqual(ids(t["recurso"]), [e["recurso"]])
        self.assertEqual(ids(t["escopo"]), [e["escopo"]])
        self.assertEqual(ids(t["hierarquia"]), e["hierarquia"])
        self.assertEqual(ids(t["cluster"]), [e["cluster"]])
        self.assertEqual(ids(t["imagem"]), [e["imagem"]])
        self.assertEqual(ids(t["repo"]), [e["repo"]])
        self.assertEqual(ids(t["identidade"]), [e["identidade"]])
        self.assertEqual(ids(t["identidades_assumiveis"]), e["identidades_assumiveis"])
        self.assertEqual(ids(t["alcance"]), e["alcance"])

    def test_environment_and_cloud(self):
        scope = self.traversal["escopo"][0]["no"]
        self.assertEqual((scope["cloud_provider"], scope["ambiente"]), (self.e["cloud"], self.e["ambiente"]))

    def test_owner_and_bu_with_origin_level(self):
        for hop in ("bu", "dono"):
            row = self.traversal[hop][0]
            self.assertEqual(row["no"]["id"], self.e[hop]["id"])
            self.assertEqual(row["aresta"]["nivel_de_origem"], self.e[hop]["nivel_de_origem"])
            self.assertEqual(row["aresta"]["fonte"], "planilha")

    def test_same_ip_in_two_networks_is_two_addresses(self):
        addresses = sorted({r["endereco"] for r in self.resolve_ip(self.c["quando"], scope=None)})
        self.assertEqual(len(addresses), 2)
        self.assertIn(self.e["endereco"], addresses)
        # Starting from the address in the right network, the time filter already picks a single resource.
        self.assertEqual(ids(self.traversal["recurso"]), [self.e["recurso"]])
        # Starting from both, the traversal follows both candidates.
        free = traverse(self.graph, self.pattern, addresses, self.c["quando"])
        self.assertEqual(ids(free["recurso"]), self.c["armadilhas"]["sem_dica_de_escopo"])

    def test_pattern_of_another_scenario_runs_without_new_code(self):
        pattern = validate.load_pattern("T1078.004")
        t = traverse(self.graph, pattern, ["AKIASYNTEXEMPLO00001"], self.c["quando"])
        self.assertEqual([l["no"]["nome"] for l in t["identidade"]], ["ana.exemplo"])
        self.assertEqual([l["no"]["nome"] for l in t["alcance"]], ["comprovantes-pagamentos"])
        self.assertEqual([l["no"]["nome"] for l in t["bu"]], ["Pagamentos"])

    # --- search_facts ---------------------------------------------------
    def test_facts_return_the_answer_key(self):
        found = search_facts(self.facts, self.onto, self.pattern, self.traversal)
        obtained = {k: sorted(d["contexto"]["id"] for d in docs) for k, docs in found.items()}
        self.assertEqual(obtained, self.e["fatos"])

    def test_findings_come_sorted_by_severity(self):
        found = search_facts(self.facts, self.onto, self.pattern, self.traversal)
        self.assertEqual(found["achados_do_repo"][0]["vulnerability"]["severity"], "critical")

    def test_findings_carry_bu_and_level(self):
        found = search_facts(self.facts, self.onto, self.pattern, self.traversal)
        ctx = found["achados_do_recurso"][0]["contexto"]
        self.assertEqual((ctx["bu"], ctx["nivel_de_origem_bu"]), ("Pagamentos", "escopo"))

    def test_code_inherits_bu_from_whoever_runs_it(self):
        found = search_facts(self.facts, self.onto, self.pattern, self.traversal)
        for fact in ("achados_do_repo", "achados_da_imagem"):
            ctx = found[fact][0]["contexto"]
            self.assertEqual((ctx["bu"], ctx["nivel_de_origem_bu"]), ("Pagamentos", "execucao"), fact)
        without_bu = self.facts.search("achados", {"size": 0, "query": {"bool": {
            "filter": [{"term": {"contexto.estado": "aberto"}},
                       {"terms": {"contexto.alvo.tipo": ["Repo", "Imagem"]}}],
            "must_not": [{"exists": {"field": "contexto.bu"}}]}}})
        self.assertEqual(without_bu["hits"]["total"]["value"], 0)

    def test_code_has_bu_in_the_graph(self):
        rows = self.graph.cypher(
            "MATCH (:Repo {id: $repo})-[r:PERTENCE_A]->(b:BU) RETURN b.nome AS bu, r.fonte AS fonte",
            repo=self.e["repo"])
        self.assertEqual(rows, [{"bu": "Pagamentos", "fonte": "derivado_da_execucao"}])

    def test_aggregation_by_bu(self):
        response = self.facts.search("achados", {
            "size": 0, "query": {"term": {"contexto.estado": "aberto"}},
            "aggs": {"por_bu": {"terms": {"field": "contexto.bu", "missing": "(sem BU)"}}}})
        buckets = {b["key"]: b["doc_count"] for b in response["aggregations"]["por_bu"]["buckets"]}
        self.assertIn("Pagamentos", buckets)
        self.assertEqual(sum(buckets.values()), response["hits"]["total"]["value"])

    # --- end-to-end investigation ---------------------------------------
    def test_scenario_report(self):
        r = investigate(self.c["ip"], self.c["quando"], self.c["dica_de_escopo"])
        text = report(r)
        for expected in ("api-checkout", "pagamentos-prod", "vpc-pagamentos-prod", "aws", "producao", "eks-pagamentos",
                         "tag: 1.8.2", "org-sintetica/api-checkout", "api-checkout-role",
                         "db-pagamentos", "logs-centralizados", "Pagamentos", "origin level: escopo",
                         "source: planilha", "CVE-0000-10001", "public exploit", "RSK-SYNT-0001",
                         "INC-SYNT-0001"):
            self.assertIn(expected, text)

    def test_ambiguous_and_empty_report(self):
        ambiguous = report(investigate(self.c["ip"], self.c["quando"]))
        self.assertIn("Ambiguous observable", ambiguous)
        self.assertIn("etl-vendas", ambiguous)
        empty = report(investigate(self.c["armadilhas"]["ip_desconhecido"], self.c["quando"]))
        self.assertIn("No entity found", empty)


if __name__ == "__main__":
    unittest.main()
