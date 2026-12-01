"""Graph and ontology endpoints of the portal (spec graph-visualization).

  GET  /api/entities                 search by id or name
  GET  /api/entities/neighbors       direct neighbours of one entity, with the edge details
  POST /api/traversal                runs a pattern hop by hop (context.investigate)
  POST /api/cypher                   free read-only Cypher (design P4)
  GET  /api/ontology                 types, relationships and patterns of the ontology in force
  GET  /api/ontology/history         versions, with proposal, approver and commit
  GET  /api/ontology/defects         defects of the loaded graph (cogl verify)

Data under trial (load_state in_trial) only shows up when the request names its
proposal, through the same filter the investigation tools use.
"""
import re
import subprocess
import time
from pathlib import Path

import yaml
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from cogl import checks
from cogl.verify import summary as defect_summary, verify
from context.investigate import investigate
from context.tools import visible
from context.verify import read_graph
from ontology import validate
from portal.api.auth import Person, require

ROOT = Path(__file__).resolve().parents[2]
ONTOLOGY = ROOT / "ontology"
NEIGHBOR_LIMIT = 50
EDGE_FIELDS = ("source", "since", "until", "rule", "proposal", "load_state", "origin_level", "level", "pod",
               "ontology_version")

router = APIRouter()


def graph_of(request):
    return request.app.state.graph


def facts_of(request):
    return request.app.state.facts


def ontology_for(request, proposal):
    """Ontology folder an investigation with `proposal` runs on: an edit proposal brings its own (task 6.2)."""
    resolver = getattr(request.app.state, "ontology_for", None)
    return resolver(proposal) if resolver and proposal else None


def node_view(props):
    props = dict(props or {})
    return {"id": props.pop("id", None), "type": props.pop("type", None), "name": props.get("name"),
            "props": props}


def edge_view(props):
    props = dict(props or {})
    out = {k: props.pop(k) for k in EDGE_FIELDS if k in props}
    if props:
        out["other"] = props
    out["in_trial"] = out.get("load_state") == "in_trial"
    return out


# --- entities ------------------------------------------------------------------------------------
@router.get("/api/entities")
def search_entities(request: Request, q: str = Query(min_length=2, max_length=200), type: str | None = None,
                    limit: int = Query(20, ge=1, le=100), person: Person = Depends(require("reader"))):
    """Entities whose id or name contains q (case insensitive), exact matches first."""
    if type is not None and not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", type):
        raise HTTPException(422, "type must be an ontology type name")
    label = f":`{type}`" if type else ""
    rows = graph_of(request).cypher(
        f"MATCH (n:Entity{label}) WHERE toLower(n.id) CONTAINS toLower($q) OR toLower(n.name) CONTAINS toLower($q) "
        "RETURN n, (n.id = $q OR n.name = $q) AS exact ORDER BY exact DESC, n.name, n.id LIMIT $limit",
        q=q, limit=limit)
    return {"query": q, "entities": [node_view(r["n"]) for r in rows]}


@router.get("/api/entities/neighbors")
def neighbors(request: Request, id: str = Query(min_length=1, max_length=500), relationship: str | None = None,
              at: str | None = None, proposal: str | None = None,
              limit: int = Query(NEIGHBOR_LIMIT, ge=1, le=500), person: Person = Depends(require("reader"))):
    """Direct neighbours of an entity, in both directions.

    relationship: only edges of this type. at: only edges in force at that instant.
    proposal: also the edges under trial of that proposal.
    The answer says the total and the count per relationship, so the screen can
    show "50 of 120" and offer the filter.
    """
    if relationship is not None and not re.fullmatch(r"[A-Z][A-Z0-9_]*", relationship):
        raise HTTPException(422, "relationship must be an ontology relationship name")
    graph = graph_of(request)
    found = graph.cypher("MATCH (n:Entity {id: $id}) RETURN n", id=id)
    if not found:
        raise HTTPException(404, f"no entity with id {id}")
    rel = f":`{relationship}`" if relationship else ""
    when = "AND r.since <= $at AND (r.until IS NULL OR r.until > $at)" if at else ""
    where = f"WHERE {visible()} {when}"
    counts = graph.cypher(f"MATCH (n:Entity {{id: $id}})-[r{rel}]-(m:Entity) {where} "
                          "RETURN type(r) AS relationship, count(*) AS n ORDER BY relationship",
                          id=id, at=at, proposal=proposal)
    rows = graph.cypher(
        f"MATCH (n:Entity {{id: $id}})-[r{rel}]-(m:Entity) {where} "
        "RETURN type(r) AS relationship, startNode(r) = n AS outgoing, properties(r) AS edge, m "
        "ORDER BY relationship, m.name, m.id LIMIT $limit",
        id=id, at=at, proposal=proposal, limit=limit)
    edges, nodes = [], {}
    for r in rows:
        other = node_view(r["m"])
        nodes[other["id"]] = other
        edges.append({"relationship": r["relationship"], "from": id if r["outgoing"] else other["id"],
                      "to": other["id"] if r["outgoing"] else id, **edge_view(r["edge"])})
    total = sum(c["n"] for c in counts)
    return {"node": node_view(found[0]["n"]), "total": total, "shown": len(edges), "limit": limit,
            "by_relationship": {c["relationship"]: c["n"] for c in counts},
            "nodes": list(nodes.values()), "edges": edges}


