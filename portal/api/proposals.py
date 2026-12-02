"""Proposal review endpoints (spec proposal-review; design P5, P8).

  GET  /api/proposals                         list, pending in impact order, with filters
  GET  /api/proposals/{id}                    detail: diff, evidence, impact, dependencies, judgments, tests
  POST /api/proposals/{id}/trial              put under trial            (tester, job)
  POST /api/proposals/{id}/discard-trial      discard the trial          (tester, job)
  POST /api/proposals/{id}/approve            approve                    (approver, job)
  POST /api/proposals/{id}/reject             reject with a reason       (approver)
  POST /api/proposals/{id}/judgments          record "makes sense" or not (tester)
  GET  /api/jobs/{id}                         state of a background job

Decisions go through discovery.decision and discovery.trial, as from the command
line; the author is the person of the token. Before approving, every test case
must have run with the proposal on the ontology version in force, and a failing
case needs a justification.
"""
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from context import git
from discovery import decision, proposals as discovery_proposals, trial
from discovery.decision import RELATIONSHIP_NAME, lock
from discovery.workspace import write_yaml
from portal.api.auth import Person, require
from portal.api.computations import CHANGING_ACTIONS
from portal.api.cases import list_cases
from portal.api.results import latest_by_case, ontology_version

router = APIRouter()
STATES = ("pending", "approved", "rejected", "invalid")


def workspace_of(request):
    return request.app.state.workspace


def types_of(p):
    if p["kind"] == "mapping":
        return [p.get("type")]
    return [(p.get("from") or {}).get("type"), (p.get("to") or {}).get("type")]


def list_view(p):
    evidence = p.get("evidence") or {}
    return {"id": p["id"], "kind": p["kind"], "source": p["source"], "state": p["state"], "summary": p["summary"],
            "types": types_of(p), "relationship": p.get("relationship"), "rate": evidence.get("rate"),
            "support": evidence.get("support"), "impact": p.get("impact") or {},
            "under_trial": bool((p.get("trial") or {}).get("active")), "depends_on": p.get("depends_on") or [],
            "errors": p.get("errors") or []}


def read_proposal(workspace, id_):
    state, _ = workspace.locate(id_)
    if state is None:
        raise HTTPException(404, f"proposal {id_} does not exist")
    return workspace.read(id_)


@router.get("/api/proposals")
def list_proposals(request: Request, state: str = Query("pending"), kind: str | None = None,
                   source: str | None = None, trial_state: str | None = Query(None, alias="trial"),
                   person: Person = Depends(require("reader"))):
    if state not in STATES:
        raise HTTPException(422, f"state must be one of {', '.join(STATES)}")
    items = workspace_of(request).all_in(state)
    if state == "pending":
        items.sort(key=discovery_proposals.sort_key)
    views = [list_view(p) for p in items]
    if kind:
        views = [v for v in views if v["kind"] == kind]
    if source:
        views = [v for v in views if v["source"] == source]
    if trial_state in ("active", "none"):
        views = [v for v in views if v["under_trial"] == (trial_state == "active")]
    counts = {s: len(list((workspace_of(request).proposals / s).glob("*.yaml"))) for s in STATES}
    return {"state": state, "counts": counts, "proposals": views}


def dependencies(workspace, p):
    out = []
    for dep in p.get("depends_on") or []:
        state, _ = workspace.locate(dep)
        summary = workspace.read(dep)["summary"] if state else None
        out.append({"id": dep, "state": state, "summary": summary})
    return out


def current_version(request):
    return ontology_version(workspace_of(request).root)


def gate(request, id_):
    """What the approval needs from the test cases (design P5): {cases, missing, failed, version}."""
    workspace = workspace_of(request)
    cases = sorted(list_cases(workspace))
    version = current_version(request)
    latest = latest_by_case(request.app.state.results, proposal=id_, ontology_version=version)
    missing = [c for c in cases if c not in latest]
    failed = [c for c in cases if c in latest and not latest[c]["passed"]]
    return {"version": version, "cases": cases, "missing": missing, "failed": failed}


