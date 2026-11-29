"""Discovery, isolated trial and approval against the local stores.

Needs Neo4j and Elasticsearch loaded (python3 -m context.load); skipped without them.
The CycleOnCopy class reloads the databases with a copy of the ontology and restores the
normal state at the end.
"""
import filecmp
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from context.adapt import EntityIndex
from context.stores import StoreError, Facts, Graph
from context.load import load
from context.tools import search_facts, traverse
from context.investigate import investigate
from discovery import __main__ as cli
from discovery import decision, mappings, profile, trial
from discovery.evaluate import prepare_copy
from discovery.discover import discover
from discovery.workspace import Workspace, thresholds
from ontology import validate

ROOT = Path(__file__).resolve().parent.parent
SOURCE_DIR = ROOT / "data" / "synthetic"
REVIEWER = "Ana Revisora <ana@exemplo.test>"


def connect_stores():
    graph, facts = Graph(), Facts()
    try:
        graph.cypher("RETURN 1")
        facts.call("GET", "bruto-fonte_x/_count")
    except StoreError as error:
        raise unittest.SkipTest(f"stores unavailable or without raw sources: {error}")
    if not (SOURCE_DIR / "descoberta_gabarito.json").exists():
        raise unittest.SkipTest("synthetic data not generated")
    return graph, facts


def count(graph, facts):
    g = graph.cypher("MATCH (n:Entidade) WITH count(n) AS n MATCH ()-[r]->() RETURN n, count(r) AS r")[0]
    return g, {i: facts.call("GET", f"{i}/_count")["count"] for i in ("achados", "incidentes", "riscos")}


def ids(rows):
    return sorted(l["no"]["id"] for l in rows)


