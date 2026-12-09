"""Manual edit proposals: a change to ontology.yaml or to the patterns, made by a person in the editor.

An edit does not write to the ontology. Saving it creates a pending proposal of
kind "edit" (id edt-<hash>, source "manual") that carries the new text of each
changed file and the ontology version it started from (base, the hash of
ontology/ in the last commit). It goes through the same trial, test cases and
approval as the proposals of the discovery:

  create_edit    checks the edited folder with both layers of the language and
                 writes the proposal, with the text diff, the lint warnings and
                 the graph defects that come in and go out as evidence
  materialize    a copy of the ontology folder with the edit applied, for the
                 investigation of a trial (context.investigate(ontology=...))
  prepare_trial  marks the proposal under trial (no data is written to the stores)
  approve_edit   refuses a stale base or a folder whose adapters break, then
                 writes the files, bumps the version, records the history and commits

Adapters are not editable here: they change only through the discovery
proposals, which carry evidence from the data.
"""
import difflib
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import yaml

from cogl import checks, lint
from cogl.cli import compare
from context import git
from discovery.workspace import write_yaml

EDITABLE = re.compile(r"^(ontology\.yaml|crown_jewels\.yaml|patterns/[A-Za-z0-9][A-Za-z0-9_.\-]*\.yaml)$")
KEYS_THAT_NEED_A_RELOAD = ("key", "storage", "index", "unique_keys")
MATERIALIZED = Path(tempfile.gettempdir()) / "cogl-edits"


