"""Crown jewel suggestions (openspec/specs/crown-jewel-suggestions).

  GET /api/crown-jewels/suggestions   the data stores that look like crown jewels and nobody declared,
                                      with the signals and the total                      (reader)

Read only. A suggestion becomes a proposal only when a tester saves it in the editor (POST /api/edits with
suggestion), and then the signals are computed again on the server.
"""
from fastapi import APIRouter, Depends, HTTPException, Query, Request

from context import crown_jewel_suggestions as suggestions
from portal.api.auth import Person, require

router = APIRouter()


@router.get("/api/crown-jewels/suggestions")
def list_suggestions(request: Request, at: str | None = Query(None, max_length=40),
                     limit: int = Query(20, ge=1, le=200), person: Person = Depends(require("reader"))):
    state = request.app.state
    try:
        result = suggestions.suggest(state.new_graph(), state.new_facts(), at=at, limit=limit)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    for c in result["candidates"]:
        c["draft"] = suggestions.draft(c)
    return result