@router.get("/api/proposals/{id_}")
def detail(id_: str, request: Request, person: Person = Depends(require("reader"))):
    workspace = workspace_of(request)
    p = read_proposal(workspace, id_)
    deps = dependencies(workspace, p)
    version = current_version(request)
    tests = []
    for case, run in sorted(latest_by_case(request.app.state.results, proposal=id_).items()):
        tests.append({**run, "current": run.get("ontology_version") == version})
    pending = p["state"] == "pending"
    blocked_by = [d["id"] for d in deps if d["state"] != "approved"]
    return {
        "proposal": p, "dependencies": deps, "judgments": p.get("judgments") or [], "tests": tests,
        "gate": gate(request, id_) if pending else None, "errors": p.get("errors") or [],
        "actions": {
            "trial": pending and not (p.get("trial") or {}).get("active"),
            "discard_trial": pending and bool((p.get("trial") or {}).get("active")),
            "approve": pending and not blocked_by,
            "reject": p["state"] in ("pending", "invalid"),
            "needs_relationship_name": p["kind"] == "new_relationship",
            "blocked_by": blocked_by,
        },
    }


# --- actions -------------------------------------------------------------------------------------
class TrialBody(BaseModel):
    relationship_name: str | None = Field(None, max_length=80)


class ApproveBody(BaseModel):
    relationship_name: str | None = Field(None, max_length=80)
    justification: str | None = Field(None, max_length=2000)


class RejectBody(BaseModel):
    reason: str = Field("", max_length=2000)


def refuse(request, person, status, detail, action, target, params=None):
    request.app.state.audit.record(request, person, "refused", action=action, target=target, params=params,
                                   detail=detail)
    raise HTTPException(status, detail)


def start_job(request, person, action, target, work, params=None):
    audit = request.app.state.audit

    def done(job):
        result = job.get("result") or {}
        outcome = "ok" if job["state"] == "ok" else ("refused" if job.get("refused") else "error")
        audit.record(request, person, outcome, action=action, target=target, params=params,
                     commit=result.get("commit") if isinstance(result, dict) else None, detail=job.get("error"))
        if action in CHANGING_ACTIONS and job["state"] == "ok":
            request.app.state.computations.after_change()  # catch up now, not at the next check

    job = request.app.state.jobs.start(action, target, person, work, done)
    return {"job_id": job["id"], "state": job["state"]}


def stores(request):
    return request.app.state.new_graph(), request.app.state.new_facts()


@router.post("/api/proposals/{id_}/trial", status_code=202)
def put_under_trial(id_: str, request: Request, body: TrialBody | None = None,
                    person: Person = Depends(require("tester"))):
    body = body or TrialBody()
    workspace = workspace_of(request)
    p = read_proposal(workspace, id_)
    if p["state"] != "pending":
        refuse(request, person, 409, f"only a pending proposal can be trialed; {id_} is {p['state']}", "trial", id_)
    graph, facts = stores(request)
    return start_job(request, person, "trial", id_,
                     lambda: trial.prepare(id_, workspace, graph, facts, relationship_name=body.relationship_name),
                     params=body.model_dump(exclude_none=True))


@router.post("/api/proposals/{id_}/discard-trial", status_code=202)
def discard_trial(id_: str, request: Request, person: Person = Depends(require("tester"))):
    workspace = workspace_of(request)
    read_proposal(workspace, id_)
    graph, facts = stores(request)
    return start_job(request, person, "discard_trial", id_, lambda: trial.discard(id_, workspace, graph, facts))


