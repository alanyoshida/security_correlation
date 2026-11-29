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
    for path in [folder / "ontology.yaml", *sorted((folder / "patterns").glob("*.yaml")),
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


@router.post("/api/edits", status_code=201)
def save_edit(body: SaveEdit, request: Request, person: Person = Depends(require("tester"))):
    audit = request.app.state.audit
    author = person.author
    if any(len(t) > MAX_FILE_CHARS for t in body.files.values()):
        raise HTTPException(413, f"a file passes {MAX_FILE_CHARS} characters")
    try:
        p = edit.create_edit(request.app.state.workspace, body.files, body.summary, author,
                             graph_run=request.app.state.new_graph().cypher)
    except edit.EditError as error:
        audit.record(request, person, "refused", action="save_edit", target=None, detail=str(error),
                     params={"files": sorted(body.files)})
        raise HTTPException(422, {"message": str(error).split(":")[0], "errors": error.errors or [str(error)]})
    audit.record(request, person, "ok", action="save_edit", target=p["id"], commit=p["commit"],
                 params={"files": sorted(p["diff"]["files"]), "summary": p["summary"]})
    return {"id": p["id"], "commit": p["commit"], "files": sorted(p["diff"]["files"]), "evidence": p["evidence"]}
