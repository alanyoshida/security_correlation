"""The language server core: workspace, diagnostics, lint, completion, hover and definition."""
import io
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from cogl import cli, lint
from cogl.lsp import analysis
from cogl.lsp.workspace import Workspace, folder_of, kind_of

DATA = Path(__file__).resolve().parent / "data"
EXAMPLE = DATA / "example"


class Folder(unittest.TestCase):
    """A copy of the example ontology folder and a workspace on it."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name) / "ontology"
        shutil.copytree(EXAMPLE, self.folder)
        self.ws = Workspace()

    def tearDown(self):
        self.tmp.cleanup()

    def file(self, relative):
        return self.folder / relative

    def edit(self, relative, old, new, save=True):
        path = self.file(relative)
        text = (self.ws.text(path) if not save else path.read_text(encoding="utf-8"))
        self.assertIn(old, text, f"{old!r} not in {relative}")
        text = text.replace(old, new, 1)
        if save:
            path.write_text(text, encoding="utf-8")
        else:
            self.ws.set_text(path, text)
        return text

    def cursor(self, relative, marked, save=False):
        """Opens `relative` with `marked`, where '|' is the cursor; returns (path, line, column)."""
        path = self.file(relative)
        lines = marked.split("\n")
        for number, line in enumerate(lines):
            if "|" in line:
                column = line.index("|")
                lines[number] = line.replace("|", "", 1)
                self.ws.set_text(path, "\n".join(lines))
                return path, number, column
        raise AssertionError("no cursor")

    def cursor_in_file(self, relative, old, marked):
        """Opens the file with `old` replaced by `marked` (which has the '|' cursor)."""
        text = self.file(relative).read_text(encoding="utf-8")
        self.assertIn(old, text)
        return self.cursor(relative, text.replace(old, marked, 1))

    def labels(self, relative, marked):
        return [c.label for c in analysis.completions(*self.cursor(relative, marked), self.ws)]

    def labels_in_file(self, relative, old, marked):
        return [c.label for c in analysis.completions(*self.cursor_in_file(relative, old, marked), self.ws)]

    def every_file(self):
        return [self.file("ontology.yaml")] + sorted((self.folder / "adapters").glob("*.yaml")) + \
            sorted((self.folder / "patterns").glob("*.yaml"))


def validate_lines(folder, *flags):
    out = io.StringIO()
    with redirect_stdout(out):
        cli.main(["validate", str(folder), *flags])
    return [line for line in out.getvalue().splitlines() if line.startswith(("error: ", "warning: "))]


def token(path, diagnostic):
    (line, start), (end_line, end) = diagnostic.range
    assert line == end_line
    return Path(path).read_text(encoding="utf-8").split("\n")[line][start:end]


# --- 4.2 workspace ----------------------------------------------------------------------
class Files(unittest.TestCase):
    def test_kind_and_folder(self):
        self.assertEqual(kind_of("/x/ontology/ontology.yaml"), "ontology")
        self.assertEqual(kind_of("/x/ontology/adapters/a.yaml"), "adapter")
        self.assertEqual(kind_of("/x/ontology/patterns/T1.yaml"), "pattern")
        self.assertIsNone(kind_of("/x/ontology/other.yaml"))
        self.assertEqual(folder_of("/x/ontology/adapters/a.yaml"), Path("/x/ontology"))
        self.assertEqual(folder_of("/x/ontology/ontology.yaml"), Path("/x/ontology"))

    def test_file_patterns(self):
        ws = Workspace()
        self.assertTrue(ws.is_cogl("/x/ontology/adapters/a.yaml"))
        self.assertFalse(ws.is_cogl("/x/.github/workflows/ci.yaml"))
        self.assertFalse(ws.is_cogl("/x/ontology/adapters/notes.txt"))
        only = Workspace(file_patterns=["/x/main/**/*.yaml"])
        self.assertTrue(only.is_cogl("/x/main/ontology/ontology.yaml"))
        self.assertFalse(only.is_cogl("/x/other/ontology/ontology.yaml"))


class WorkspaceModel(Folder):
    def test_adapter_uses_the_ontology_of_its_folder(self):
        state = self.ws.model_state(folder_of(self.file("adapters/snyk.yaml")))
        self.assertEqual(state.path, self.file("ontology.yaml"))
        self.assertIn("Workload", state.model.types)

    def test_new_type_not_saved_appears_in_a_pattern(self):
        self.edit("ontology.yaml", "  Service:\n", "  Gateway:\n    storage: graph\n    key: id\n  Service:\n",
                  save=False)
        labels = self.labels_in_file("patterns/T1078.004.yaml", "start_type: Credential", "start_type: |")
        self.assertIn("Gateway", labels)

    def test_model_is_kept_per_folder(self):
        first = self.ws.model_state(self.folder)
        self.assertIs(self.ws.model_state(self.folder), first)
        self.edit("ontology.yaml", "version: 0.2.0", "version: 0.2.1", save=False)
        self.assertIsNot(self.ws.model_state(self.folder).model, first.model)

    def test_ontology_with_errors_keeps_the_last_valid_model(self):
        self.ws.model_state(self.folder)
        self.edit("ontology.yaml", "  Workload:\n    is_a: Compute", "  Workload:\n    is_a: Ghost", save=False)
        state = self.ws.model_state(self.folder)
        self.assertTrue(state.stale)
        self.assertTrue(state.problems)
        self.assertIn("Workload", state.model.types)
        found = analysis.diagnostics(self.file("adapters/compute_inventory.yaml"), self.ws)
        self.assertEqual([(d.severity, d.message) for d in found], [("warning", analysis.STALE_WARNING)])

    def test_saved_ontology_is_the_fallback_of_an_open_one_with_errors(self):
        self.edit("ontology.yaml", "types:\n", "types:\n  Broken: {is_a: [\n", save=False)
        state = self.ws.model_state(self.folder)
        self.assertTrue(state.stale)
        self.assertIn("Workload", state.model.types)

    def test_dependents_of_a_folder(self):
        adapter, pattern = self.file("adapters/snyk.yaml"), self.file("patterns/T1071.yaml")
        self.ws.set_text(adapter, adapter.read_text(encoding="utf-8"))
        self.ws.set_text(pattern, pattern.read_text(encoding="utf-8"))
        self.ws.set_text(self.file("ontology.yaml"), "x")
        self.assertEqual(sorted(Path(p).name for p in self.ws.open_dependents(self.folder)),
                         ["T1071.yaml", "snyk.yaml"])


# --- 4.3 diagnostics --------------------------------------------------------------------
ONTOLOGY_MUTANTS = [
    # (old, new, part of the message, text underlined)
    ("  Resource:\n    abstract: true\n    storage: graph", "  Resource:\n    abstract: true\n    storge: graph",
     "did you mean 'storage'?", "storge"),
    ("    from: [Workload]\n    to: [Cluster]", "    from: [Ghost]\n    to: [Cluster]", "unknown type 'Ghost'", "Ghost"),
    ("      environment: {range: Environment}\n      cloud_provider: {}\n      scope_name",
     "      environment: {range: Environmnt}\n      cloud_provider: {}\n      scope_name", "unknown range", "Environmnt"),
    ("  Function: {is_a: Compute,", "  Function: {is_a: Computer,", "unknown type 'Computer'", "Computer"),
    ("    from: [Workload]\n    to: [Cluster]\n", "    from: [Workload]\n", "RUNS_ON: to: missing", "name: RUNS_ON"),
    ("    storage: graph\n    key: credential_id", "    storage: graph\n    key: credential_id\n    key: other",
     "duplicate key 'key'", "key: other"),
    ("  Compute: {is_a: Resource, abstract: true}", "  Compute: {is_a: Resource, abstract: true",
     "yaml: line", None),
]
ADAPTER_MUTANTS = [
    ("    type: VirtualMachine", "    type: Ghost", "unknown type Ghost", "Ghost"),
    ("      value: identity\n      key: last_segment", "      value: lowercse\n      key: last_segment",
     "unknown value normalization lowercse", "lowercse"),
    ("    field: asset.image.digest", "    feild: asset.image.digest", "did you mean 'field'?", "feild"),
    ("    - machine\n    - image", "    - machine\n    - ghost", "nonexistent entity ghost", "ghost"),
    ("  type: InfraVulnerability", "  type: Image", "is not a fact type", "Image"),
]
PATTERN_MUTANTS = [
    ("    relationship: CAN_ASSUME", "    relationship: CAN_ASSUM", "unknown relationship CAN_ASSUM", "CAN_ASSUM"),
    ("    starts_from: identity\n    from: Identity\n    relationship: CAN_ASSUME",
     "    starts_from: owner\n    from: Identity\n    relationship: CAN_ASSUME", "nonexistent or later hop: owner", "owner"),
    ("    relationship: AUTHENTICATES_AS\n    to: Identity", "    relationship: AUTHENTICATES_AS\n    to: Identty",
     "unknown type Identty", "Identty"),
    ("    question: De quem é esta credencial?", "    questoin: De quem é esta credencial?", "did you mean 'question'?",
     "questoin"),
    ("    direction: forward", "    direction: backwards", "is not accepted", "backwards"),
    ("start_type: Credential", "start_type: [Credential", "yaml: line", None),
]


class Diagnostics(Folder):
    def errors(self, path):
        return [d for d in analysis.diagnostics(path, self.ws) if d.severity == "error"]

    def assert_same_as_validate(self):
        expected = sorted(line[len("error: "):] for line in validate_lines(self.folder) if line.startswith("error: "))
        ontology_errors = self.errors(self.file("ontology.yaml"))
        files = [self.file("ontology.yaml")] if ontology_errors else self.every_file()
        found = sorted(d.message for path in files for d in self.errors(path))
        self.assertEqual(found, expected)
        return expected

    def test_example_files_have_no_errors(self):
        for path in self.every_file():
            self.assertEqual(self.errors(path), [], path.name)
        self.assertEqual(self.assert_same_as_validate(), [])

    def test_lint_warnings_are_the_ones_of_validate(self):
        expected = sorted(line[len("warning: "):] for line in validate_lines(self.folder, "--lint")
                          if line.startswith("warning: "))
        found = sorted(d.message for d in analysis.diagnostics(self.file("ontology.yaml"), self.ws)
                       if d.severity == "warning")
        self.assertTrue(found)
        self.assertEqual(found, expected)

    def check_mutants(self, relative, mutants, original_text):
        for old, new, message, underlined in mutants:
            with self.subTest(mutant=new):
                path = self.file(relative)
                path.write_text(original_text, encoding="utf-8")
                self.edit(relative, old, new)
                self.ws = Workspace()
                errors = self.errors(path)
                self.assertTrue(errors)
                self.assert_same_as_validate()
                hits = [d for d in errors if message in d.message]
                self.assertTrue(hits, [d.message for d in errors])
                if underlined is not None:
                    self.assertEqual(token(path, hits[0]), underlined)
                else:
                    (line, _), _ = hits[0].range
                    self.assertIn(new.split("\n")[-1].strip(), path.read_text(encoding="utf-8").split("\n")[line])
        self.file(relative).write_text(original_text, encoding="utf-8")

    def test_ontology_mutants(self):
        self.check_mutants("ontology.yaml", ONTOLOGY_MUTANTS, self.file("ontology.yaml").read_text(encoding="utf-8"))

    def test_adapter_mutants(self):
        relative = "adapters/tenable_vm.yaml"
        self.check_mutants(relative, ADAPTER_MUTANTS, self.file(relative).read_text(encoding="utf-8"))

    def test_pattern_mutants(self):
        relative = "patterns/T1078.004.yaml"
        text = self.file(relative).read_text(encoding="utf-8")
        text = text.replace("    max_depth: 3\n", "    direction: forward\n    max_depth: 3\n", 1)
        self.check_mutants(relative, PATTERN_MUTANTS, text)

    def test_typo_is_underlined_and_the_fix_clears_it(self):
        path = self.file("ontology.yaml")
        original = path.read_text(encoding="utf-8")
        self.edit("ontology.yaml", "  Resource:\n    abstract: true\n    storage: graph",
                  "  Resource:\n    abstract: true\n    storge: graph", save=False)
        errors = self.errors(path)
        self.assertEqual(len(errors), 1)
        (line, start), (_, end) = errors[0].range
        self.assertEqual(self.ws.text(path).split("\n")[line][start:end], "storge")
        self.ws.set_text(path, original)
        self.assertEqual(self.errors(path), [])

    def test_broken_line_keeps_completion(self):
        path, line, column = self.cursor_in_file("ontology.yaml", "  Function: {is_a: Compute, description: Serverless.}",
                                                 "  Function: {is_a: Comp|")
        errors = self.errors(path)
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0].range[0][0], line)
        labels = [c.label for c in analysis.completions(path, line, column, self.ws)]
        self.assertIn("Compute", labels)

    def test_key_without_its_colon_yet(self):
        path, line, column = self.cursor_in_file("ontology.yaml", "  Credential:\n    storage: graph\n",
                                                 "  Credential:\n    stor|\n    storage: graph\n")
        errors = self.errors(path)
        self.assertEqual([d.range[0][0] for d in errors], [line])
        self.assertTrue(errors[0].message.startswith("ontology.yaml: yaml: line "))
        labels = [c.label for c in analysis.completions(path, line, column, self.ws)]
        self.assertIn("is_a", labels)
        self.assertNotIn("storage", labels)

    def test_invalid_observation_window_is_underlined(self):
        relative = "patterns/T1078.004.yaml"
        self.edit(relative, "    max_depth: 3\n", "    max_depth: 3\n    observed_within: 30 dias\n")
        errors = self.errors(self.file(relative))
        self.assertEqual([token(self.file(relative), d) for d in errors], ["30 dias"])
        self.edit(relative, "    observed_within: 30 dias\n", "    observed_within: P30D\n")
        self.assertEqual(self.errors(self.file(relative)), [])

    def test_unknown_type_in_from_is_underlined(self):
        self.edit("ontology.yaml", "  - name: RUNS_ON\n    from: [Workload]", "  - name: RUNS_ON\n    from: [Workload, Ghost]")
        errors = self.errors(self.file("ontology.yaml"))
        self.assertEqual([token(self.file("ontology.yaml"), d) for d in errors], ["Ghost"])
        self.assertEqual(errors[0].message, "ontology.yaml: relationship RUNS_ON: from: unknown type 'Ghost'")


# --- 4.4 lint ---------------------------------------------------------------------------
MINIMAL = """language: "1.0"
version: 1.0.0
enums:
  Level:
    description: How much.
    permissible_values: {low: {}, high: {}}
