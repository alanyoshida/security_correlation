"""COGL editor endpoints (spec ontology-editor; design P11).

  GET  /api/editor/files        the files of the ontology folder, with which ones can be edited
  POST /api/edits               save an edit as a proposal                     (tester)
  WS   /api/lsp                 bridge to the COGL language server (see portal/api/lsp.py)

Saving never writes to the ontology: it creates a pending proposal of kind edit
(discovery/edit.py), which goes through the same trial, cases and approval.
"""
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from discovery import edit
from portal.api.auth import Person, require

router = APIRouter()
MAX_FILE_CHARS = 500_000


@router.get("/api/editor/files")
def files(request: Request, person: Person = Depends(require("reader"))):
    folder = Path(request.app.state.workspace.ontology)
    out = []
    jewels = [folder / "crown_jewels.yaml"] if (folder / "crown_jewels.yaml").exists() else []
    for path in [folder / "ontology.yaml", *jewels, *sorted((folder / "patterns").glob("*.yaml")),
                 *sorted((folder / "adapters").glob("*.yaml"))]:
        rel = path.relative_to(folder).as_posix()
        out.append({"path": rel, "text": path.read_text(encoding="utf-8"),
                    "editable": bool(edit.EDITABLE.match(rel)) and person.has("tester"),
                    "reason": None if edit.EDITABLE.match(rel) else
                    "adapters change only through the discovery proposals"})
    return {"files": out, "can_save": person.has("tester")}


class SaveEdit(BaseModel):
    summary: str = Field(min_length=1, max_length=500)
    files: dict[str, str] = Field(min_length=1, max_length=50)
    # The pattern assistant run the edit started from; the evidence is read from the stored run.
    drafted_by: str | None = Field(None, max_length=40)
    # The crown jewel suggestion (a data store ID) the edit started from; its signals are computed again here.
    suggestion: str | None = Field(None, max_length=400)


@router.post("/api/edits", status_code=201)
def save_edit(body: SaveEdit, request: Request, person: Person = Depends(require("tester"))):
    from portal.api.assistants import drafted_by
    audit = request.app.state.audit
    author = person.author
    params = {"files": sorted(body.files), **({"drafted_by": body.drafted_by} if body.drafted_by else {}),
              **({"suggestion": body.suggestion} if body.suggestion else {})}
    if any(len(t) > MAX_FILE_CHARS for t in body.files.values()):
        raise HTTPException(413, f"a file passes {MAX_FILE_CHARS} characters")
    origin = None
    if body.drafted_by:
        origin = drafted_by(request.app.state.results, body.drafted_by)
        if origin is None:
            message = f"no pattern assistant run {body.drafted_by}"
            audit.record(request, person, "refused", action="save_edit", target=None, detail=message, params=params)
            raise HTTPException(422, {"message": message, "errors": [message]})
    suggested = None
    if body.suggestion:
        suggested, message = suggestion_evidence(request, body)
        if message:
            audit.record(request, person, "refused", action="save_edit", target=None, detail=message, params=params)
            raise HTTPException(422, {"message": message, "errors": [message]})
    try:
        p = edit.create_edit(request.app.state.workspace, body.files, body.summary, author,
                             graph_run=request.app.state.new_graph().cypher, drafted_by=origin,
                             suggested_by=suggested)
    except edit.EditError as error:
        audit.record(request, person, "refused", action="save_edit", target=None, detail=str(error), params=params)
        raise HTTPException(422, {"message": str(error).split(":")[0], "errors": error.errors or [str(error)]})
    audit.record(request, person, "ok", action="save_edit", target=p["id"], commit=p["commit"],
                 params={"files": sorted(p["diff"]["files"]), "summary": p["summary"],
                         **({"drafted_by": body.drafted_by} if body.drafted_by else {}),
                         **({"suggestion": body.suggestion} if body.suggestion else {})})
    return {"id": p["id"], "commit": p["commit"], "files": sorted(p["diff"]["files"]), "evidence": p["evidence"]}


def suggestion_evidence(request, body):
    """(evidence, None) of the suggestion the edit started from, computed again now; (None, reason) when the
    edit does not declare it or the store is no longer a candidate (crown-jewel-suggestions)."""
    from context import crown_jewel_suggestions as suggestions
    if body.suggestion not in body.files.get("crown_jewels.yaml", ""):
        return None, f"the edit of crown_jewels.yaml does not designate the suggested {body.suggestion}"
    state = request.app.state
    found = suggestions.suggest(state.new_graph(), state.new_facts(), only=body.suggestion)["candidates"]
    if not found:
        return None, f"{body.suggestion} is no longer a crown jewel candidate (designated already, or no signal)"
    c = found[0]
    return {"resource": c["id"], "name": c["name"], "at": suggestions.iso(suggestions.datetime.now(
        suggestions.timezone.utc)), "signals": c["signals"]}, None
