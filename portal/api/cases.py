"""Ontology test cases (spec ontology-tests; design P5, P6).

  GET  /api/cases                      the cases, with their last result
  GET  /api/cases/{id}                 one case
  POST /api/cases                      save an investigation as a case           (tester)
  POST /api/cases/{id}/run             run with and without a proposal            (tester)
  POST /api/cases/run-all              every case, as a background job            (tester)

A case lives in cases/<id>.yaml, checked by portal/grammar/case.schema.yaml and
committed with the author of the token. Running a case calls the investigation
twice, without and with the proposal, and compares the IDs per hop and per fact
group; the case passes when every expected ID shows up. Extra IDs are listed,
not failed. Each run goes to the test results (portal-tests).
"""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import yaml
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from cogl import checks, language
from context import git
from discovery.decision import lock
from discovery.workspace import write_yaml
from portal.api.auth import Person, require
from portal.api.graph import TraversalRequest, ontology_for, run_traversal
from portal.api.results import latest_by_case, ontology_version

language.register_grammar("case", Path(__file__).resolve().parents[1] / "grammar" / "case.schema.yaml")

router = APIRouter()


def cases_dir(workspace):
    return Path(workspace.root) / "cases"


def list_cases(workspace):
    """{case id: case}, read from cases/*.yaml."""
    out = {}
    for path in sorted(cases_dir(workspace).glob("*.yaml")):
        case = yaml.safe_load(path.read_text(encoding="utf-8"))
        out[case["id"]] = case
    return out


def case_id(technique, value, at, network, scope):
    key = json.dumps([technique, value, at, network, scope], sort_keys=True)
    return "case-" + hashlib.sha1(key.encode()).hexdigest()[:10]


def ids_per_hop(result):
    return {h["id"]: sorted(n["id"] for n in h["nodes"]) for h in result["hops"]}


def ids_per_fact(result):
    return {group: sorted(f["id"] for f in docs) for group, docs in result["facts"].items()}