@router.post("/api/proposals/{id_}/approve", status_code=202)
def approve(id_: str, body: ApproveBody, request: Request, person: Person = Depends(require("approver"))):
    workspace = workspace_of(request)
    p = read_proposal(workspace, id_)
    params = body.model_dump(exclude_none=True)
    author = person.author
    if p["state"] != "pending":
        refuse(request, person, 409, f"proposal {id_} is not pending (it is {p['state']})", "approve", id_, params)
    blocked = [d["id"] for d in dependencies(workspace, p) if d["state"] != "approved"]
    if blocked:
        refuse(request, person, 409, f"first approve the proposal(s) this one depends on: {', '.join(blocked)}",
               "approve", id_, params)
    if p["kind"] == "new_relationship":
        if not body.relationship_name:
            refuse(request, person, 422, "a new relationship needs its final name", "approve", id_, params)
        if not RELATIONSHIP_NAME.match(body.relationship_name):
            refuse(request, person, 422, "the relationship name must be in upper case, with letters, digits and _",
                   "approve", id_, params)
    g = gate(request, id_)
    if g["missing"]:
        refuse(request, person, 409, "run the test cases with this proposal on the ontology version in force "
               f"first: {', '.join(g['missing'])}", "approve", id_, params)
    justification = (body.justification or "").strip() or None
    if g["failed"] and not justification:
        refuse(request, person, 409, f"case(s) failing with this proposal: {', '.join(g['failed'])}; "
               "approving needs a justification", "approve", id_, params)
    graph, facts = stores(request)
    return start_job(request, person, "approve", id_, lambda: decision.approve(
        id_, author, workspace, graph, facts, relationship_name=body.relationship_name,
        justification=justification), params={**params, "failed_cases": g["failed"]})


@router.post("/api/proposals/{id_}/reject")
def reject(id_: str, body: RejectBody, request: Request, person: Person = Depends(require("approver"))):
    workspace = workspace_of(request)
    read_proposal(workspace, id_)
    author = person.author
    reason = body.reason.strip()
    if not reason:
        refuse(request, person, 422, "a rejection needs a reason", "reject", id_)
    graph, facts = stores(request)
    try:
        result = decision.reject(id_, author, reason, workspace, graph, facts)
    except decision.Refusal as error:
        refuse(request, person, 409, str(error), "reject", id_, {"reason": reason})
    request.app.state.audit.record(request, person, "ok", action="reject", target=id_, params={"reason": reason},
                                   commit=result.get("commit"))
    return result


class JudgmentBody(BaseModel):
    verdict: Literal["makes_sense", "does_not_make_sense"]
    comment: str = Field("", max_length=4000)
    case: str | None = Field(None, max_length=40)


@router.post("/api/proposals/{id_}/judgments", status_code=201)
def judge(id_: str, body: JudgmentBody, request: Request, person: Person = Depends(require("tester"))):
    """Appends a judgment to the proposal file and commits it, with who judged and the ontology version."""
    workspace = workspace_of(request)
    author = person.author
    with lock(workspace):
        p = read_proposal(workspace, id_)
        if p["state"] not in ("pending", "invalid"):
            refuse(request, person, 409, f"proposal {id_} is already decided ({p['state']})", "judge", id_)
        _, path = workspace.locate(id_)
        judgment = {"verdict": body.verdict, "comment": body.comment.strip(), "by": author,
                    "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "ontology_version": current_version(request), **({"case": body.case} if body.case else {})}
        original = path.read_text(encoding="utf-8")
        p["judgments"] = [*(p.get("judgments") or []), judgment]
        errors = discovery_proposals.shape_errors(p)
        if errors:
            raise HTTPException(500, f"the judged proposal would break the proposal grammar: {errors}")
        write_yaml(path, p)
        try:
            commit = git.commit(git.repository_root(workspace.root), [path],
                                f"ontology: judge {id_} ({body.verdict})\n\n{judgment['comment']}", author)
        except git.GitError as error:
            path.write_text(original, encoding="utf-8")
            request.app.state.audit.record(request, person, "error", action="judge", target=id_, detail=str(error))
            raise HTTPException(500, f"commit failed, nothing was saved: {error}") from error
    request.app.state.audit.record(request, person, "ok", action="judge", target=id_, commit=commit,
                                   params={"verdict": body.verdict, "case": body.case})
    return {"judgment": judgment, "commit": commit}


@router.get("/api/jobs/{job_id}")
def job(job_id: str, request: Request, person: Person = Depends(require("reader"))):
    found = request.app.state.jobs.get(job_id)
    if not found:
        raise HTTPException(404, f"no job {job_id}")
    return found
