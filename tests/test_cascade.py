import unittest

from context import cascade

SCOPES = {
    "org": {"nome": "org", "nivel": "organizacao", "pai": None},
    "pasta": {"nome": "pasta", "nivel": "agrupador", "pai": "org"},
    "proj-a": {"nome": "proj-a", "nivel": "escopo", "pai": "pasta"},
    "proj-b": {"nome": "proj-b", "nivel": "escopo", "pai": "pasta"},
    "proj-c": {"nome": "proj-c", "nivel": "escopo", "pai": "org"},
    "org2": {"nome": "org2", "nivel": "organizacao", "pai": None},
    "proj-d": {"nome": "proj-d", "nivel": "escopo", "pai": "org2"},
}
RESOURCES = [
    {"id": "r-direto", "nome": "api", "escopo": "proj-a"},
    {"id": "r-escopo", "nome": "banco", "escopo": "proj-a"},
    {"id": "r-agrupador", "nome": "fila", "escopo": "proj-b"},
    {"id": "r-organizacao", "nome": "vm", "escopo": "proj-c"},
    {"id": "r-orfao", "nome": "vm", "escopo": "proj-d"},
]


def row(type_, scope, name="", bu="", owner=""):
    return {"tipo_alvo": type_, "escopo": scope, "nome": name, "bu": bu, "dono": owner,
            "atualizado_em": "2026-01-01"}


SPREADSHEET = [
    row("recurso", "proj-a", "api", bu="Direta", owner="dono-direto"),
    row("escopo", "proj-a", bu="DoProjeto", owner="dono-projeto"),
    row("agrupador", "pasta", bu="DaPasta"),
    row("organizacao", "org", bu="DaOrg", owner="dono-org"),
]


class Cascade(unittest.TestCase):
    def setUp(self):
        self.resolved, self.pending = cascade.resolve(RESOURCES, SCOPES, SPREADSHEET)

    def level(self, resource, attribute):
        return self.resolved[resource][attribute]["nivel_de_origem"]

    def test_the_most_specific_wins(self):
        self.assertEqual(self.resolved["r-direto"]["bu"]["valor"], "Direta")
        self.assertEqual(self.level("r-direto", "bu"), "direto")

    def test_inherits_from_the_scope(self):
        self.assertEqual(self.resolved["r-escopo"]["bu"]["valor"], "DoProjeto")
        self.assertEqual(self.level("r-escopo", "bu"), "escopo")

    def test_inherits_from_the_grouping(self):
        self.assertEqual(self.resolved["r-agrupador"]["bu"]["valor"], "DaPasta")
        self.assertEqual(self.level("r-agrupador", "bu"), "agrupador")

    def test_inherits_from_the_organization(self):
        self.assertEqual(self.resolved["r-organizacao"]["bu"]["valor"], "DaOrg")
        self.assertEqual(self.level("r-organizacao", "bu"), "organizacao")

    def test_each_attribute_climbs_on_its_own(self):
        # The folder defines the BU but not the owner, so the owner comes from the organization.
        self.assertEqual(self.level("r-agrupador", "bu"), "agrupador")
        self.assertEqual(self.resolved["r-agrupador"]["dono"]["valor"], "dono-org")
        self.assertEqual(self.level("r-agrupador", "dono"), "organizacao")

    def test_no_answer_becomes_pending(self):
        self.assertEqual(self.resolved["r-orfao"], {})
        self.assertIn("r-orfao", self.pending["sem_bu"])
        self.assertIn("r-orfao", self.pending["sem_dono"])

    def test_unmatched_rows(self):
        spreadsheet = SPREADSHEET + [row("recurso", "proj-a", "nao-existe", bu="X"),
                                     row("escopo", "proj-fantasma", bu="Y")]
        _, pending = cascade.resolve(RESOURCES, SCOPES, spreadsheet)
        reasons = {l["nome"] or l["escopo"]: l["motivo"] for l in pending["linhas_sem_correspondencia"]}
        self.assertEqual(reasons, {"nao-existe": "recurso não encontrado no escopo",
                                   "proj-fantasma": "escopo desconhecido"})

    def test_name_only_matches_inside_the_scope(self):
        # "vm" exists in proj-c and proj-d; the proj-c row must not apply to proj-d.
        spreadsheet = [row("recurso", "proj-c", "vm", bu="SoDoC")]
        resolved, _ = cascade.resolve(RESOURCES, SCOPES, spreadsheet)
        self.assertEqual(resolved["r-organizacao"]["bu"]["valor"], "SoDoC")
        self.assertNotIn("bu", resolved["r-orfao"])

    def test_summary_by_level(self):
        self.assertEqual(cascade.summary_by_level(self.resolved, "bu"),
                         {"direto": 1, "escopo": 1, "agrupador": 1, "organizacao": 1, "sem_resposta": 1})


class DerivationFromExecution(unittest.TestCase):
    """Images and repositories inherit from whoever runs the code."""

    def setUp(self):
        self.resolved, _ = cascade.resolve(RESOURCES, SCOPES, SPREADSHEET)

    def derive(self, runs, built_from=()):
        return cascade.derive_from_execution(self.resolved, runs, list(built_from))

    def test_image_inherits_from_whoever_runs_it(self):
        derived, _ = self.derive([("r-escopo", "img")])
        bu = derived["img"]["bu"]
        self.assertEqual(bu["valores"], ["DoProjeto"])
        self.assertEqual(bu["nivel_de_origem"], "execucao")
        self.assertEqual(bu["origem"], ["r-escopo"])

    def test_repo_inherits_through_the_image(self):
        derived, _ = self.derive([("r-escopo", "img")], [("img", "repo")])
        self.assertEqual(derived["repo"]["bu"]["valores"], ["DoProjeto"])

    def test_runners_that_agree_give_one_value(self):
        derived, _ = self.derive([("r-direto", "img"), ("r-direto", "img2")], [("img", "repo"), ("img2", "repo")])
        self.assertEqual(derived["repo"]["bu"]["valores"], ["Direta"])
        self.assertEqual(derived["repo"]["bu"]["origem"], ["r-direto"])

    def test_runners_that_disagree_keep_every_value(self):
        derived, _ = self.derive([("r-escopo", "img"), ("r-agrupador", "img")])
        self.assertEqual(derived["img"]["bu"]["valores"], ["DaPasta", "DoProjeto"])
        self.assertEqual(derived["img"]["bu"]["origem"], ["r-agrupador", "r-escopo"])

    def test_runner_without_value_is_ignored(self):
        derived, _ = self.derive([("r-escopo", "img"), ("r-orfao", "img")])
        self.assertEqual(derived["img"]["bu"]["origem"], ["r-escopo"])

    def test_code_without_execution_becomes_pending(self):
        derived, pending = self.derive([], [("img-parada", "repo-parado")])
        self.assertEqual(derived["repo-parado"], {})
        self.assertEqual(pending["codigo_sem_bu"], ["img-parada", "repo-parado"])

    def test_code_run_only_by_orphans_becomes_pending(self):
        _, pending = self.derive([("r-orfao", "img")])
        self.assertEqual(pending["codigo_sem_bu"], ["img"])
        self.assertEqual(pending["codigo_sem_dono"], ["img"])

    def test_values_of_direct_and_derived_entries(self):
        self.assertEqual(cascade.values(self.resolved["r-direto"]["bu"]), ["Direta"])
        derived, _ = self.derive([("r-escopo", "img"), ("r-agrupador", "img")])
        self.assertEqual(cascade.values(derived["img"]["bu"]), ["DaPasta", "DoProjeto"])


if __name__ == "__main__":
    unittest.main()
