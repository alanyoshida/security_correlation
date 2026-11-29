import unittest

from context import cascade

SCOPES = {
    "org": {"name": "org", "level": "organization", "parent": None},
    "folder": {"name": "folder", "level": "group", "parent": "org"},
    "proj-a": {"name": "proj-a", "level": "scope", "parent": "folder"},
    "proj-b": {"name": "proj-b", "level": "scope", "parent": "folder"},
    "proj-c": {"name": "proj-c", "level": "scope", "parent": "org"},
    "org2": {"name": "org2", "level": "organization", "parent": None},
    "proj-d": {"name": "proj-d", "level": "scope", "parent": "org2"},
}
RESOURCES = [
    {"id": "r-direct", "name": "api", "scope": "proj-a"},
    {"id": "r-scope", "name": "database", "scope": "proj-a"},
    {"id": "r-group", "name": "queue", "scope": "proj-b"},
    {"id": "r-organization", "name": "vm", "scope": "proj-c"},
    {"id": "r-orphan", "name": "vm", "scope": "proj-d"},
]


def row(type_, scope, name="", business_unit="", owner=""):
    return {"target_type": type_, "scope": scope, "name": name, "business_unit": business_unit, "owner": owner,
            "updated_at": "2026-01-01"}


SPREADSHEET = [
    row("resource", "proj-a", "api", business_unit="Direta", owner="owner-direct"),
    row("scope", "proj-a", business_unit="DoProjeto", owner="owner-project"),
    row("group", "folder", business_unit="DaPasta"),
    row("organization", "org", business_unit="DaOrg", owner="owner-org"),
]


class Cascade(unittest.TestCase):
    def setUp(self):
        self.resolved, self.pending = cascade.resolve(RESOURCES, SCOPES, SPREADSHEET)

    def level(self, resource, attribute):
        return self.resolved[resource][attribute]["origin_level"]

    def test_the_most_specific_wins(self):
        self.assertEqual(self.resolved["r-direct"]["business_unit"]["value"], "Direta")
        self.assertEqual(self.level("r-direct", "business_unit"), "direct")

    def test_inherits_from_the_scope(self):
        self.assertEqual(self.resolved["r-scope"]["business_unit"]["value"], "DoProjeto")
        self.assertEqual(self.level("r-scope", "business_unit"), "scope")

    def test_inherits_from_the_grouping(self):
        self.assertEqual(self.resolved["r-group"]["business_unit"]["value"], "DaPasta")
        self.assertEqual(self.level("r-group", "business_unit"), "group")

    def test_inherits_from_the_organization(self):
        self.assertEqual(self.resolved["r-organization"]["business_unit"]["value"], "DaOrg")
        self.assertEqual(self.level("r-organization", "business_unit"), "organization")

    def test_each_attribute_climbs_on_its_own(self):
        # The folder defines the BU but not the owner, so the owner comes from the organization.
        self.assertEqual(self.level("r-group", "business_unit"), "group")
        self.assertEqual(self.resolved["r-group"]["owner"]["value"], "owner-org")
        self.assertEqual(self.level("r-group", "owner"), "organization")

    def test_no_answer_becomes_pending(self):
        self.assertEqual(self.resolved["r-orphan"], {})
        self.assertIn("r-orphan", self.pending["without_business_unit"])
        self.assertIn("r-orphan", self.pending["without_owner"])

    def test_unmatched_rows(self):
        spreadsheet = SPREADSHEET + [row("resource", "proj-a", "nao-existe", business_unit="X"),
                                     row("scope", "proj-fantasma", business_unit="Y")]
        _, pending = cascade.resolve(RESOURCES, SCOPES, spreadsheet)
        reasons = {l["name"] or l["scope"]: l["reason"] for l in pending["unmatched_rows"]}
        self.assertEqual(reasons, {"nao-existe": "resource not found in the scope",
                                   "proj-fantasma": "unknown scope"})

    def test_name_only_matches_inside_the_scope(self):
        # "vm" exists in proj-c and proj-d; the proj-c row must not apply to proj-d.
        spreadsheet = [row("resource", "proj-c", "vm", business_unit="SoDoC")]
        resolved, _ = cascade.resolve(RESOURCES, SCOPES, spreadsheet)
        self.assertEqual(resolved["r-organization"]["business_unit"]["value"], "SoDoC")
        self.assertNotIn("business_unit", resolved["r-orphan"])

    def test_summary_by_level(self):
        self.assertEqual(cascade.summary_by_level(self.resolved, "business_unit"),
                         {"direct": 1, "scope": 1, "group": 1, "organization": 1, "no_answer": 1})


class DerivationFromExecution(unittest.TestCase):
    """Images and repositories inherit from whoever runs the code."""

    def setUp(self):
        self.resolved, _ = cascade.resolve(RESOURCES, SCOPES, SPREADSHEET)

    def derive(self, runs, built_from=()):
        return cascade.derive_from_execution(self.resolved, runs, list(built_from))

    def test_image_inherits_from_whoever_runs_it(self):
        derived, _ = self.derive([("r-scope", "img")])
        bu = derived["img"]["business_unit"]
        self.assertEqual(bu["values"], ["DoProjeto"])
        self.assertEqual(bu["origin_level"], "execution")
        self.assertEqual(bu["origin"], ["r-scope"])

    def test_repo_inherits_through_the_image(self):
        derived, _ = self.derive([("r-scope", "img")], [("img", "repo")])
        self.assertEqual(derived["repo"]["business_unit"]["values"], ["DoProjeto"])

    def test_runners_that_agree_give_one_value(self):
        derived, _ = self.derive([("r-direct", "img"), ("r-direct", "img2")], [("img", "repo"), ("img2", "repo")])
        self.assertEqual(derived["repo"]["business_unit"]["values"], ["Direta"])
        self.assertEqual(derived["repo"]["business_unit"]["origin"], ["r-direct"])

    def test_runners_that_disagree_keep_every_value(self):
        derived, _ = self.derive([("r-scope", "img"), ("r-group", "img")])
        self.assertEqual(derived["img"]["business_unit"]["values"], ["DaPasta", "DoProjeto"])
        self.assertEqual(derived["img"]["business_unit"]["origin"], ["r-group", "r-scope"])

    def test_runner_without_value_is_ignored(self):
        derived, _ = self.derive([("r-scope", "img"), ("r-orphan", "img")])
        self.assertEqual(derived["img"]["business_unit"]["origin"], ["r-scope"])

    def test_code_without_execution_becomes_pending(self):
        derived, pending = self.derive([], [("img-parada", "repo-parado")])
        self.assertEqual(derived["repo-parado"], {})
        self.assertEqual(pending["code_without_business_unit"], ["img-parada", "repo-parado"])

    def test_code_run_only_by_orphans_becomes_pending(self):
        _, pending = self.derive([("r-orphan", "img")])
        self.assertEqual(pending["code_without_business_unit"], ["img"])
        self.assertEqual(pending["code_without_owner"], ["img"])

    def test_values_of_direct_and_derived_entries(self):
        self.assertEqual(cascade.values(self.resolved["r-direct"]["business_unit"]), ["Direta"])
        derived, _ = self.derive([("r-scope", "img"), ("r-group", "img")])
        self.assertEqual(cascade.values(derived["img"]["business_unit"]), ["DaPasta", "DoProjeto"])


if __name__ == "__main__":
    unittest.main()
