"""Proposals, ontology editing and automatic commit, without stores."""
import copy
import shutil
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path

import yaml

from context import git
from discovery import decision, proposals
from discovery.discover import write_proposals
from discovery.workspace import Workspace, write_yaml
from ontology import validate

ONTOLOGY_DIR = Path(__file__).resolve().parent.parent / "ontology"
REVIEWER = "Ana Revisora <ana@exemplo.test>"


def mapping_proposal(field="hx_ref", type_="Computacao", source="fonte_x"):
    classification = {"campo": field, "distintos": 6, "forma": "arn_aws", "taxas": {type_: 1.0},
                     "medida": {"tipo": type_, "valor": "minusculas", "chave": "id", "taxa": 1.0, "taxa_unica": 1.0,
                                "acertos": {"A": "a"}, "ambiguos": [], "falhas": []}}
    return proposals.from_mapping(source, None, classification, validate.load_ontology(), {"amostras": 5})


def relationship_proposal(dep_from, dep_to):
    c = {"fonte": "fonte_x", "de": {"local": "hx_ref", "campo": "hx_ref", "proposta": dep_from},
         "para": {"local": "dbx", "campo": "dbx", "proposta": dep_to}, "suporte": 36,
         "pares": [("a", "b")] * 6, "tipos_observados": {"de": ["Funcao", "Workload"], "para": ["Banco"]},
         "tipo_de": "Computacao", "tipo_para": "Banco",
         "cardinalidade": {"rotulo": "muitos_para_um"}, "relacao_existente": None}
    return proposals.from_relationship(c, ["ts"], validate.load_ontology(), {"amostras": 5},
                                {"existentes": 0, "fontes": []})


class Proposals(unittest.TestCase):
    def test_id_is_stable_and_depends_on_content(self):
        self.assertEqual(mapping_proposal()["id"], mapping_proposal()["id"])
        self.assertNotEqual(mapping_proposal()["id"], mapping_proposal(type_="Workload")["id"])

    def test_new_relationship_with_provisional_name_and_dependencies(self):
        m1, m2 = mapping_proposal(), mapping_proposal("dbx", "Banco")
        r = relationship_proposal(m1["id"], m2["id"])
        self.assertEqual(r["especie"], "relacao_nova")
        self.assertTrue(r["nome_provisorio"])
        self.assertEqual(r["relacao"], "LIGA_COMPUTACAO_BANCO")
        self.assertEqual(r["depende_de"], sorted([m1["id"], m2["id"]]))

    def test_valid_diff_with_dependencies(self):
        m1, m2 = mapping_proposal(), mapping_proposal("dbx", "Banco")
        r = relationship_proposal(m1["id"], m2["id"])
        by_id = {p["id"]: p for p in (m1, m2, r)}
        onto, ads = validate.load_ontology(), validate.load_adapters()
        self.assertEqual(proposals.validate_diff(onto, ads, r, by_id), [])
        o2, a2 = proposals.apply_diff(onto, ads, r, by_id)
        self.assertIn("LIGA_COMPUTACAO_BANCO", [x["nome"] for x in o2["relacoes"]])
        self.assertEqual(sorted(a2["fonte_x"]["entidades"]), ["dbx", "hx_ref"])
        self.assertNotIn("fonte_x", ads)  # the original does not change

    def test_invalid_diff(self):
        p = mapping_proposal()
        p["diff"]["adaptador"]["entidades"]["hx_ref"]["tipo"] = "TipoQueNaoExiste"
        errors = proposals.validate_diff(validate.load_ontology(), validate.load_adapters(), p)
        self.assertTrue(any("TipoQueNaoExiste" in e for e in errors), errors)

    def test_mapping_of_facts_source_becomes_target(self):
        ads = validate.load_adapters()
        snyk = copy.deepcopy(ads["snyk"])
        del snyk["entidades"]["repo"]
        snyk["fato"]["alvo"] = []
        classification = {"campo": "project.name", "distintos": 4, "forma": "caminho_de_repo",
                         "medida": {"tipo": "Repo", "valor": "url_repo", "chave": "id", "taxa": 1.0, "taxa_unica": 1.0,
                                    "acertos": {}, "ambiguos": [], "falhas": []}}
        p = proposals.from_mapping("snyk", snyk, classification, validate.load_ontology(), {"amostras": 5})
        self.assertTrue(p["diff"]["adaptador"]["vira_alvo_do_fato"])
        _, new_adapters = proposals.apply_diff(validate.load_ontology(), {"snyk": snyk}, p)
        self.assertEqual(new_adapters["snyk"]["fato"]["alvo"], ["project_name"])

    def test_rename(self):
        r = proposals.rename_relationship(relationship_proposal(None, None), "CONECTA_A")
        self.assertEqual((r["relacao"], r["diff"]["ontologia"]["relacao"]["nome"]), ("CONECTA_A", "CONECTA_A"))
        self.assertEqual(r["diff"]["adaptador"]["relacoes"][0]["rel"], "CONECTA_A")
        self.assertFalse(r["nome_provisorio"])


