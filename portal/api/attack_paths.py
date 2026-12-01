"""Attack paths endpoint (openspec/changes/attack-paths, spec attack-paths).

  GET /api/attack-paths   the paths from the internet to the crown jewels, ordered by priority  (reader)

Read only. With an edit proposal under trial, its folder is used, so a crown jewel or a
change of the pattern under trial counts here without anything being written.
"""
from fastapi import APIRouter, Depends, HTTPException, Query, Request

from context import attack_paths as paths
from portal.api.auth import Person, require
from portal.api.graph import ontology_dir, ontology_for

router = APIRouter()


def compute(request, at=None, proposal=None, crown_jewel=None, through=None, limit=paths.MAX_PATHS):
    state = request.app.state
    try:
        return paths.attack_paths(state.new_graph(), state.new_facts(), at, proposal,
                                  ontology=ontology_for(request, proposal), base_ontology=ontology_dir(request),
                                  crown_jewel=crown_jewel, through=through, limit=limit)
    except FileNotFoundError as error:
        raise HTTPException(404, f"no attack path pattern ({paths.PATTERN}) in the ontology in use") from error


@router.get("/api/attack-paths")
def list_paths(request: Request, at: str | None = Query(None, max_length=40),
               proposal: str | None = Query(None, max_length=40),
               crown_jewel: str | None = Query(None, max_length=64, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$"),
               limit: int = Query(50, ge=1, le=paths.MAX_PATHS), person: Person = Depends(require("reader"))):
    return compute(request, at, proposal, crown_jewel, limit=limit)
