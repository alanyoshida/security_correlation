"""Conversion of the Portuguese data files to COGL 1.0, and equivalence of the content.

tests/data/old_format holds a copy of the project's files before the conversion.
"""
import shutil
import tempfile
import unittest
from pathlib import Path

import yaml

from cogl import language

from ontology import migrate

ROOT = Path(__file__).resolve().parent.parent
OLD = Path(__file__).resolve().parent / "data" / "old_format"
NAME_MAP = yaml.safe_load((ROOT / "ontology" / "name_map.yaml").read_text(encoding="utf-8"))


def old_layout(root):
    """Project layout with the old files, under root."""
    (root / "ontology" / "grammar").mkdir(parents=True)
    shutil.copy(OLD / "ontology.yaml", root / "ontology" / "ontology.yaml")
    shutil.copytree(OLD / "adapters", root / "ontology" / "adapters")
    shutil.copytree(OLD / "patterns", root / "ontology" / "patterns")
    (root / "proposals").mkdir()
    shutil.copytree(OLD / "proposals", root / "proposals" / "pending")
    (root / "discovery").mkdir()
    shutil.copy(OLD / "thresholds.yaml", root / "discovery" / "thresholds.yaml")


def essence_of_old(old):
    """What must survive the conversion, in English names."""
    t, r, v = NAME_MAP["types"], NAME_MAP["relationships"], NAME_MAP["values"]["storage"]
    types = {}
    for name, spec in old["tipos"].items():
        spec = spec or {}
        types[t[name]] = (t.get(spec.get("pai")), bool(spec.get("abstrato")), v.get(spec.get("armazenamento")),
                          spec.get("indice") and NAME_MAP["indices"][spec["indice"]],
                          spec.get("chave") and NAME_MAP["key_names"][spec["chave"]])
    rels = {r[x["nome"]]: (sorted(t[a] for a in x["de"]), sorted(t[b] for b in x["para"]),
                           v.get(x.get("armazenamento"), "graph"), bool(x.get("transitiva"))) for x in old["relacoes"]}
    return types, rels


# Added to the ontology after the conversion, by later changes (they have no counterpart in the old file).
ADDED_AFTER_CONVERSION = {
    "types": {"EntryPoint", "Internet", "CrownJewel",  # attack-paths
              "ExternalEndpoint", "NetworkFlow",  # network-flows
              "DataAccess",  # data-access-logs
              "ApiCall",  # cloudtrail-management-events
              "Snapshot", "Backup", "ConfigChange",  # resource-config
              "IdentityProvider", "AccessPolicy"},  # identity-provider-config
    "relationships": {"EXPOSES", "ROUTES_TO", "DESIGNATES",  # attack-paths
                      "CONNECTS_TO", "FLOWS_FROM",  # network-flows
                      "TOUCHES", "PERFORMED_BY",  # data-access-logs
                      "ACTS_ON",  # cloudtrail-management-events
                      "SNAPSHOT_OF", "BACKUP_OF", "CHANGES",  # resource-config
                      "AUTHENTICATED_BY", "TRUSTS", "DEFINED_IN", "APPLIES_TO"},  # identity-provider-config
}


def essence_of_new(new):
    types = {name: ((spec or {}).get("is_a"), bool((spec or {}).get("abstract")), (spec or {}).get("storage"),
                    (spec or {}).get("index"), (spec or {}).get("key")) for name, spec in new["types"].items()
             if name not in ADDED_AFTER_CONVERSION["types"]}
    rels = {x["name"]: (sorted(x["from"]), sorted(x["to"]), x.get("storage", "graph"), bool(x.get("transitive")))
            for x in new["relationships"] if x["name"] not in ADDED_AFTER_CONVERSION["relationships"]}
    return types, rels