# --- traversal -----------------------------------------------------------------------------------
class TraversalRequest(BaseModel):
    technique: str = Field("T1071", pattern=checks.PATTERN_ID, max_length=checks.PATTERN_ID_MAX)
    value: str = Field(min_length=1, max_length=500)
    at: str | None = Field(None, max_length=40)
    scope: str | None = Field(None, max_length=500)
    network: str | None = Field(None, max_length=500)
    proposal: str | None = Field(None, max_length=40)


def fact_view(doc):
    c = doc.get("context") or {}
    target = c.get("target") or {}
    return {"id": c.get("id"), "type": c.get("type"), "title": doc.get("title"),
            "severity": (doc.get("vulnerability") or {}).get("severity") or doc.get("severity"),
            "source": c.get("source"), "state": c.get("state"), "target": target.get("id"),
            "in_trial": c.get("load_state") == "in_trial", "at": doc.get("@timestamp")}


def hops_view(pattern, traversal):
    """The hops in pattern order, each with its relationship, the nodes reached and its query count.

    traverse() runs one graph query per hop that has origins, so a hop with no
    origins (an earlier hop came back empty) costs none.
    """
    arrival = {"start": True}
    out = []
    for hop in pattern["hops"]:
        origins = any(arrival.get(o) for o in validate.as_list(hop["starts_from"]))
        rows = traversal.get(hop["id"], [])
        nodes = {}
        for r in rows:
            nodes.setdefault(r["node"]["id"], node_view(r["node"]))
        out.append({
            "id": hop["id"], "question": hop.get("question"), "relationship": hop["relationship"],
            "from": hop["from"], "to": hop["to"], "direction": hop.get("direction", "forward"),
            "starts_from": validate.as_list(hop["starts_from"]), "queries": 1 if origins else 0,
            "nodes": list(nodes.values()),
            "edges": [{"from": r["from"], "to": r["node"]["id"], "depth": r.get("depth", 1), **edge_view(r["edge"])}
                      for r in rows],
        })
        arrival[hop["id"]] = bool(rows)
    return out


def run_traversal(request, body, ontology=None):
    """investigate() shaped for the screen. Shared by the traversal endpoint and the test cases."""
    try:
        r = investigate(body.value, body.at, scope=body.scope, network=body.network, technique=body.technique,
                        graph=request.app.state.new_graph(), facts=request.app.state.new_facts(),
                        proposal=body.proposal, ontology=ontology or ontology_dir(request))
    except FileNotFoundError as error:
        raise HTTPException(404, f"no pattern {body.technique}") from error
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    pattern = r["pattern"]
    ambiguous = len(r["candidates"]) > 1
    return {
        "technique": body.technique, "name": pattern.get("name"), "observable": body.value, "at": body.at,
        "scope": body.scope, "network": body.network, "proposal": body.proposal,
        "candidates": r["candidates"], "ambiguous": ambiguous, "found": bool(r["candidates"]),
        "hops": hops_view(pattern, r["traversal"]) if r["traversal"] else [],
        "facts": {fid: [fact_view(d) for d in docs] for fid, docs in r["facts"].items()},
        "queries": r["queries"],
    }


@router.post("/api/traversal")
def traversal(body: TraversalRequest, request: Request, person: Person = Depends(require("reader"))):
    """Runs the pattern. With more than one candidate it returns them and no hops: the caller picks one
    (by its network) and runs again."""
    return run_traversal(request, body, ontology_for(request, body.proposal))


# --- free Cypher (design P4) ---------------------------------------------------------------------
class CypherRequest(BaseModel):
    query: str = Field(min_length=1, max_length=5000)