class OntologyEditing(unittest.TestCase):
    def test_adds_at_the_marker_and_keeps_comments(self):
        text = (ONTOLOGY_DIR / "ontology.yaml").read_text(encoding="utf-8")
        rel = {"nome": "CONECTA_A", "de": ["Computacao"], "para": ["Banco"], "descricao": "Proposta: x -> y."}
        new, version = decision.edit_ontology(text, rel, "rel-123")
        self.assertEqual(version, "0.2.0")
        comments = [l for l in text.splitlines() if l.lstrip().startswith("#")]
        self.assertTrue(all(c in new.splitlines() for c in comments))
        onto = yaml.safe_load(new)
        self.assertEqual(onto["versao"], "0.2.0")
        self.assertEqual(onto["relacoes"][-1], {**rel, "proposta": "rel-123"})
        self.assertEqual(validate.validate_ontology(onto), [])


class TemporaryWorkspace(unittest.TestCase):
    """A copy of the ontology in a temporary git repository."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        shutil.copytree(ONTOLOGY_DIR, root / "ontology")
        (root / "outro.txt").write_text("antes\n")
        for args in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "inicial"]):
            subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)
        self.workspace = Workspace(root)

    def tearDown(self):
        self.tmp.cleanup()

    def add_pending(self, p):
        write_yaml(self.workspace.folder("pending") / f"{p['id']}.yaml", p)
        return p["id"]

    def log(self, *args):
        return subprocess.run(["git", "-C", str(self.workspace.root), *args], capture_output=True, text=True).stdout


class Approval(TemporaryWorkspace):
    def test_approves_mapping_committing_only_the_decision_files(self):
        (self.workspace.root / "outro.txt").write_text("modificado e fora da decisão\n")
        id_ = self.add_pending(mapping_proposal())
        r = decision.approve(id_, REVIEWER, self.workspace, reprocess=False)
        self.assertEqual(self.log("log", "-1", "--format=%an <%ae>").strip(), REVIEWER)
        files = sorted(self.log("show", "--name-only", "--format=", "HEAD").split())
        self.assertEqual(files, ["ontology/adapters/fonte_x.yaml", "ontology/history.yaml",
                                    f"proposals/approved/{id_}.yaml"])
        self.assertIn("outro.txt", self.log("status", "--short"))
        self.assertEqual(r["ontology_version"], "0.1.0")  # only the adapter changed
        ad = validate.load_adapters(self.workspace.ontology)["fonte_x"]
        self.assertEqual(ad["entidades"]["hx_ref"]["proposta"], id_)
        self.assertEqual(self.workspace.locate(id_)[0], "approved")

    def test_new_relationship_requires_name_and_dependencies(self):
        m1, m2 = mapping_proposal(), mapping_proposal("dbx", "Banco")
        rel = relationship_proposal(m1["id"], m2["id"])
        for p in (m1, m2, rel):
            self.add_pending(p)
        before = (self.workspace.ontology / "ontology.yaml").read_text(encoding="utf-8")
        with self.assertRaisesRegex(decision.Refusal, "depends on"):
            decision.approve(rel["id"], REVIEWER, self.workspace, relationship_name="CONECTA_A", reprocess=False)
        decision.approve(m1["id"], REVIEWER, self.workspace, reprocess=False)
        decision.approve(m2["id"], REVIEWER, self.workspace, reprocess=False)
        with self.assertRaisesRegex(decision.Refusal, "final name"):
            decision.approve(rel["id"], REVIEWER, self.workspace, reprocess=False)
        self.assertEqual((self.workspace.ontology / "ontology.yaml").read_text(encoding="utf-8"), before)
        r = decision.approve(rel["id"], REVIEWER, self.workspace, relationship_name="CONECTA_A", reprocess=False)
        self.assertEqual(r["ontology_version"], "0.2.0")
        onto = validate.load_ontology(self.workspace.ontology)
        self.assertIn("CONECTA_A", [x["nome"] for x in onto["relacoes"]])
        history = yaml.safe_load(self.workspace.history.read_text(encoding="utf-8"))
        self.assertEqual([h["versao"] for h in history], ["0.1.0", "0.1.0", "0.2.0"])
        self.assertEqual(history[-1]["aprovado_por"], REVIEWER)
        self.assertEqual(validate.validate_all(self.workspace.ontology)[2], [])

    def test_reviewer_without_email_is_refused(self):
        id_ = self.add_pending(mapping_proposal())
        with self.assertRaisesRegex(decision.Refusal, "Name <email>"):
            decision.approve(id_, "ana", self.workspace, reprocess=False)

    def test_commit_failure_restores_the_files(self):
        id_ = self.add_pending(mapping_proposal())
        subprocess.run(["git", "-C", str(self.workspace.root), "update-ref", "-d", "HEAD"], check=True)
        with self.assertRaisesRegex(decision.Refusal, "initial commit"):
            decision.approve(id_, REVIEWER, self.workspace, reprocess=False)
        self.assertEqual(self.workspace.locate(id_)[0], "pending")
        self.assertFalse((self.workspace.adapters / "fonte_x.yaml").exists())
        self.assertFalse(self.workspace.history.exists())

    def test_parallel_approvals_make_two_commits(self):
        ids = [self.add_pending(mapping_proposal()), self.add_pending(mapping_proposal("dbx", "Banco"))]
        errors = []

        def approve_one(i):
            try:
                decision.approve(i, REVIEWER, self.workspace, reprocess=False)
            except Exception as e:  # pragma: no cover
                errors.append(e)
        threads = [threading.Thread(target=approve_one, args=(i,)) for i in ids]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errors, [])
        self.assertEqual(len(self.log("log", "--format=%H").split()), 3)
        ad = validate.load_adapters(self.workspace.ontology)["fonte_x"]
        self.assertEqual(sorted(ad["entidades"]), ["dbx", "hx_ref"])

    def test_rejection_with_reason_and_signature_filter(self):
        p = mapping_proposal()
        p["assinatura"] = proposals.signature(p)
        self.add_pending(p)
        with self.assertRaisesRegex(decision.Refusal, "reason"):
            decision.reject(p["id"], REVIEWER, " ", self.workspace)
        r = decision.reject(p["id"], REVIEWER, "o campo é um ID de log", self.workspace)
        self.assertTrue(r["commit"])
        self.assertEqual(self.workspace.locate(p["id"])[0], "rejected")
        # The same proposal, with the same evidence, does not come back.
        self.assertEqual(write_proposals(self.workspace, [copy.deepcopy(p)]), [])
        # With other evidence, it comes back as pending.
        other = copy.deepcopy(p)
        other["evidencia"]["taxa"] = 0.9
        other["assinatura"] = proposals.signature(other)
        self.assertEqual(len(write_proposals(self.workspace, [other])), 1)
        self.assertEqual(self.workspace.locate(p["id"])[0], "pending")


class Git(TemporaryWorkspace):
    def test_invalid_author(self):
        with self.assertRaises(git.GitError):
            git.commit(self.workspace.root, [self.workspace.root / "outro.txt"], "x", "sem email")


if __name__ == "__main__":
    unittest.main()