class Conversion(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        old_layout(self.root)
        self.changed = migrate.migrate(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_every_converted_file_follows_its_grammar(self):
        _, found = language.check_text((self.root / "ontology" / "ontology.yaml").read_text(encoding="utf-8"))
        self.assertEqual(found, [])
        for folder, kind in (("ontology/adapters", "adapter"), ("ontology/patterns", "pattern"),
                             ("proposals/pending", "proposal")):
            for path in (self.root / folder).glob("*.yaml"):
                with self.subTest(file=path.name):
                    self.assertEqual(language.check_text(path.read_text(encoding="utf-8"), kind)[1], [])

    def test_counts_are_kept(self):
        old = yaml.safe_load((OLD / "ontology.yaml").read_text(encoding="utf-8"))
        new = yaml.safe_load((self.root / "ontology" / "ontology.yaml").read_text(encoding="utf-8"))
        self.assertEqual((len(new["types"]), len(new["relationships"])), (len(old["tipos"]), len(old["relacoes"])))
        self.assertEqual((len(new["types"]), len(new["relationships"])), (27, 16))
        self.assertEqual(len(list((self.root / "ontology" / "adapters").glob("*.yaml"))), 4)
        self.assertEqual(len(list((self.root / "ontology" / "patterns").glob("*.yaml"))), 2)
        self.assertEqual(len(list((self.root / "proposals" / "pending").glob("*.yaml"))), 7)

    def test_content_is_equivalent(self):
        old = yaml.safe_load((OLD / "ontology.yaml").read_text(encoding="utf-8"))
        new = yaml.safe_load((self.root / "ontology" / "ontology.yaml").read_text(encoding="utf-8"))
        self.assertEqual(essence_of_new(new), essence_of_old(old))

    def test_proposals_stay_pending_and_references_follow_the_new_ids(self):
        proposals = {p.stem: yaml.safe_load(p.read_text(encoding="utf-8"))
                     for p in (self.root / "proposals" / "pending").glob("*.yaml")}
        for id_, p in proposals.items():
            self.assertEqual(p["id"], id_)
            self.assertEqual(p["state"], "pending")
            self.assertEqual(p["decision"], None)
            for dep in p.get("depends_on") or []:
                self.assertIn(dep, proposals)
        new_relationship = next(p for p in proposals.values() if p["kind"] == "new_relationship")
        self.assertEqual(new_relationship["relationship"], "LINKS_COMPUTE_DATABASE")
        self.assertEqual(new_relationship["diff"]["adapter"]["relationships"][0]["id"],
                         "hx_ref_links_compute_database_dbx")

    def test_comments_above_sections_are_kept(self):
        text = (self.root / "ontology" / "ontology.yaml").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("# Ontologia do Grafo de Contexto de Segurança"))
        self.assertEqual(text.count("# Ontologia do Grafo de Contexto de Segurança"), 1)
        self.assertIn("  # --- Approved by proposal ---", text)
        self.assertNotIn("Aprovadas por proposta", text)

    def test_second_run_changes_nothing(self):
        before = {p: p.read_bytes() for p in self.root.rglob("*.yaml")}
        self.assertEqual(migrate.migrate(self.root), [])
        self.assertEqual({p: p.read_bytes() for p in self.root.rglob("*.yaml")}, before)


class ProjectOntology(unittest.TestCase):
    """The project's ontology, converted and enriched by hand, keeps the content of the old one."""

    def setUp(self):
        self.text = (ROOT / "ontology" / "ontology.yaml").read_text(encoding="utf-8")
        self.new = yaml.safe_load(self.text)

    def test_it_follows_the_language(self):
        self.assertEqual(language.check_text(self.text)[1], [])

    def test_content_is_equivalent_to_the_old_one(self):
        old = yaml.safe_load((OLD / "ontology.yaml").read_text(encoding="utf-8"))
        self.assertEqual(essence_of_new(self.new), essence_of_old(old))

    def test_marker_appears_once_inside_relationships(self):
        lines = self.text.split("\n")
        marks = [i for i, line in enumerate(lines) if line == "  " + migrate.MARKER]
        self.assertEqual(len(marks), 1)
        start = lines.index("relationships:")
        end = next(i for i in range(start + 1, len(lines)) if lines[i] and not lines[i].startswith((" ", "#")))
        self.assertTrue(start < marks[0] < end)


if __name__ == "__main__":
    unittest.main()
