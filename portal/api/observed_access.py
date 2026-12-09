"""Observed data accesses of an entity, next to the permission (spec observed-access).

The graph keeps only the permission (ACCESSES: the identity may access the resource). Who actually
accessed what lives in Elasticsearch, as DataAccess facts (R22). This endpoint aggregates those facts
per identity -> resource pair in a time window and marks each pair against the ACCESSES edges in force
at the end of the window. Nothing is written anywhere: the edges exist only on the screen.

A denied call (data_access.outcome: failure, such as AccessDenied) is an attempt, not an access: it stays out of
the pairs, the total and the comparison with the permission, and comes apart, per pair, with its error codes
(openspec/changes/cloudtrail-denied-calls). A fact without outcome counts as an access.
"""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from context.readonly_cypher import node_view
from context.tools import trial_filter, visible
from ontology import validate
from portal.api.auth import Person, require
from portal.api.investigate import ontology_of

router = APIRouter()

WINDOWS = {"PT1H": timedelta(hours=1), "P1D": timedelta(days=1), "P7D": timedelta(days=7), "P30D": timedelta(days=30)}
PAIR_LIMIT = 50
PAGE = 1000
ACTOR, TARGET = "context.actor.id", "context.target.id"
DENIED = {"term": {"data_access.outcome": "failure"}}


def iso(moment):
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def instant(text):
    try:
        moment = datetime.fromisoformat(text)
    except ValueError as error:
        raise HTTPException(422, f"at must be an ISO 8601 instant, got {text!r}") from error
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def side_of(labels):
    """Which field of the fact holds the entity: the target for a data store, the actor for an identity."""
    if "DataStore" in labels:
        return TARGET
    if "Identity" in labels:
        return ACTOR
    return None


def pairs_of(facts, index, filters, exclude):
    """Every identity -> resource pair of the window, read page by page from a composite aggregation."""
    out, after = [], None
    while True:
        composite = {"size": PAGE, "sources": [{"actor": {"terms": {"field": ACTOR}}},
                                               {"target": {"terms": {"field": TARGET}}}]}
        if after:
            composite["after"] = after
        r = facts.search(index, {"size": 0, "query": {"bool": {"filter": filters, "must_not": exclude}},
                                 "aggs": {"pairs": {"composite": composite, "aggs": {
                                     "first": {"min": {"field": "@timestamp"}},
                                     "last": {"max": {"field": "@timestamp"}},
                                     "operations": {"terms": {"field": "data_access.operation", "size": 10}},
                                     "errors": {"terms": {"field": "data_access.error", "size": 10}},
                                     "sources": {"terms": {"field": "context.source", "size": 20}}}}}})
        agg = r["aggregations"]["pairs"]
        for b in agg["buckets"]:
            out.append({"from": b["key"]["actor"], "to": b["key"]["target"], "count": b["doc_count"],
                        "first": b["first"].get("value_as_string"), "last": b["last"].get("value_as_string"),
                        "operations": {o["key"]: o["doc_count"] for o in b["operations"]["buckets"]},
                        "errors": {o["key"]: o["doc_count"] for o in b["errors"]["buckets"]},
                        "sources": [s["key"] for s in b["sources"]["buckets"]]})
        after = agg.get("after_key")
        if not after or len(agg["buckets"]) < PAGE:
            return out


def denied_of(facts, index, mine, exclude, window, size, limit):
    """The denied attempts of the entity in the window, per pair: the attempts, the pairs found and those shown.

    window is (start, end); None when the entity has no access at all, and then the window of the given size
    ends at the latest attempt, the same rule as the accesses. Attempts without an actor stay out of the pairs."""
    filters = [*mine, DENIED]
    if window is None:
        latest = facts.search(index, {"size": 1, "_source": ["@timestamp"], "sort": [{"@timestamp": "desc"}],
                                      "query": {"bool": {"filter": filters, "must_not": exclude}}})["hits"]["hits"]
        if not latest:
            return {"total": 0, "total_pairs": 0, "shown": 0, "pairs": []}
        end = instant(latest[0]["_source"]["@timestamp"])
        window = (iso(end - WINDOWS[size]), iso(end))
    filters = [*filters, {"range": {"@timestamp": {"gte": window[0], "lte": window[1]}}}]
    pairs = sorted(pairs_of(facts, index, filters, exclude), key=lambda p: (p["last"] or "", p["from"]), reverse=True)
    return {"total": sum(p["count"] for p in pairs), "total_pairs": len(pairs), "shown": min(limit, len(pairs)),
            "pairs": pairs[:limit]}