# --- save ----------------------------------------------------------------------------------------
class SaveCase(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    question: str | None = Field(None, max_length=2000)
    technique: str = Field("T1071", pattern=checks.PATTERN_ID, max_length=checks.PATTERN_ID_MAX)
    value: str = Field(min_length=1, max_length=500)
    at: str | None = Field(None, max_length=40)
    network: str | None = Field(None, max_length=500)
    scope: str | None = Field(None, max_length=500)
    remove: list[str] = Field(default_factory=list, max_length=500)


@router.post("/api/cases", status_code=201)
def save_case(body: SaveCase, request: Request, person: Person = Depends(require("tester"))):
    """Runs the investigation (without proposal), takes out the removed IDs and saves it as the expected result."""
    audit, workspace = request.app.state.audit, request.app.state.workspace
    author = person.author
    traversal = TraversalRequest(technique=body.technique, value=body.value, at=body.at, network=body.network,
                                 scope=body.scope)
    result = run_traversal(request, traversal)
    if not result["found"]:
        raise HTTPException(422, "the investigation found no entity; nothing to save")
    if result["ambiguous"]:
        raise HTTPException(422, "the observable is ambiguous; give the network or the scope first")
    removed = set(body.remove)
    hops = {h: [i for i in ids if i not in removed] for h, ids in ids_per_hop(result).items()}
    facts = {g: [i for i in ids if i not in removed] for g, ids in ids_per_fact(result).items()}
    id_ = case_id(body.technique, body.value, body.at, body.network, body.scope)
    case = {"id": id_, "title": body.title.strip(), **({"question": body.question.strip()} if body.question else {}),
            "pattern": body.technique, "observable": body.value, "at": body.at, "network": body.network,
            "scope": body.scope, "expected": {"hops": hops, "facts": facts},
            **({"removed": sorted(removed)} if removed else {}),
            "created_by": author, "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    errors = language.check_shape(case, "case")
    if errors:
        raise HTTPException(422, f"the case does not follow the case grammar: {errors}")
    path = cases_dir(workspace) / f"{id_}.yaml"
    with lock(workspace):
        if path.exists():
            audit.record(request, person, "refused", action="save_case", target=id_,
                         detail="a case for this investigation already exists")
            raise HTTPException(409, f"a case for this investigation already exists: {id_}")
        write_yaml(path, case)
        try:
            commit = git.commit(git.repository_root(workspace.root), [path], f"cases: add {id_}\n\n{case['title']}",
                                author)
        except git.GitError as error:
            path.unlink(missing_ok=True)
            audit.record(request, person, "error", action="save_case", target=id_, detail=str(error))
            raise HTTPException(500, f"commit failed, nothing was saved: {error}") from error
    audit.record(request, person, "ok", action="save_case", target=id_, commit=commit,
                 params={"title": case["title"], "removed": len(removed)})
    return {"case": case, "commit": commit}


@router.get("/api/cases")
def all_cases(request: Request, proposal: str | None = None, person: Person = Depends(require("reader"))):
    workspace = request.app.state.workspace
    version = ontology_version(workspace.root)
    latest = latest_by_case(request.app.state.results, proposal=proposal)
    return {"ontology_version": version, "cases": [
        {**c, "last_run": {**latest[i], "current": latest[i].get("ontology_version") == version}
         if i in latest else None} for i, c in list_cases(workspace).items()]}


@router.get("/api/cases/{id_}")
def one_case(id_: str, request: Request, person: Person = Depends(require("reader"))):
    case = list_cases(request.app.state.workspace).get(id_)
    if not case:
        raise HTTPException(404, f"no case {id_}")
    return case


# --- run and compare (design P6) -----------------------------------------------------------------
def compare_groups(expected, without, with_=None):
    """Per group: the IDs without and with the proposal, what came in and went out, and what the case misses."""
    out = {}
    for group in sorted(set(expected) | set(without) | set(with_ or {})):
        exp, a = set(expected.get(group, [])), set(without.get(group, []))
        row = {"expected": sorted(exp), "without": sorted(a), "missing_without": sorted(exp - a),
               "extra_without": sorted(a - exp)}
        if with_ is not None:
            b = set(with_.get(group, []))
            row.update({"with": sorted(b), "entered": sorted(b - a), "left": sorted(a - b),
                        "missing_with": sorted(exp - b), "extra_with": sorted(b - exp)})
        out[group] = row
    return out


def run_case(request, case, proposal=None, person=None):
    """Runs one case without and (when given) with a proposal; saves and returns the comparison."""
    body = TraversalRequest(technique=case["pattern"], value=case["observable"], at=case.get("at"),
                            network=case.get("network"), scope=case.get("scope"))
    without = run_traversal(request, body)
    with_ = None
    if proposal:
        with_ = run_traversal(request, body.model_copy(update={"proposal": proposal}),
                              ontology_for(request, proposal))
    hops = compare_groups(case["expected"]["hops"], ids_per_hop(without), ids_per_hop(with_) if with_ else None)
    facts = compare_groups(case["expected"]["facts"], ids_per_fact(without), ids_per_fact(with_) if with_ else None)
    groups = [*hops.values(), *facts.values()]
    passed_without = not any(g["missing_without"] for g in groups)
    passed_with = not any(g["missing_with"] for g in groups) if with_ else None
    passed = passed_with if with_ else passed_without
    if with_ and passed_without and not passed_with:
        verdict = "failed_with_proposal"
    elif passed:
        verdict = "passed"
    else:
        verdict = "failed"
    run = {"kind": "case", "case": case["id"], "proposal": proposal,
           "ontology_version": ontology_version(request.app.state.workspace.root),
           "person": person.username if person else None, "passed": passed, "passed_without": passed_without,
           "passed_with": passed_with, "summary": verdict,
           "detail": {"hops": hops, "facts": facts,
                      "queries": {"without": without["queries"], **({"with": with_["queries"]} if with_ else {})},
                      "hop_order": [h["id"] for h in without["hops"]]}}
    return request.app.state.results.save(run)


class RunCase(BaseModel):
    proposal: str | None = Field(None, max_length=40)


@router.post("/api/cases/{id_}/run")
def run_one(id_: str, request: Request, body: RunCase | None = None, person: Person = Depends(require("tester"))):
    case = list_cases(request.app.state.workspace).get(id_)
    if not case:
        raise HTTPException(404, f"no case {id_}")
    proposal = (body or RunCase()).proposal
    run = run_case(request, case, proposal, person)
    request.app.state.audit.record(request, person, "ok", action="run_case", target=id_,
                                   params={"proposal": proposal, "result": run["summary"]})
    return run


@router.post("/api/cases/run-all", status_code=202)
def run_all(request: Request, body: RunCase | None = None, person: Person = Depends(require("tester"))):
    from portal.api.proposals import start_job
    proposal = (body or RunCase()).proposal
    cases = list_cases(request.app.state.workspace)

    def work():
        runs = [run_case(request, c, proposal, person) for c in cases.values()]
        return {"proposal": proposal, "runs": len(runs), "passed": sum(1 for r in runs if r["passed"]),
                "results": {r["case"]: r["summary"] for r in runs}}

    return start_job(request, person, "run_cases", proposal or "-", work, params={"cases": len(cases)})