class EditError(ValueError):
    """The edit cannot become a proposal or cannot be approved; nothing was written."""

    def __init__(self, message, errors=()):
        super().__init__(message if not errors else f"{message}: {'; '.join(errors)}")
        self.errors = list(errors)


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def short_hash(*parts):
    return hashlib.sha1(json.dumps(parts, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:10]


def ontology_version(root):
    """Hash of ontology/ in the last commit of the repository holding `root` (the base of an edit)."""
    r = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD:ontology"], capture_output=True, text=True)
    if r.returncode != 0:
        raise EditError(f"cannot read the ontology version: {r.stderr.strip()}")
    return r.stdout.strip()


def changed_files(ontology_dir, files):
    """{relative path: text} of the files that differ from the folder; refuses paths that are not editable."""
    out = {}
    for rel, text in sorted(files.items()):
        if not EDITABLE.match(rel):
            if rel.startswith("adapters/"):
                raise EditError(f"{rel}: adapters change only through the discovery proposals")
            raise EditError(f"{rel}: only ontology.yaml, crown_jewels.yaml and patterns/*.yaml can be edited")
        current = Path(ontology_dir) / rel
        before = current.read_text(encoding="utf-8") if current.exists() else None
        if text != before:
            out[rel] = text
    return out


def apply_to_copy(ontology_dir, files, destination):
    """Copies the ontology folder to destination and writes the edited files there."""
    destination = Path(destination)
    if destination.exists():
        shutil.rmtree(destination)
    shutil.copytree(ontology_dir, destination, ignore=shutil.ignore_patterns("__pycache__", "*.py", "history.yaml"))
    for rel, text in files.items():
        (destination / rel).parent.mkdir(parents=True, exist_ok=True)
        (destination / rel).write_text(text, encoding="utf-8")
    return destination


def split_errors(errors):
    """(errors of the edited files, errors of the adapters) of cogl.checks.validate_folder."""
    adapters = [e for e in errors if e.startswith("adapters/")]
    return [e for e in errors if e not in adapters], adapters


def text_diff(ontology_dir, files):
    out = []
    for rel, text in files.items():
        path = Path(ontology_dir) / rel
        before = path.read_text(encoding="utf-8").splitlines(keepends=True) if path.exists() else []
        out += difflib.unified_diff(before, text.splitlines(keepends=True), f"a/ontology/{rel}", f"b/ontology/{rel}")
    return "".join(out)


def create_edit(workspace, files, summary, author, graph_run=None, drafted_by=None, suggested_by=None):
    """Writes a pending edit proposal and commits it with the author; returns the proposal.

    files: {path relative to ontology/: new text}. graph_run: `run(query) -> rows` of the
    loaded graph, for the defects that come in and go out (left out when None). drafted_by:
    {run, model, gaps} of the pattern assistant run the edit started from (the caller reads it
    from the stored run); it goes to the evidence, and the author is still the person. suggested_by: the
    signals of the crown jewel suggestion the edit started from, computed by the caller on the server.
    """
    from context.verify import read_graph
    from discovery import proposals
    from ontology import validate

    if not git.AUTHOR.match(author or ""):
        raise EditError("give the author as 'Name <email>'")
    if not (summary or "").strip():
        raise EditError("an edit needs a summary")
    files = changed_files(workspace.ontology, files)
    if not files:
        raise EditError("nothing changed")
    base = ontology_version(workspace.root)
    with tempfile.TemporaryDirectory() as tmp:
        edited = apply_to_copy(workspace.ontology, files, Path(tmp) / "ontology")
        model, _, _, errors = checks.validate_folder(edited)
        own, adapter_errors = split_errors([str(e) for e in errors] + declaration_errors(edited))
        if own or model is None:
            raise EditError("the edited ontology does not pass the validator", own)
        warnings = [str(w) for w in lint.lint_folder(edited)]
        defects = None
        if graph_run is not None:
            nodes, edges = read_graph(graph_run)
            result = compare(validate.load_model(workspace.ontology), model, nodes, edges)
            defects = {"come_in": [{"class": str(c), "element": str(e), "message": str(m)}
                                   for c, e, m in result["only_b"]],
                       "go_out": [{"class": str(c), "element": str(e), "message": str(m)}
                                  for c, e, m in result["only_a"]],
                       "both": result["both"]}
    id_ = "edt-" + short_hash(base, files)
    evidence = {"text_diff": text_diff(workspace.ontology, files), "lint": warnings,
                "adapter_errors": adapter_errors, "files": sorted(files)}
    if defects is not None:
        evidence["defects"] = defects
    if drafted_by:
        evidence["drafted_by"] = drafted_by
    if suggested_by:
        evidence["suggested_by"] = suggested_by
    p = {"id": id_, "kind": "edit", "source": "manual", "state": "pending", "summary": summary.strip(),
         "diff": {"files": files, "base": base}, "evidence": evidence,
         "signature": short_hash(id_, sorted(files)), "created_by": author, "created_at": now(),
         "depends_on": [], "impact": {}, "judgments": [], "trial": None, "decision": None}
    errors = proposals.shape_errors(p)
    if errors:
        raise EditError("the edit proposal does not follow the proposal grammar", errors)
    from discovery.decision import lock
    with lock(workspace):
        state, _ = workspace.locate(id_)
        if state is not None:
            raise EditError(f"the same edit already exists as {id_} ({state})")
        path = workspace.folder("pending") / f"{id_}.yaml"
        write_yaml(path, p)
        try:
            commit = git.commit(git.repository_root(workspace.root), [path],
                                f"ontology: propose {id_} (edit)\n\n{p['summary']}", author)
        except git.GitError as error:
            path.unlink(missing_ok=True)
            raise EditError(f"commit failed, nothing was saved: {error}") from error
    return {**p, "commit": commit}


def materialize(workspace, id_):
    """Folder with the ontology as the edit proposal leaves it; None when id_ is not an edit."""
    state, _ = workspace.locate(id_)
    if state is None:
        return None
    p = workspace.read(id_)
    if p.get("kind") != "edit":
        return None
    files = p["diff"]["files"]
    folder = MATERIALIZED / f"{id_}-{short_hash(str(workspace.ontology), files)}" / "ontology"
    if not folder.exists():
        apply_to_copy(workspace.ontology, files, folder)
    return folder


def prepare_trial(workspace, p, path):
    """Under trial, an edit writes nothing to the stores: the investigation runs on its edited copy."""
    from ontology import validate
    summary = {"active": True, "edges": 0, "facts": 0, "mode": "edited_ontology",
               "ontology_version": validate.load_model(workspace.ontology).version}
    p["trial"] = summary
    write_yaml(path, p)
    return summary


def declaration_errors(folder):
    """Grammar errors of crown_jewels.yaml in the folder (the COGL folder check does not know the file)."""
    from context import crown_jewels
    return crown_jewels.errors(folder)


def reload_hint(workspace, files):
    """Types whose key, storage or index the edit changes: their sources must be reloaded."""
    if "ontology.yaml" not in files:
        return []
    before = yaml.safe_load((workspace.ontology / "ontology.yaml").read_text(encoding="utf-8")).get("types") or {}
    after = yaml.safe_load(files["ontology.yaml"]).get("types") or {}
    return sorted(name for name in set(before) | set(after)
                  if any((before.get(name) or {}).get(k) != (after.get(name) or {}).get(k)
                         for k in KEYS_THAT_NEED_A_RELOAD))


def approve_edit(workspace, id_, p, path, reviewer, justification=None):
    """Approves an edit; the caller holds the lock and checked that the proposal is pending."""
    from discovery.decision import Refusal, _backup, _commit, _read_history, _restore, bump_version
    from ontology import validate

    base = p["diff"]["base"]
    if ontology_version(workspace.root) != base:
        raise Refusal(f"the ontology changed after this edit was saved (base {base[:10]}); "
                      "make the edit again over the version in force")
    files = dict(p["diff"]["files"])
    current = validate.load_model(workspace.ontology).version
    text = files.get("ontology.yaml") or (workspace.ontology / "ontology.yaml").read_text(encoding="utf-8")
    m = re.search(r"^version: (\S+)$", text, re.M)
    if not m:
        raise Refusal("ontology.yaml has no 'version:' line")
    version = m.group(1)
    if version == current:
        version = bump_version(current)
        text = text[: m.start(1)] + version + text[m.end(1):]
    files["ontology.yaml"] = text
    with tempfile.TemporaryDirectory() as tmp:
        edited = apply_to_copy(workspace.ontology, files, Path(tmp) / "ontology")
        _, _, _, errors = checks.validate_folder(edited)
        errors = [str(e) for e in errors] + declaration_errors(edited)
    if errors:
        raise Refusal(f"the ontology folder does not pass the validator with this edit: {'; '.join(errors)}")
    targets = [workspace.ontology / rel for rel in files]
    destination = workspace.folder("approved") / f"{id_}.yaml"
    backup = _backup([*targets, workspace.history, path, destination])
    reload = reload_hint(workspace, files)
    when = now()
    try:
        for rel, content in files.items():
            (workspace.ontology / rel).write_text(content, encoding="utf-8")
        history = _read_history(workspace) + [{
            "version": version, "proposal": id_, "kind": "edit", "source": "manual", "summary": p["summary"],
            "approved_by": reviewer, "at": when, "files": sorted(p["diff"]["files"]),
            **({"justification": justification} if justification else {})}]
        write_yaml(workspace.history, history)
        p.update({"state": "approved", "decision": {
            "action": "approved", "by": reviewer, "at": when, "ontology_version": version,
            **({"justification": justification} if justification else {})}})
        if p.get("trial"):
            p["trial"]["active"] = False
        write_yaml(destination, p)
        path.unlink()
    except Exception:
        _restore(backup)
        raise
    message = f"ontology: approve {id_} (edit)\n\n{p['summary']}"
    if justification:
        message += f"\n\nJustification: {justification}"
    commit = _commit(workspace, backup, message, reviewer)
    result = {"proposal": id_, "commit": commit, "ontology_version": version, "files": sorted(p["diff"]["files"]),
              "reprocessing": {"skipped": "an edit changes no adapter"}}
    if reload:
        result["reload_needed"] = {"types": reload, "command": "python3 -m context.load"}
    if "crown_jewels.yaml" in files:
        result["reload_crown_jewels"] = {"command": "python3 -m context.load --crown-jewels"}
    return result
