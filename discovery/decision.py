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

from context import git
from context.load import reload_source
from discovery import proposals, trial
from discovery.workspace import Workspace, write_yaml
from ontology import validate

MARKER = "  # --- Aprovadas por proposta ---"
RELATIONSHIP_NAME = re.compile(r"^[A-Z][A-Z0-9_]{2,}$")


class Refusal(ValueError):
    """The decision was not applied; nothing changed."""


@contextmanager
def lock(workspace):
    workspace.proposals.mkdir(parents=True, exist_ok=True)
    with open(workspace.proposals / ".trava", "w") as f:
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
    """Adds the relationship right below the marker and bumps the minor version, without touching the comments."""
    if MARKER not in text:
        raise Refusal("ontology.yaml does not have the marker '# --- Aprovadas por proposta ---'")
    block = (f"  - nome: {relationship['nome']}\n"
             f"    de: [{', '.join(relationship['de'])}]\n"
             f"    para: [{', '.join(relationship['para'])}]\n"
             f"    descricao: {yaml.safe_dump(relationship['descricao'], allow_unicode=True, width=1000).strip().removesuffix('...').strip()}\n"
             f"    proposta: {proposal_id}\n")
    lines = text.split("\n")
    i = next(n for n, l in enumerate(lines) if l == MARKER)
    while i + 1 < len(lines) and lines[i + 1].startswith("  #"):
        i += 1
    text = "\n".join(lines[: i + 1]) + "\n" + block + "\n".join(lines[i + 1:])
    m = re.search(r"^versao: (\S+)$", text, re.M)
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
        for dep in p.get("depende_de") or []:
            if workspace.locate(dep)[0] != "approved":
                raise Refusal(f"first approve the proposal this one depends on: {dep}")
        onto = validate.load_ontology(workspace.ontology)
        if p["especie"] == "relacao_nova":
            if not relationship_name:
                raise Refusal("a new relationship needs its final name")
            if not RELATIONSHIP_NAME.match(relationship_name):
                raise Refusal("the relationship name must be in upper case, with letters, digits and _")
            if any(r["nome"] == relationship_name for r in onto["relacoes"]):
                raise Refusal(f"a relationship {relationship_name} already exists")
            p = proposals.rename_relationship(p, relationship_name)
        adapters = validate.load_adapters(workspace.ontology)
        errors = proposals.validate_diff(onto, adapters, p)
        if errors:
            raise Refusal(f"the proposal does not pass the validator: {errors}")
        _, new_adapters = proposals.apply_diff(onto, adapters, p)

        adapter_file = workspace.adapters / f"{p['fonte']}.yaml"
        ontology_file = workspace.ontology / "ontology.yaml"
        destination = workspace.folder("approved") / f"{id_}.yaml"
        backup = _backup([adapter_file, ontology_file, workspace.history, path, destination])

        version = onto["versao"]
        try:
            if p["especie"] == "relacao_nova":
                text, version = edit_ontology(ontology_file.read_text(encoding="utf-8"),
                                              p["diff"]["ontologia"]["relacao"], id_)
                ontology_file.write_text(text, encoding="utf-8")
                if validate.validate_ontology(validate.load_ontology(workspace.ontology)):
                    raise Refusal("the edited ontology does not pass the validator")
            write_yaml(adapter_file, new_adapters[p["fonte"]])
            if validate.validate_adapter(validate.load_ontology(workspace.ontology), new_adapters[p["fonte"]], adapter_file.name):
                raise Refusal("the edited adapter does not pass the validator")
            when = now()
            history = _read_history(workspace) + [{
                "versao": version, "proposta": id_, "especie": p["especie"], "fonte": p["fonte"],
                "resumo": p["resumo"], "aprovado_por": reviewer, "quando": when,
                **({"relacao": p["relacao"]} if p["especie"] != "mapeamento" else {}),
                **({"justificativa": justification} if justification else {})}]
            write_yaml(workspace.history, history)
            p.update({"estado": "aprovada", "decisao": {
                "acao": "aprovada", "por": reviewer, "quando": when, "ontologia_versao": version,
                **({"justificativa": justification} if justification else {})}})
            if p.get("teste"):
                p["teste"]["ativo"] = False
            write_yaml(destination, p)
            path.unlink()
        except Exception:
            _restore(backup)
            raise
        # The commit message goes to git and stays as it is until the data contract changes.
        message = f"ontologia: aprova {id_} ({p['especie']})\n\n{p['resumo']}"
        if justification:
            message += f"\n\nJustificativa: {justification}"
        commit = _commit(workspace, backup, message, reviewer)

    result = {"proposal": id_, "commit": commit, "ontology_version": version}
    if reprocess:
        try:
            result["reprocessing"] = reload_source(p["fonte"], graph, facts, workspace.ontology, proposal=id_)
        except Exception as error:  # the approval already holds; the reprocessing can be repeated
            result["reprocessing"] = {"error": str(error),
                                      "retry": f"python3 -m context.load --source {p['fonte']}"}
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
        if (p.get("teste") or {}).get("ativo"):
            trial.discard(id_, workspace, graph, facts, update_file=False)
        destination = workspace.folder("rejected") / f"{id_}.yaml"
        backup = _backup([path, destination])
        p.update({"estado": "rejeitada", "teste": None,
                  "decisao": {"acao": "rejeitada", "por": reviewer, "quando": now(), "motivo": reason}})
        write_yaml(destination, p)
        path.unlink()
        commit = _commit(workspace, backup, f"ontologia: rejeita {id_} ({p['especie']})\n\n{p['resumo']}\n\nMotivo: {reason}", reviewer)
    return {"proposal": id_, "commit": commit}