class Discovery(unittest.TestCase):
    """On the normal state of the databases, without changing it."""

    @classmethod
    def setUpClass(cls):
        cls.graph, cls.facts = connect_stores()
        cls.onto = validate.load_ontology()
        cls.thresholds = thresholds()
        cls.index = EntityIndex.from_graph(cls.graph, cls.onto["tipos"])
        cls.profiles = {f: profile.profile_index(cls.facts, f"bruto-{f}", cls.thresholds)[0] for f in ("tenable_vm", "fonte_x")}

    def classify_field(self, source, field, already=()):
        return mappings.classify(self.profiles[source][field], self.index, self.onto["tipos"], self.thresholds, already)

    def test_profile(self):
        self.assertEqual(self.profiles["tenable_vm"]["asset.cloud.instance_id"]["forma"], "id_instancia_aws")
        self.assertEqual(self.profiles["fonte_x"]["tier"]["distintos"], 2)
        self.assertEqual(profile.profile_index(self.facts, "bruto-fonte_x", self.thresholds)[0], self.profiles["fonte_x"])

    def test_low_cardinality_is_discarded(self):
        r = self.classify_field("fonte_x", "tier")
        self.assertEqual(r["classe"], mappings.CARDINALITY)
        self.assertIn("2 valores distintos", r["motivo"])

    def test_match_through_normalization(self):
        r = self.classify_field("tenable_vm", "asset.cloud.instance_id")
        self.assertEqual((r["classe"], r["medida"]["tipo"], r["medida"]["chave"]),
                         (mappings.PROPOSAL, "MaquinaVirtual", "ultimo_segmento"))
        sample = self.profiles["tenable_vm"]["asset.cloud.instance_id"]["valores"][0]
        self.assertEqual(self.index.candidates(sample, "identidade", "id", "MaquinaVirtual"), [])
        self.assertEqual(self.classify_field("tenable_vm", "asset.ipv4")["classe"], mappings.AMBIGUOUS_VALUES)

    def test_mapping_decision(self):
        r = self.classify_field("fonte_x", "hx_ref")
        self.assertEqual((r["classe"], r["medida"]["tipo"], r["medida"]["valor"]),
                         (mappings.PROPOSAL, "Computacao", "minusculas"))
        r = self.classify_field("fonte_x", "nm")
        self.assertEqual(r["classe"], mappings.AMBIGUOUS)
        self.assertTrue({"Repo", "Workload"} <= set(r["tipos"]))
        self.assertEqual(self.classify_field("tenable_vm", "asset.uuid")["classe"], mappings.NO_MATCH)
        self.assertEqual(self.classify_field("tenable_vm", "asset.cloud.instance_id", {"asset.cloud.instance_id"})["classe"],
                         mappings.ALREADY_MAPPED)

    def test_new_relationship_from_the_new_source_writes_nothing(self):
        before = count(self.graph, self.facts)
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copytree(ROOT / "ontology", Path(tmp) / "ontology")
            report, generated = discover(Workspace(tmp), self.graph, self.facts, write=False)
        self.assertEqual(count(self.graph, self.facts), before)
        rel = next(p for p in generated if p["fonte"] == "fonte_x" and p["especie"] == "relacao_nova")
        self.assertEqual((rel["de"]["tipo"], rel["para"]["tipo"]), ("Computacao", "Banco"))
        self.assertEqual(rel["evidencia"]["tipos_observados"]["de"], ["Funcao", "Workload"])
        self.assertEqual(rel["evidencia"]["suporte"], 36)
        self.assertEqual(rel["evidencia"]["cardinalidade"]["rotulo"], "muitos_para_um")
        self.assertEqual(len(rel["depende_de"]), 2)
        self.assertTrue(rel["nome_provisorio"])

    def test_two_discoveries_write_identical_files(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            for d in (a, b):
                shutil.copytree(ROOT / "ontology", Path(d) / "ontology")
                discover(Workspace(d), self.graph, self.facts)
            names = sorted(str(p.relative_to(Path(a) / "proposals")) for p in (Path(a) / "proposals").rglob("*.yaml"))
            self.assertTrue(names)
            _, diff, error = filecmp.cmpfiles(Path(a) / "proposals", Path(b) / "proposals", names, shallow=False)
            self.assertEqual((diff, error), ([], []))


class CycleOnCopy(unittest.TestCase):
    """On the evaluation copy: USA_IDENTIDADE and the Snyk mapping removed."""

    @classmethod
    def setUpClass(cls):
        cls.graph, cls.facts = connect_stores()
        cls.answer_key = json.loads((SOURCE_DIR / "descoberta_gabarito.json").read_text(encoding="utf-8"))
        cls.scenario = json.loads((SOURCE_DIR / "cenario.json").read_text(encoding="utf-8"))

    @classmethod
    def tearDownClass(cls):
        assert load(SOURCE_DIR, cls.graph, cls.facts)["consistent"]

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.workspace = prepare_copy(Path(self.tmp.name) / "espaco", self.answer_key)
        self.assertTrue(load(SOURCE_DIR, self.graph, self.facts, self.workspace.ontology)["consistent"])
        _, self.generated = discover(self.workspace, self.graph, self.facts)

    def tearDown(self):
        self.tmp.cleanup()

    def find_proposal(self, source, kind, field=None):
        return next(p for p in self.generated if p["fonte"] == source and p["especie"] == kind
                    and (field is None or p.get("campo") == field))

    def investigate(self, proposal=None):
        return investigate(self.scenario["ip"], self.scenario["quando"], network="vpc-pagamentos-prod",
                          graph=self.graph, facts=self.facts, proposal=proposal)

    def test_order_by_impact(self):
        first = self.generated[0]
        self.assertEqual((first["fonte"], first["campo"]), ("snyk", "project.name"))
        self.assertGreater(first["impacto"]["achados_que_ganham_bu"], 0)

    def test_isolated_trial(self):
        inv = self.find_proposal("inventario_computacao", "relacao_nova")
        fx = self.find_proposal("fonte_x", "relacao_nova")
        trial.prepare(inv["id"], self.workspace, self.graph, self.facts, relationship_name="USA_IDENTIDADE")
        trial.prepare(fx["id"], self.workspace, self.graph, self.facts, relationship_name="CONECTA_A")
        e = self.scenario["esperado"]
        self.assertEqual(self.investigate()["traversal"]["identidade"], [])
        with_trial = self.investigate(inv["id"])["traversal"]
        self.assertEqual(ids(with_trial["identidade"]), [e["identidade"]])
        self.assertEqual(ids(with_trial["alcance"]), e["alcance"])
        self.assertEqual(self.investigate(fx["id"])["traversal"]["identidade"], [])  # only its own data
        self.assertEqual(trial.discard(inv["id"], self.workspace, self.graph, self.facts)["edges"], 14)
        trial.discard(fx["id"], self.workspace, self.graph, self.facts)
        remaining = self.graph.cypher("MATCH ()-[r {estado: 'em_teste'}]->() RETURN count(r) AS n")[0]["n"]
        self.assertEqual(remaining, 0)

    def test_facts_under_trial(self):
        snyk = self.find_proposal("snyk", "mapeamento", "project.name")
        onto, pattern = validate.load_ontology(), validate.load_pattern("T1071")
        traversal = traverse(self.graph, pattern, [self.scenario["esperado"]["endereco"]], self.scenario["quando"])
        self.assertEqual(search_facts(self.facts, onto, pattern, traversal)["achados_do_repo"], [])
        summary = trial.prepare(snyk["id"], self.workspace, self.graph, self.facts)
        self.assertEqual(summary["fatos"], 63)
        with_trial = search_facts(self.facts, onto, pattern, traversal, proposal=snyk["id"])
        self.assertEqual(sorted(d["contexto"]["id"] for d in with_trial["achados_do_repo"]),
                         self.scenario["esperado"]["fatos"]["achados_do_repo"])
        self.assertEqual(with_trial["achados_do_repo"][0]["contexto"]["nivel_de_origem_bu"], "execucao")
        self.assertEqual(search_facts(self.facts, onto, pattern, traversal)["achados_do_repo"], [])

    def test_new_source_cycle(self):
        before = count(self.graph, self.facts)[1]
        m1 = self.find_proposal("fonte_x", "mapeamento", "hx_ref")
        m2 = self.find_proposal("fonte_x", "mapeamento", "dbx")
        rel = self.find_proposal("fonte_x", "relacao_nova")
        trial.prepare(rel["id"], self.workspace, self.graph, self.facts, relationship_name="CONECTA_A")
        with self.assertRaises(decision.Refusal):
            decision.approve(rel["id"], REVIEWER, self.workspace, self.graph, self.facts, relationship_name="CONECTA_A")
        decision.approve(m1["id"], REVIEWER, self.workspace, self.graph, self.facts)
        decision.approve(m2["id"], REVIEWER, self.workspace, self.graph, self.facts)
        r = decision.approve(rel["id"], REVIEWER, self.workspace, self.graph, self.facts, relationship_name="CONECTA_A")
        self.assertEqual(r["ontology_version"], "0.2.0")
        edges = self.graph.cypher("MATCH ()-[r:CONECTA_A]->() RETURN r.estado AS estado, r.proposta AS p, "
                                    "r.ontologia_versao AS v")
        self.assertEqual(len(edges), 6)
        self.assertEqual({(a["estado"], a["p"], a["v"]) for a in edges}, {(None, rel["id"], "0.2.0")})
        pattern = {"parte_de": "Computacao", "saltos": [
            {"id": "banco", "a_partir_de": "inicio", "de": "Computacao", "relacao": "CONECTA_A", "para": "Banco"}]}
        t = traverse(self.graph, pattern, [self.scenario["esperado"]["recurso"]], self.scenario["quando"])
        self.assertEqual([l["no"]["nome"] for l in t["banco"]], ["db-pagamentos"])
        self.assertEqual(count(self.graph, self.facts)[1], before)

    def test_approved_rediscovered_relationship_holds_without_proposal(self):
        inv = self.find_proposal("inventario_computacao", "relacao_nova")
        trial.prepare(inv["id"], self.workspace, self.graph, self.facts, relationship_name="USA_IDENTIDADE")
        exit_code = cli.main(["--workspace", str(self.workspace.root), "approve", inv["id"], "--reviewer", REVIEWER,
                           "--relationship-name", "USA_IDENTIDADE"])
        self.assertEqual(exit_code, 0)
        e = self.scenario["esperado"]
        t = self.investigate()["traversal"]
        self.assertEqual(ids(t["identidade"]), [e["identidade"]])
        self.assertEqual(ids(t["alcance"]), e["alcance"])
        n = self.graph.cypher("MATCH ()-[r:USA_IDENTIDADE {estado: 'em_teste'}]->() RETURN count(r) AS n")[0]["n"]
        self.assertEqual(n, 0)

    def test_reject_discards_the_trial(self):
        rule = self.find_proposal("tenable_cs", "regra")
        trial.prepare(rule["id"], self.workspace, self.graph, self.facts)
        decision.reject(rule["id"], REVIEWER, "a conta já vem do inventário", self.workspace, self.graph, self.facts)
        n = self.graph.cypher("MATCH ()-[r {proposta: $p}]->() RETURN count(r) AS n", p=rule["id"])[0]["n"]
        self.assertEqual(n, 0)
        _, again = discover(self.workspace, self.graph, self.facts)
        self.assertNotIn(rule["id"], [p["id"] for p in again])


if __name__ == "__main__":
    unittest.main()
