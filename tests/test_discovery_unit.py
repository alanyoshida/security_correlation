"""Propostas, edição da ontologia e commit automático, sem armazenamentos."""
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

ONTOLOGIA = Path(__file__).resolve().parent.parent / "ontology"
REVISOR = "Ana Revisora <ana@exemplo.test>"


def proposta_de_mapeamento(campo="hx_ref", tipo="Computacao", fonte="fonte_x"):
    classificacao = {"campo": campo, "distintos": 6, "forma": "arn_aws", "taxas": {tipo: 1.0},
                     "medida": {"tipo": tipo, "valor": "minusculas", "chave": "id", "taxa": 1.0, "taxa_unica": 1.0,
                                "acertos": {"A": "a"}, "ambiguos": [], "falhas": []}}
    return proposals.from_mapping(fonte, None, classificacao, validate.load_ontology(), {"amostras": 5})


def proposta_de_relacao(dep_de, dep_para):
    c = {"fonte": "fonte_x", "de": {"local": "hx_ref", "campo": "hx_ref", "proposta": dep_de},
         "para": {"local": "dbx", "campo": "dbx", "proposta": dep_para}, "suporte": 36,
         "pares": [("a", "b")] * 6, "tipos_observados": {"de": ["Funcao", "Workload"], "para": ["Banco"]},
         "tipo_de": "Computacao", "tipo_para": "Banco",
         "cardinalidade": {"rotulo": "muitos_para_um"}, "relacao_existente": None}
    return proposals.from_relationship(c, ["ts"], validate.load_ontology(), {"amostras": 5},
                                {"existentes": 0, "fontes": []})


class Propostas(unittest.TestCase):
    def test_id_estavel_e_dependente_do_conteudo(self):
        self.assertEqual(proposta_de_mapeamento()["id"], proposta_de_mapeamento()["id"])
        self.assertNotEqual(proposta_de_mapeamento()["id"], proposta_de_mapeamento(tipo="Workload")["id"])

    def test_relacao_nova_com_nome_provisorio_e_dependencias(self):
        m1, m2 = proposta_de_mapeamento(), proposta_de_mapeamento("dbx", "Banco")
        r = proposta_de_relacao(m1["id"], m2["id"])
        self.assertEqual(r["especie"], "relacao_nova")
        self.assertTrue(r["nome_provisorio"])
        self.assertEqual(r["relacao"], "LIGA_COMPUTACAO_BANCO")
        self.assertEqual(r["depende_de"], sorted([m1["id"], m2["id"]]))

    def test_diff_valido_com_dependencias(self):
        m1, m2 = proposta_de_mapeamento(), proposta_de_mapeamento("dbx", "Banco")
        r = proposta_de_relacao(m1["id"], m2["id"])
        por_id = {p["id"]: p for p in (m1, m2, r)}
        onto, ads = validate.load_ontology(), validate.load_adapters()
        self.assertEqual(proposals.validate_diff(onto, ads, r, por_id), [])
        o2, a2 = proposals.apply_diff(onto, ads, r, por_id)
        self.assertIn("LIGA_COMPUTACAO_BANCO", [x["nome"] for x in o2["relacoes"]])
        self.assertEqual(sorted(a2["fonte_x"]["entidades"]), ["dbx", "hx_ref"])
        self.assertNotIn("fonte_x", ads)  # o original não muda

    def test_diff_invalido(self):
        p = proposta_de_mapeamento()
        p["diff"]["adaptador"]["entidades"]["hx_ref"]["tipo"] = "TipoQueNaoExiste"
        erros = proposals.validate_diff(validate.load_ontology(), validate.load_adapters(), p)
        self.assertTrue(any("TipoQueNaoExiste" in e for e in erros), erros)

    def test_mapeamento_de_fonte_de_fatos_vira_alvo(self):
        ads = validate.load_adapters()
        snyk = copy.deepcopy(ads["snyk"])
        del snyk["entidades"]["repo"]
        snyk["fato"]["alvo"] = []
        classificacao = {"campo": "project.name", "distintos": 4, "forma": "caminho_de_repo",
                         "medida": {"tipo": "Repo", "valor": "url_repo", "chave": "id", "taxa": 1.0, "taxa_unica": 1.0,
                                    "acertos": {}, "ambiguos": [], "falhas": []}}
        p = proposals.from_mapping("snyk", snyk, classificacao, validate.load_ontology(), {"amostras": 5})
        self.assertTrue(p["diff"]["adaptador"]["vira_alvo_do_fato"])
        _, novos = proposals.apply_diff(validate.load_ontology(), {"snyk": snyk}, p)
        self.assertEqual(novos["snyk"]["fato"]["alvo"], ["project_name"])

    def test_renomear(self):
        r = proposals.rename_relationship(proposta_de_relacao(None, None), "CONECTA_A")
        self.assertEqual((r["relacao"], r["diff"]["ontologia"]["relacao"]["nome"]), ("CONECTA_A", "CONECTA_A"))
        self.assertEqual(r["diff"]["adaptador"]["relacoes"][0]["rel"], "CONECTA_A")
        self.assertFalse(r["nome_provisorio"])