@router.get("/api/entities/observed-access")
def observed_access(request: Request, id: str = Query(min_length=1, max_length=500),
                    window: str = Query("P1D", max_length=8), at: str | None = Query(None, max_length=40),
                    proposal: str | None = Query(None, max_length=40),
                    limit: int = Query(PAIR_LIMIT, ge=1, le=200), person: Person = Depends(require("reader"))):
    """Who actually accessed what, per identity -> resource pair, in the window that ends at `at`.

    Without `at`, the window ends at the latest access of the entity. Each pair is marked against the
    ACCESSES edges in force at the end of the window, and the edges with no access come back as unused.
    """
    if window not in WINDOWS:
        raise HTTPException(422, f"window must be one of {', '.join(WINDOWS)}")
    state = request.app.state
    graph, facts = state.new_graph(), state.new_facts()
    found = graph.cypher("MATCH (n:Entity {id: $id}) RETURN n, labels(n) AS labels", id=id)
    if not found:
        raise HTTPException(404, f"no entity with id {id}")
    side = side_of(found[0]["labels"])
    if side is None:
        raise HTTPException(422, "observed accesses exist only for data stores (buckets, databases) and identities")
    node = node_view(found[0]["n"])
    index = validate.load_model(ontology_of(state, {"proposal": proposal})).index_of("DataAccess")
    trial, exclude = trial_filter(facts, index, proposal)
    mine = [{"term": {side: id}}, *trial]
    attempts = [*exclude]       # the denied calls of the entity
    exclude = [*exclude, DENIED]  # everything else: the accesses that happened

    if at:
        end = instant(at)
    else:
        latest = facts.search(index, {"size": 1, "_source": ["@timestamp"], "sort": [{"@timestamp": "desc"}],
                                      "query": {"bool": {"filter": mine, "must_not": exclude}}})["hits"]["hits"]
        if not latest:
            return {"node": node, "side": "target" if side == TARGET else "actor", "window": None,
                    "total_pairs": 0, "shown": 0, "limit": limit, "total_accesses": 0, "without_actor": 0,
                    "summary": {"permitted": 0, "not_permitted": 0, "unused": 0},
                    "nodes": [], "edges": [], "unused": [], "denied": denied_of(facts, index, mine, attempts, None, window, limit)}
        end = instant(latest[0]["_source"]["@timestamp"])
    start, end_text = iso(end - WINDOWS[window]), iso(end)
    filters = [*mine, {"range": {"@timestamp": {"gte": start, "lte": end_text}}}]

    counted = facts.search(index, {"size": 0, "track_total_hits": True,
                                   "query": {"bool": {"filter": filters, "must_not": exclude}},
                                   "aggs": {"without_actor": {"missing": {"field": ACTOR}}}})
    total_accesses = counted["hits"]["total"]["value"]
    without_actor = counted["aggregations"]["without_actor"]["doc_count"]
    pairs = sorted(pairs_of(facts, index, filters, exclude), key=lambda p: (p["last"] or "", p["from"]), reverse=True)
    denied = denied_of(facts, index, mine, attempts, (start, end_text), window, limit)
    shown = pairs[:limit]

    # The permission side: ACCESSES edges of the entity in force at the end of the window.
    pattern = "(i:Entity)-[r:ACCESSES]->(n:Entity {id: $id})" if side == TARGET else "(n:Entity {id: $id})-[r:ACCESSES]->(i:Entity)"
    rows = graph.cypher(
        f"MATCH {pattern} WHERE {visible()} AND r.since <= $end AND (r.until IS NULL OR r.until > $end) "
        "RETURN startNode(r).id AS from, endNode(r).id AS to, properties(r) AS edge",
        id=id, end=end_text, proposal=proposal)
    permissions = {(r["from"], r["to"]): r["edge"] for r in rows}

    edges = []
    for p in shown:
        edge = permissions.get((p["from"], p["to"]))
        edges.append({"relationship": "ACCESSED", "observed": True, **p,
                      "permission": "permitted" if edge else "not_permitted",
                      "level": edge.get("level") if edge else None,
                      "permission_since": edge.get("since") if edge else None,
                      "permission_until": edge.get("until") if edge else None})
    used = {(p["from"], p["to"]) for p in pairs}
    unused = [{"relationship": "ACCESSES", "from": f, "to": t, "unused": True, "level": e.get("level"),
               "since": e.get("since"), "until": e.get("until"), "source": e.get("source")}
              for (f, t), e in sorted(permissions.items()) if (f, t) not in used]

    ids = sorted({x for e in [*edges, *unused] for x in (e["from"], e["to"])})
    known = {r["n"]["id"]: node_view(r["n"]) for r in graph.cypher("MATCH (n:Entity) WHERE n.id IN $ids RETURN n", ids=ids)}
    nodes = [known.get(i) or {"id": i, "type": None, "name": i.rsplit("/", 1)[-1], "unknown": True} for i in ids]

    permitted = sum(1 for p in pairs if (p["from"], p["to"]) in permissions)
    return {"node": node, "side": "target" if side == TARGET else "actor",
            "window": {"start": start, "end": end_text, "size": window, "at_given": bool(at)},
            "total_pairs": len(pairs), "shown": len(edges), "limit": limit,
            "total_accesses": total_accesses, "without_actor": without_actor,
            "summary": {"permitted": permitted, "not_permitted": len(pairs) - permitted, "unused": len(unused)},
            "nodes": nodes, "edges": edges, "unused": unused, "denied": denied}
