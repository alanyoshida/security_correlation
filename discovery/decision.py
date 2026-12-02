"""Approval and rejection of proposals by a person. Used by the command line and by the portal.

The approval takes effect immediately: it writes the adapter (and the ontology,
if there is a new relationship), makes a commit with only those files, with the
approver as author, and reprocesses the affected source. A lock serializes the
decisions.
"""
import fcntl
import re
from contextlib import contextmanager
from datetime import datetime, timezone

import yaml

from context import computations, git
from context.load import reload_source
from discovery import proposals, trial
from discovery.workspace import Workspace, write_yaml
from cogl import language
from ontology import validate

MARKER = "  # --- Approved by proposal ---"
RELATIONSHIP_NAME = re.compile(r"^[A-Z][A-Z0-9_]{2,}$")


class Refusal(ValueError):
    """The decision was not applied; nothing changed."""


@contextmanager
def lock(workspace):
    workspace.proposals.mkdir(parents=True, exist_ok=True)
    with open(workspace.proposals / ".lock", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def bump_version(version):
    major, minor, _ = (int(x) for x in version.split("."))
    return f"{major}.{minor + 1}.0"


def edit_ontology(text, relationship, proposal_id):
    """Adds the relationship, in COGL 1.0, right below the marker and bumps the minor of version,
    without touching the comments. Returns (text, new version); the caller checks the text."""
    if MARKER not in text:
        raise Refusal(f"ontology.yaml does not have the marker '{MARKER.strip()}'")
    description = yaml.safe_dump(relationship.get("description", ""), allow_unicode=True, width=1000)
    block = (f"  - name: {relationship['name']}\n"
             f"    from: [{', '.join(relationship['from'])}]\n"
             f"    to: [{', '.join(relationship['to'])}]\n"
             f"    description: {description.strip().removesuffix('...').strip()}\n"
             f"    proposal: {proposal_id}\n")
    lines = text.split("\n")
    i = next(n for n, l in enumerate(lines) if l == MARKER)
    while i + 1 < len(lines) and lines[i + 1].startswith("  #"):
        i += 1
    text = "\n".join(lines[: i + 1]) + "\n" + block + "\n".join(lines[i + 1:])
    m = re.search(r"^version: (\S+)$", text, re.M)
    new_version = bump_version(m.group(1))
    return text[: m.start(1)] + new_version + text[m.end(1):], new_version


def _read_history(workspace):
    if workspace.history.exists():
        return yaml.safe_load(workspace.history.read_text(encoding="utf-8")) or []
    return []


def _backup(paths):
    return {c: (c.read_bytes() if c.exists() else None) for c in paths}


def _restore(backup):
    for c, content in backup.items():
        if content is None:
            if c.exists():
                c.unlink()
        else:
            c.write_bytes(content)


def _commit(workspace, backup, message, reviewer):
    paths = list(backup)
    try:
        root = git.repository_root(workspace.root)
        return git.commit(root, paths, message, reviewer)
    except git.GitError as error:
        _restore(backup)
        try:
            git.unstage(git.repository_root(workspace.root), paths)
        except git.GitError:
            pass
        raise Refusal(f"commit failed, nothing was changed: {error}") from error


def edited_ontology_errors(text):
    """Errors of the edited ontology file, by both layers of the language (shape and meaning)."""
    return language.check_text(text, "ontology")[1]


def approve(id_, reviewer, workspace=None, graph=None, facts=None, relationship_name=None, justification=None,
            reprocess=True):
    """Approves a pending proposal. Returns the commit, the ontology version and the reprocessing."""
    workspace = workspace or Workspace()
    if not git.AUTHOR.match(reviewer or ""):
        raise Refusal("give the reviewer as 'Name <email>'")
    with lock(workspace):
        state, path = workspace.locate(id_)
        if state != "pending":
            raise Refusal(f"proposal {id_} is not pending (it is in {state})")
        p = workspace.read(id_)
        for dep in p.get("depends_on") or []:
            if workspace.locate(dep)[0] != "approved":
                raise Refusal(f"first approve the proposal this one depends on: {dep}")
        if p["kind"] == "edit":
            from discovery import edit
            result = edit.approve_edit(workspace, id_, p, path, reviewer, justification)
            computations.mark(facts, "approve", workspace.ontology, detail=id_)
            return result
        model = validate.load_model(workspace.ontology)
        if p["kind"] == "new_relationship":
            if not relationship_name:
                raise Refusal("a new relationship needs its final name")
            if not RELATIONSHIP_NAME.match(relationship_name):
                raise Refusal("the relationship name must be in upper case, with letters, digits and _")
            if relationship_name in model.relationships:
                raise Refusal(f"a relationship {relationship_name} already exists")
            p = proposals.rename_relationship(p, relationship_name)
        adapters = validate.load_adapters(workspace.ontology)
        errors = proposals.validate_diff(model, adapters, p)
        if errors:
            raise Refusal(f"the proposal does not pass the validator: {errors}")
        _, new_adapters = proposals.apply_diff(model, adapters, p)

        adapter_file = workspace.adapters / f"{p['source']}.yaml"
        ontology_file = workspace.ontology / "ontology.yaml"
        destination = workspace.folder("approved") / f"{id_}.yaml"
        backup = _backup([adapter_file, ontology_file, workspace.history, path, destination])

        version = model.version
        try:
            if p["kind"] == "new_relationship":
                text, version = edit_ontology(ontology_file.read_text(encoding="utf-8"),
                                              p["diff"]["ontology"]["relationship"], id_)
                ontology_file.write_text(text, encoding="utf-8")
                errors = edited_ontology_errors(ontology_file.read_text(encoding="utf-8"))
                if errors:
                    raise Refusal(f"the edited ontology does not pass the validator: {errors}")
            write_yaml(adapter_file, new_adapters[p["source"]])
            errors = validate.validate_adapter(validate.load_model(workspace.ontology), new_adapters[p["source"]],
                                               adapter_file.name)
            if errors:
                raise Refusal(f"the edited adapter does not pass the validator: {errors}")
            when = now()
            history = _read_history(workspace) + [{
                "version": version, "proposal": id_, "kind": p["kind"], "source": p["source"],
                "summary": p["summary"], "approved_by": reviewer, "at": when,
                **({"relationship": p["relationship"]} if p["kind"] != "mapping" else {}),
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
        message = f"ontology: approve {id_} ({p['kind']})\n\n{p['summary']}"
        if justification:
            message += f"\n\nJustification: {justification}"
        commit = _commit(workspace, backup, message, reviewer)

    result = {"proposal": id_, "commit": commit, "ontology_version": version}
    if reprocess:
        try:
            result["reprocessing"] = reload_source(p["source"], graph, facts, workspace.ontology, proposal=id_)
        except Exception as error:  # the approval already holds; the reprocessing can be repeated
            result["reprocessing"] = {"error": str(error),
                                      "retry": f"python3 -m context.load --source {p['source']}"}
    computations.mark(facts, "approve", workspace.ontology, detail=id_)
    return result


def reject(id_, reviewer, reason, workspace=None, graph=None, facts=None):
    workspace = workspace or Workspace()
    if not git.AUTHOR.match(reviewer or ""):
        raise Refusal("give the reviewer as 'Name <email>'")
    if not (reason or "").strip():
        raise Refusal("a rejection needs a reason")
    with lock(workspace):
        state, path = workspace.locate(id_)
        if state not in ("pending", "invalid"):
            raise Refusal(f"proposal {id_} is not pending (it is in {state})")
        p = workspace.read(id_)
        if (p.get("trial") or {}).get("active"):
            trial.discard(id_, workspace, graph, facts, update_file=False)
            computations.mark(facts, "discard_trial", workspace.ontology, detail=id_)
        destination = workspace.folder("rejected") / f"{id_}.yaml"
        backup = _backup([path, destination])
        p.update({"state": "rejected", "trial": None,
                  "decision": {"action": "rejected", "by": reviewer, "at": now(), "reason": reason}})
        write_yaml(destination, p)
        path.unlink()
        commit = _commit(workspace, backup, f"ontology: reject {id_} ({p['kind']})\n\n{p['summary']}\n\nReason: {reason}",
                         reviewer)
    return {"proposal": id_, "commit": commit}