types:
  Thing:
    storage: graph
    key: id
    description: A thing.
    attributes:
      level: {range: Level}
relationships:
  - name: LINKS
    from: [Thing]
    to: [Thing]
    description: A link.
  # --- Approved by proposal ---
"""


class Lint(Folder):
    def warnings(self, text):
        path = self.file("ontology.yaml")
        self.ws.set_text(path, text)
        return [d for d in analysis.diagnostics(path, self.ws) if d.severity == "warning"]

    def test_minimal_file_has_no_warning(self):
        self.assertEqual(self.warnings(MINIMAL), [])

    def test_type_without_description(self):
        found = self.warnings(MINIMAL.replace("    description: A thing.\n", ""))
        self.assertEqual([d.message for d in found],
                         ["ontology.yaml: type Thing: description: missing; say what the type means"])
        self.assertEqual(found[0].range, ((7, 2), (7, 7)))

    def test_relationship_without_description(self):
        found = self.warnings(MINIMAL.replace("    description: A link.\n", ""))
        self.assertEqual([d.message for d in found],
                         ["ontology.yaml: relationship LINKS: description: missing; say what the relationship means"])

    def test_enum_without_description(self):
        found = self.warnings(MINIMAL.replace("    description: How much.\n", ""))
        self.assertEqual([d.message for d in found],
                         ["ontology.yaml: enum Level: description: missing; say what the list is for"])

    def test_enum_never_used(self):
        found = self.warnings(MINIMAL.replace("      level: {range: Level}", "      level: {}"))
        self.assertEqual([d.message for d in found], ["ontology.yaml: enum Level: not used as the range of any property"])
        self.assertEqual(found[0].range, ((3, 2), (3, 7)))

    def test_relationship_below_the_marker_without_proposal(self):
        below = MINIMAL + "  - name: GROWS\n    from: [Thing]\n    to: [Thing]\n    description: Grows.\n"
        found = self.warnings(below)
        self.assertEqual(len(found), 1)
        self.assertIn("relationship GROWS: proposal: missing below the approval marker", found[0].message)
        self.assertEqual(self.warnings(below + "    proposal: rel-1\n"), [])
        self.assertEqual(lint.lint_text(below)[0], found[0].message[len("ontology.yaml: "):])

    def test_warnings_do_not_fail_validate(self):
        self.file("ontology.yaml").write_text(MINIMAL.replace("    description: A thing.\n", ""), encoding="utf-8")
        for folder in ("adapters", "patterns"):
            shutil.rmtree(self.folder / folder)
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(cli.main(["validate", str(self.folder), "--lint"]), 0)
        self.assertIn("warning: ontology.yaml: type Thing: description: missing", out.getvalue())


# --- 4.5 and 4.6 completion -------------------------------------------------------------
class KeywordCompletion(Folder):
    def test_keys_of_a_type(self):
        items = analysis.completions(*self.cursor_in_file("ontology.yaml", "  Service:\n",
                                                          "  Zone:\n    storage: graph\n    key: id\n    |\n  Service:\n"),
                                     self.ws)
        labels = [c.label for c in items]
        for key in ("is_a", "abstract", "attributes", "rules"):
            self.assertIn(key, labels)
        for key in ("storage", "key"):
            self.assertNotIn(key, labels)
        self.assertTrue(all(c.documentation for c in items))
        self.assertEqual(next(c for c in items if c.label == "attributes").insert_text, "attributes:")

    def test_keys_of_a_hop(self):
        labels = self.labels_in_file("patterns/T1078.004.yaml", "    max_depth: 3\n", "    max_depth: 3\n    |\n")
        self.assertEqual(set(labels), {"direction", "observed_within"})
        labels = self.labels_in_file("patterns/T1078.004.yaml", "  - id: identity\n", "  - |\n  - id: identity\n")
        for key in ("starts_from", "relationship", "direction", "from", "to", "id"):
            self.assertIn(key, labels)

    def test_storage_values(self):
        self.assertEqual(self.labels_in_file("ontology.yaml", "    storage: graph\n    key: credential_id",
                                             "    storage: |\n    key: credential_id"), ["graph", "facts", "events"])

    def test_boolean_values(self):
        self.assertEqual(self.labels_in_file("ontology.yaml", "  Compute: {is_a: Resource, abstract: true}",
                                             "  Compute: {is_a: Resource, abstract: |}"), ["true", "false"])

    def test_normalization_of_an_adapter(self):
        labels = self.labels_in_file("adapters/tenable_vm.yaml", "      value: identity\n", "      value: |\n")
        self.assertEqual(labels, ["identity", "lowercase", "repo_url", "strip_digest_prefix", "assumed_role_arn"])
        labels = self.labels_in_file("adapters/tenable_vm.yaml", "      key: last_segment\n", "      key: |\n")
        self.assertEqual(labels, ["id", "lowercase_id", "last_segment", "name"])


class DynamicCompletion(Folder):
    def test_types_in_is_a(self):
        labels = self.labels_in_file("ontology.yaml", "  Function: {is_a: Compute,", "  Function: {is_a: |,")
        self.assertIn("Compute", labels)
        self.assertNotIn("Function", labels)

    def test_types_in_a_side_of_a_relationship(self):
        items = analysis.completions(*self.cursor_in_file("ontology.yaml", "    from: [Workload]\n    to: [Cluster]",
                                                          "    from: [|]\n    to: [Cluster]"), self.ws)
        workload = next(c for c in items if c.label == "Workload")
        self.assertEqual(workload.detail, "Workload → Compute → Resource")
        self.assertEqual(workload.documentation, "Kubernetes workload (deployment, statefulset) and its pods.")
        self.assertEqual(len(items), 27)

    def test_types_in_required_from(self):
        labels = self.labels_in_file("ontology.yaml", "    required_from: [Resource]", "    required_from: [Res|]")
        self.assertIn("Resource", labels)

    def test_mixins(self):
        text = self.file("ontology.yaml").read_text(encoding="utf-8").replace(
            "  Service:\n", "  Tagged: {mixin: true, description: Has tags.}\n  Service:\n    mixins: [|]\n", 1)
        labels = self.labels("ontology.yaml", text)
        self.assertEqual(labels, ["Tagged"])

    def test_ranges(self):
        labels = self.labels_in_file("ontology.yaml", "      environment: {range: Environment}\n      cloud_provider: {}\n"
                                     "      scope_name", "      environment: {range: |}\n      cloud_provider: {}\n"
                                     "      scope_name")
        self.assertEqual(labels[:5], ["boolean", "datetime", "float", "integer", "string"])
        self.assertIn("AccessLevel", labels)

    def test_properties_in_a_condition_and_in_unique_keys(self):
        labels = self.labels_in_file("ontology.yaml", "{slot_conditions: {source: {equals_string: inferred}}}",
                                     "{slot_conditions: {|}}")
        self.assertIn("confidence", labels)
        labels = self.labels_in_file("ontology.yaml", "unique_keys: {repository_url: [url]}",
                                     "unique_keys: {repository_url: [|]}")
        self.assertEqual(labels, ["name", "url"])

    def test_values_of_an_enum_in_equals_string(self):
        text = self.file("ontology.yaml").read_text(encoding="utf-8").replace(
            "      level: {range: AccessLevel, required: true}\n",
            "      level: {range: AccessLevel, required: true}\n    rules:\n      - description: x\n"
            "        preconditions: {slot_conditions: {level: {equals_string: |}}}\n", 1)
        self.assertEqual(self.labels("ontology.yaml", text), ["read", "write", "admin"])

    def test_relationship_in_a_hop_sorted_by_from(self):
        items = analysis.completions(*self.cursor_in_file(
            "patterns/T1078.004.yaml", "    relationship: AUTHENTICATES_AS", "    relationship: |"), self.ws)
        labels = [c.label for c in items]
        self.assertEqual(labels[0], "AUTHENTICATES_AS")
        self.assertNotIn("AFFECTS", labels)  # a facts relationship is not a hop
        compute = self.cursor("patterns/T1078.004.yaml", "hops:\n  - id: a\n    starts_from: start\n    from: Compute\n"
                                                         "    relationship: |\n")
        labels = [c.label for c in analysis.completions(*compute, self.ws)]
        # RUNS_ON accepts Workload, a Compute: the validator accepts a hop from the more general type
        accepting = {"BELONGS_TO", "HAS_ADDRESS", "LOCATED_IN", "OWNED_BY", "PART_OF", "RUNS_IMAGE", "RUNS_ON",
                     "USES_IDENTITY"}
        self.assertEqual(set(labels[:len(accepting)]), accepting)
        self.assertIn("AUTHENTICATES_AS", labels[len(accepting):])

    def test_starts_from_only_earlier_hops(self):
        labels = self.labels_in_file("patterns/T1078.004.yaml", "    starts_from:\n      - identity\n      - assumable_identities",
                                     "    starts_from: |")
        self.assertEqual(labels, ["start", "identity", "assumable_identities"])

    def test_target_of_a_fact(self):
        text = self.file("patterns/T1078.004.yaml").read_text(encoding="utf-8")
        self.assertIn("    target: ", text)
        line = next(l for l in text.split("\n") if l.startswith("    target: "))
        labels = self.labels("patterns/T1078.004.yaml", text.replace(line, "    target: |", 1))
        self.assertEqual(labels[0], "start")
        self.assertIn("identity", labels)

    def test_types_in_a_pattern_and_an_adapter(self):
        self.assertIn("Credential", self.labels_in_file("patterns/T1078.004.yaml", "start_type: Credential",
                                                        "start_type: |"))
        entity_types = self.labels_in_file("adapters/tenable_vm.yaml", "    type: VirtualMachine", "    type: |")
        self.assertIn("VirtualMachine", entity_types)
        self.assertNotIn("CodeFinding", entity_types)
        self.assertIn("InfraVulnerability", self.labels_in_file("adapters/tenable_vm.yaml", "  type: InfraVulnerability",
                                                                "  type: |"))

    def test_local_names_of_an_adapter(self):
        self.assertEqual(self.labels_in_file("adapters/compute_inventory.yaml", "    to: identity", "    to: |"),
                         ["compute", "identity"])
        self.assertEqual(self.labels_in_file("adapters/tenable_vm.yaml", "    - machine\n    - image", "    - machine\n    - |"),
                         ["image"])

    def test_relationship_of_an_adapter(self):
        labels = self.labels_in_file("adapters/compute_inventory.yaml", "    relationship: USES_IDENTITY",
                                     "    relationship: |")
        self.assertEqual(labels[0], "BELONGS_TO")
        self.assertIn("USES_IDENTITY", labels)


# --- 4.7 hover --------------------------------------------------------------------------
class Hovering(Folder):
    def hover_on(self, relative, old, marked):
        return analysis.hover(*self.cursor_in_file(relative, old, marked), self.ws)

    def test_keyword(self):
        found = self.hover_on("ontology.yaml", "    single_source: true", "    single_so|urce: true")
        self.assertIn("A target can have only one origin", found.markdown)
        self.assertIn("COGL's own", found.markdown)
        self.assertIn("(http://127.0.0.1:8000/reference/ontology/#single_source)", found.markdown)

    def test_keyword_from_linkml_with_note_and_docs_url(self):
        self.ws.docs_url = "https://docs.example"
        found = self.hover_on("ontology.yaml", "  Repository:\n", "  Repository:\n    mix|ins: []\n")
        self.assertIn("from LinkML", found.markdown)
        self.assertIn("a mixin can also be a side of a relationship", found.markdown)
        self.assertIn("https://docs.example/reference/ontology/#mixins", found.markdown)

    def test_type_in_a_hop(self):
        found = self.hover_on("patterns/T1071.yaml", "    from: Workload", "    from: Work|load")
        self.assertIn("Kubernetes workload", found.markdown)
        self.assertIn("Workload → Compute → Resource", found.markdown)
        self.assertIn("Storage: `graph`", found.markdown)
        self.assertIn("- `name`: string, required (from Resource)", found.markdown)
        self.assertIn("`environment`: Environment (from Resource)", found.markdown)

    def test_relationship_in_an_adapter(self):
        found = self.hover_on("adapters/compute_inventory.yaml", "relationship: USES_IDENTITY",
                              "relationship: USES_ID|ENTITY")
        self.assertIn("From: Compute (accepts Cluster, Compute, Function, VirtualMachine, Workload)", found.markdown)
        self.assertIn("To: Identity (accepts HumanIdentity, Identity, WorkloadIdentity)", found.markdown)
        self.assertIn("Identity the compute acts as", found.markdown)

    def test_restrictions_of_a_relationship(self):
        found = self.hover_on("ontology.yaml", "  - name: HAS_ADDRESS", "  - name: HAS_ADD|RESS")
        self.assertIn("Restrictions: single source", found.markdown)
        found = self.hover_on("ontology.yaml", "  - name: LOCATED_IN", "  - name: LOCATED|_IN")
        self.assertIn("required from Resource", found.markdown)

    def test_nothing_on_free_text(self):
        self.assertIsNone(self.hover_on("patterns/T1078.004.yaml", "question: De quem", "question: De qu|em"))


# --- 4.8 definition ---------------------------------------------------------------------
class Definition(Folder):
    def go(self, relative, old, marked):
        return analysis.definition(*self.cursor_in_file(relative, old, marked), self.ws)

    def line_of(self, location):
        return Path(location.path).read_text(encoding="utf-8").split("\n")[location.range[0][0]]

    def test_relationship_from_a_pattern(self):
        self.edit("patterns/T1078.004.yaml", "    relationship: AUTHENTICATES_AS", "    relationship: USES_IDENTITY")
        found = self.go("patterns/T1078.004.yaml", "    relationship: USES_IDENTITY", "    relationship: USES_|IDENTITY")
        self.assertEqual(found.path, self.file("ontology.yaml"))
        self.assertEqual(self.line_of(found), "  - name: USES_IDENTITY")
        self.assertEqual(found.range[0][1], 10)

    def test_hop_id_in_starts_from(self):
        found = self.go("patterns/T1078.004.yaml", "    starts_from: identity\n", "    starts_from: iden|tity\n")
        self.assertEqual(found.path, self.file("patterns/T1078.004.yaml"))
        self.assertEqual(self.line_of(found), "  - id: identity")

    def test_type_enum_and_local_name(self):
        found = self.go("adapters/tenable_vm.yaml", "    type: VirtualMachine", "    type: Virtual|Machine")
        self.assertEqual(self.line_of(found), "  VirtualMachine: {is_a: Compute}")
        found = self.go("ontology.yaml", "level: {range: AccessLevel, required: true}",
                        "level: {range: Access|Level, required: true}")
        self.assertEqual(self.line_of(found), "  AccessLevel:")
        found = self.go("adapters/compute_inventory.yaml", "    to: identity", "    to: ident|ity")
        self.assertEqual(found.path, self.file("adapters/compute_inventory.yaml"))
        self.assertEqual(self.line_of(found), "  identity:")


if __name__ == "__main__":
    unittest.main()