class EdicaoDaOntologia(unittest.TestCase):
    def test_acrescenta_no_marcador_e_mantem_comentarios(self):
        texto = (ONTOLOGIA / "ontology.yaml").read_text(encoding="utf-8")
        rel = {"nome": "CONECTA_A", "de": ["Computacao"], "para": ["Banco"], "descricao": "Proposta: x -> y."}
        novo, versao = decision.edit_ontology(texto, rel, "rel-123")
        self.assertEqual(versao, "0.2.0")
        comentarios = [l for l in texto.splitlines() if l.lstrip().startswith("#")]
        self.assertTrue(all(c in novo.splitlines() for c in comentarios))
        onto = yaml.safe_load(novo)
        self.assertEqual(onto["versao"], "0.2.0")
        self.assertEqual(onto["relacoes"][-1], {**rel, "proposta": "rel-123"})
        self.assertEqual(validate.validate_ontology(onto), [])


class EspacoTemporario(unittest.TestCase):
    """Uma cópia da ontologia num repositório git temporário."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        raiz = Path(self.tmp.name)
        shutil.copytree(ONTOLOGIA, raiz / "ontology")
        (raiz / "outro.txt").write_text("antes\n")
        for args in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "inicial"]):
            subprocess.run(["git", "-C", str(raiz), *args], check=True, capture_output=True)
        self.espaco = Workspace(raiz)

    def tearDown(self):
        self.tmp.cleanup()

    def pendente(self, p):
        write_yaml(self.espaco.folder("pending") / f"{p['id']}.yaml", p)
        return p["id"]

    def log(self, *args):
        return subprocess.run(["git", "-C", str(self.espaco.root), *args], capture_output=True, text=True).stdout


class Aprovacao(EspacoTemporario):
    def test_aprova_mapeamento_com_commit_so_dos_arquivos_da_decisao(self):
        (self.espaco.root / "outro.txt").write_text("modificado e fora da decisão\n")
        id_ = self.pendente(proposta_de_mapeamento())
        r = decision.approve(id_, REVISOR, self.espaco, reprocess=False)
        self.assertEqual(self.log("log", "-1", "--format=%an <%ae>").strip(), REVISOR)
        arquivos = sorted(self.log("show", "--name-only", "--format=", "HEAD").split())
        self.assertEqual(arquivos, ["ontology/adapters/fonte_x.yaml", "ontology/history.yaml",
                                    f"proposals/approved/{id_}.yaml"])
        self.assertIn("outro.txt", self.log("status", "--short"))
        self.assertEqual(r["ontology_version"], "0.1.0")  # só o adaptador mudou
        ad = validate.load_adapters(self.espaco.ontology)["fonte_x"]
        self.assertEqual(ad["entidades"]["hx_ref"]["proposta"], id_)
        self.assertEqual(self.espaco.locate(id_)[0], "approved")

    def test_relacao_nova_exige_nome_e_dependencias(self):
        m1, m2 = proposta_de_mapeamento(), proposta_de_mapeamento("dbx", "Banco")
        rel = proposta_de_relacao(m1["id"], m2["id"])
        for p in (m1, m2, rel):
            self.pendente(p)
        antes = (self.espaco.ontology / "ontology.yaml").read_text(encoding="utf-8")
        with self.assertRaisesRegex(decision.Refusal, "depends on"):
            decision.approve(rel["id"], REVISOR, self.espaco, relationship_name="CONECTA_A", reprocess=False)
        decision.approve(m1["id"], REVISOR, self.espaco, reprocess=False)
        decision.approve(m2["id"], REVISOR, self.espaco, reprocess=False)
        with self.assertRaisesRegex(decision.Refusal, "final name"):
            decision.approve(rel["id"], REVISOR, self.espaco, reprocess=False)
        self.assertEqual((self.espaco.ontology / "ontology.yaml").read_text(encoding="utf-8"), antes)
        r = decision.approve(rel["id"], REVISOR, self.espaco, relationship_name="CONECTA_A", reprocess=False)
        self.assertEqual(r["ontology_version"], "0.2.0")
        onto = validate.load_ontology(self.espaco.ontology)
        self.assertIn("CONECTA_A", [x["nome"] for x in onto["relacoes"]])
        historico = yaml.safe_load(self.espaco.history.read_text(encoding="utf-8"))
        self.assertEqual([h["versao"] for h in historico], ["0.1.0", "0.1.0", "0.2.0"])
        self.assertEqual(historico[-1]["aprovado_por"], REVISOR)
        self.assertEqual(validate.validate_all(self.espaco.ontology)[2], [])

    def test_revisor_sem_email_e_recusado(self):
        id_ = self.pendente(proposta_de_mapeamento())
        with self.assertRaisesRegex(decision.Refusal, "Name <email>"):
            decision.approve(id_, "ana", self.espaco, reprocess=False)

    def test_falha_no_commit_restaura_os_arquivos(self):
        id_ = self.pendente(proposta_de_mapeamento())
        subprocess.run(["git", "-C", str(self.espaco.root), "update-ref", "-d", "HEAD"], check=True)
        with self.assertRaisesRegex(decision.Refusal, "initial commit"):
            decision.approve(id_, REVISOR, self.espaco, reprocess=False)
        self.assertEqual(self.espaco.locate(id_)[0], "pending")
        self.assertFalse((self.espaco.adapters / "fonte_x.yaml").exists())
        self.assertFalse(self.espaco.history.exists())

    def test_aprovacoes_em_paralelo_geram_dois_commits(self):
        ids = [self.pendente(proposta_de_mapeamento()), self.pendente(proposta_de_mapeamento("dbx", "Banco"))]
        erros = []

        def aprovar(i):
            try:
                decision.approve(i, REVISOR, self.espaco, reprocess=False)
            except Exception as e:  # pragma: no cover
                erros.append(e)
        threads = [threading.Thread(target=aprovar, args=(i,)) for i in ids]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(erros, [])
        self.assertEqual(len(self.log("log", "--format=%H").split()), 3)
        ad = validate.load_adapters(self.espaco.ontology)["fonte_x"]
        self.assertEqual(sorted(ad["entidades"]), ["dbx", "hx_ref"])

    def test_rejeicao_com_motivo_e_filtro_por_assinatura(self):
        p = proposta_de_mapeamento()
        p["assinatura"] = proposals.signature(p)
        self.pendente(p)
        with self.assertRaisesRegex(decision.Refusal, "reason"):
            decision.reject(p["id"], REVISOR, " ", self.espaco)
        r = decision.reject(p["id"], REVISOR, "o campo é um ID de log", self.espaco)
        self.assertTrue(r["commit"])
        self.assertEqual(self.espaco.locate(p["id"])[0], "rejected")
        # A mesma proposta, com a mesma evidência, não volta.
        self.assertEqual(write_proposals(self.espaco, [copy.deepcopy(p)]), [])
        # Com outra evidência, volta como pendente.
        outra = copy.deepcopy(p)
        outra["evidencia"]["taxa"] = 0.9
        outra["assinatura"] = proposals.signature(outra)
        self.assertEqual(len(write_proposals(self.espaco, [outra])), 1)
        self.assertEqual(self.espaco.locate(p["id"])[0], "pending")


class Git(EspacoTemporario):
    def test_autor_invalido(self):
        with self.assertRaises(git.GitError):
            git.commit(self.espaco.root, [self.espaco.root / "outro.txt"], "x", "sem email")


if __name__ == "__main__":
    unittest.main()