ALLOWED_PROCEDURES = {"db.labels", "db.relationshipTypes", "db.schema.visualization"}
BLOCKED = re.compile(r"(?<![\w.`$])(LOAD\s+CSV|SHOW|USE|TERMINATE|ALTER|GRANT|DENY|REVOKE|START|STOP)\b",
                     re.IGNORECASE)
CALL = re.compile(r"(?<![\w.`$])CALL\s+(?!\{|\()([A-Za-z_][\w.]*)", re.IGNORECASE)
STRINGS_AND_COMMENTS = re.compile(r"'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"|`[^`]*`|//[^\n]*|/\*.*?\*/", re.DOTALL)
TIMEOUT_SECONDS = 10
MAX_ROWS = 1000


def screen_query(query):
    """Reasons to refuse a query before it reaches the database, or None.

    The READ session is the guard against writes; this is the second barrier: only the
    listed read procedures, and no LOAD CSV (it reads files and URLs) nor admin commands.
    """
    code = STRINGS_AND_COMMENTS.sub(" ", query)
    blocked = BLOCKED.search(code)
    if blocked:
        return f"{' '.join(blocked.group(1).upper().split())} is not allowed in the portal"
    for name in CALL.findall(code):
        if name not in ALLOWED_PROCEDURES:
            return f"procedure {name} is not allowed; allowed: {', '.join(sorted(ALLOWED_PROCEDURES))}"
    return None


def to_json(value, graph):
    import neo4j.graph as ng
    from neo4j.spatial import Point
    from neo4j.time import Date, DateTime, Duration, Time

    if isinstance(value, ng.Node):
        props = dict(value)
        key = props.get("id") or value.element_id
        graph["nodes"].setdefault(key, {"id": key, "labels": sorted(value.labels), "type": props.get("type"),
                                        "name": props.get("name"), "props": props})
        return {"node": key, "labels": sorted(value.labels), "props": props}
    if isinstance(value, ng.Relationship):
        props = dict(value)
        start = to_json(value.start_node, graph)["node"]
        end = to_json(value.end_node, graph)["node"]
        graph["edges"].setdefault(value.element_id, {"id": value.element_id, "relationship": value.type,
                                                     "from": start, "to": end, **edge_view(props)})
        return {"relationship": value.type, "from": start, "to": end, "props": props}
    if isinstance(value, ng.Path):
        return {"path": [to_json(r, graph) for r in value.relationships]}
    if isinstance(value, (list, tuple)):
        return [to_json(v, graph) for v in value]
    if isinstance(value, dict):
        return {k: to_json(v, graph) for k, v in value.items()}
    if isinstance(value, (Date, DateTime, Time, Duration, Point)):
        return str(value)
    return value


def run_read_only(driver, query):
    import neo4j

    @neo4j.unit_of_work(timeout=TIMEOUT_SECONDS)
    def work(tx):
        result = tx.run(query)
        records = result.fetch(MAX_ROWS + 1)
        return list(result.keys()), records

    with driver.session(default_access_mode=neo4j.READ_ACCESS) as session:
        return session.execute_read(work)


@router.post("/api/cypher")
def cypher(body: CypherRequest, request: Request, person: Person = Depends(require("tester"))):
    from neo4j.exceptions import ClientError, Neo4jError

    audit = request.app.state.audit
    refusal = screen_query(body.query)
    if refusal:
        audit.record(request, person, "refused", action="cypher", query=body.query, detail=refusal)
        raise HTTPException(403, refusal)
    start = time.monotonic()
    try:
        columns, records = run_read_only(request.app.state.neo4j(), body.query)
    except ClientError as error:
        if error.code == "Neo.ClientError.Statement.AccessMode":
            detail = "the portal only runs read queries; this query writes to the graph"
            audit.record(request, person, "refused", action="cypher", query=body.query, detail=detail)
            raise HTTPException(403, detail) from error
        if "TransactionTimedOut" in (error.code or ""):
            detail = f"the query passed the {TIMEOUT_SECONDS} s limit and was stopped"
            audit.record(request, person, "error", action="cypher", query=body.query, detail=detail)
            raise HTTPException(408, detail) from error
        audit.record(request, person, "error", action="cypher", query=body.query, detail=error.message)
        raise HTTPException(400, error.message or str(error)) from error
    except Neo4jError as error:
        audit.record(request, person, "error", action="cypher", query=body.query, detail=str(error))
        raise HTTPException(502, f"graph database error: {error}") from error
    elapsed_ms = round((time.monotonic() - start) * 1000, 1)
    truncated = len(records) > MAX_ROWS
    graph = {"nodes": {}, "edges": {}}
    rows = [[to_json(record[c], graph) for c in columns] for record in records[:MAX_ROWS]]
    audit.record(request, person, "ok", action="cypher", query=body.query,
                 params={"rows": len(rows), "truncated": truncated, "ms": elapsed_ms})
    return {"columns": columns, "rows": rows, "row_count": len(rows), "truncated": truncated,
            "max_rows": MAX_ROWS, "elapsed_ms": elapsed_ms, "timeout_s": TIMEOUT_SECONDS,
            "graph": {"nodes": list(graph["nodes"].values()), "edges": list(graph["edges"].values())},
            "warning": "free Cypher shows the raw graph, including edges under trial (load_state in_trial)"}


# --- ontology ------------------------------------------------------------------------------------
def ontology_dir(request):
    """The ontology in force: the workspace's (the project's, or a copy in the tests)."""
    override = getattr(request.app.state, "ontology_dir", None)
    if override:
        return Path(override)
    workspace = getattr(request.app.state, "workspace", None)
    return Path(workspace.ontology) if workspace else ONTOLOGY


@router.get("/api/ontology")
def ontology(request: Request, person: Person = Depends(require("reader"))):
    folder = ontology_dir(request)
    m = validate.load_model(folder)
    types = [{"name": t.name, "parent": t.parent, "abstract": t.abstract, "mixin": t.mixin,
              "lineage": list(t.lineage), "storage": t.storage, "key": t.key, "index": t.index,
              "attributes": t.attributes, "description": t.description,
              "children": sorted(c.name for c in m.types.values() if c.parent == t.name)}
             for t in m.types.values()]
    relationships = [{"name": r.name, "from": list(r.sources), "to": list(r.targets), "storage": r.storage,
                      "transitive": r.transitive, "attributes": r.attributes, "proposal": r.proposal,
                      "description": r.description,
                      "from_types": m.accepted_types(r.sources), "to_types": m.accepted_types(r.targets)}
                     for r in m.relationships.values()]
    patterns = []
    for path in sorted((folder / "patterns").glob("*.yaml")):
        p = checks.load_pattern(path.stem, folder)
        patterns.append({"technique": p["technique"], "name": p.get("name"), "scenario": p.get("scenario"),
                         "start_type": p.get("start_type"),
                         "hops": [{"id": h["id"], "relationship": h["relationship"], "from": h["from"], "to": h["to"],
                                   "starts_from": validate.as_list(h["starts_from"]), "question": h.get("question")}
                                  for h in p["hops"]],
                         "facts": [{"id": f["id"], "from": f["from"], "target": f["target"]}
                                   for f in p.get("facts") or []]})
    roots = sorted(t["name"] for t in types if t["parent"] is None and not t["mixin"])
    return {"version": m.version, "roots": roots, "types": types, "relationships": relationships,
            "enums": m.enums, "patterns": patterns}


def commit_of(proposal_id, repository=ROOT):
    """Hash of the commit that approved a proposal (its message names the proposal)."""
    r = subprocess.run(["git", "-C", str(repository), "log", "-1", "--format=%H", "--fixed-strings",
                        f"--grep=approve {proposal_id} "], capture_output=True, text=True)
    return r.stdout.strip() or None


@router.get("/api/ontology/history")
def history(request: Request, person: Person = Depends(require("reader"))):
    path = ontology_dir(request) / "history.yaml"
    entries = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else []
    workspace = getattr(request.app.state, "workspace", None)
    repository = getattr(request.app.state, "repository", None) or (workspace.root if workspace else ROOT)
    versions = [{**e, "commit": commit_of(e["proposal"], repository) if e.get("proposal") else None}
                for e in reversed(entries or [])]
    return {"version": validate.load_model(ontology_dir(request)).version, "versions": versions}


@router.get("/api/ontology/defects")
def defects(request: Request, person: Person = Depends(require("reader"))):
    """Defects of the loaded graph against the ontology in force (the checks of cogl verify)."""
    m = validate.load_model(ontology_dir(request))
    nodes, edges = read_graph(graph_of(request).cypher)
    found = verify(m, nodes, edges)
    return {"version": m.version, "nodes": len(nodes), "edges": len(edges), "summary": defect_summary(found),
            "defects": [{"class": c, "element": e, "message": msg} for c, e, msg in found]}
