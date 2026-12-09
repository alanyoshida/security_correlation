"""The agent's three core tools.

  resolve_observable  turns the value of an alert into graph entities
  traverse            runs an investigation pattern on the graph and returns IDs
  search_facts        searches Elasticsearch for the facts linked to those IDs

None of them knows a specific scenario: what to traverse and what to search
comes from the pattern in ontology/patterns/.
"""
from ontology import validate

VALID_AT = "r.since <= $at AND (r.until IS NULL OR r.until > $at)"


def visible(var="r"):
    """Single filter for data under trial: an edge marked in_trial only shows up for its proposal."""
    return f"({var}.load_state IS NULL OR {var}.proposal = $proposal)"


def valid(var="r", window=False):
    """Edge in force at $at. With window, an edge seen in the window that ends at $at also counts:
    since at or before $at and until after $window_start (hops with observed_within)."""
    condition = WINDOW if window else VALID_AT
    return condition.replace("r.", f"{var}.") + f" AND {visible(var)}"


WINDOW = "r.since <= $at AND (r.until IS NULL OR r.until > $window_start)"


def window_start(at, observed_within):
    """Start of the observation window of a hop, in the format of since/until (UTC, ending in Z)."""
    from datetime import datetime, timezone
    instant = datetime.fromisoformat(at.replace("Z", "+00:00"))
    if instant.tzinfo is None:
        instant = instant.replace(tzinfo=timezone.utc)
    start = instant.astimezone(timezone.utc) - validate.duration(observed_within)
    return start.strftime("%Y-%m-%dT%H:%M:%SZ")
SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}


def resolve_observable(graph, type_, value, at=None, scope=None, network=None, proposal=None):
    """Resolves an observable by exact ID (first step of the correlation ladder).

    For NetworkAddress returns the resources that had the IP at the given time,
    each with the address (network/value) it was found through. There may be
    more than one: private IPs repeat across networks. "scope" (name or id of
    the account or project) and "network" narrow the search. For the other
    types returns the entity itself.
    """
    if type_ != "NetworkAddress":
        # Exact ID first; when nothing has that ID, the entities of that type with exactly that name
        # (a name can repeat, e.g. the same deployment in prod and dev: then they all come back).
        found = []
        for method, where in (("exact_id", "n.id = $value"), ("exact_name", "n.name = $value")):
            found = graph.cypher(
                f"MATCH (n:Entity:`{type_}`) WHERE {where} "
                "OPTIONAL MATCH (n)-[:LOCATED_IN]->(sc:Entity:Scope) "
                "WITH n, sc WHERE $scope IS NULL OR sc.name = $scope OR sc.id = $scope "
                "RETURN n, sc ORDER BY n.id", value=value, scope=scope)
            if found:
                break
        return [{k: v for k, v in {"id": l["n"]["id"], "type": l["n"]["type"], "name": l["n"].get("name"),
                                   "scope": (l["sc"] or {}).get("name"), "cloud": l["n"].get("cloud_provider"),
                                   "method": method}.items() if v is not None or k in ("id", "type", "method")}
                for l in found]
    if not at:
        raise ValueError("a network address can only be resolved with a time")
    rows = graph.cypher(
        "MATCH (res:Entity:Resource)-[r:HAS_ADDRESS]->(a:Entity:NetworkAddress {value: $value}) "
        f"WHERE {valid()} AND ($network IS NULL OR a.network = $network) "
        "OPTIONAL MATCH (res)-[:LOCATED_IN]->(sc:Entity:Scope) "
        "WITH res, r, a, sc WHERE $scope IS NULL OR sc.name = $scope OR sc.id = $scope "
        "RETURN res, properties(r) AS link, a.id AS address, a.network AS network, sc ORDER BY res.id",
        value=value, at=at, scope=scope, network=network, proposal=proposal)
    return [{
        "id": l["res"]["id"], "type": l["res"]["type"], "name": l["res"].get("name"),
        "scope": (l["sc"] or {}).get("name"), "cloud": l["res"].get("cloud_provider"),
        "address": l["address"], "network": l["network"], "link": l["link"], "method": "exact_id",
    } for l in rows]


def traverse(graph, pattern, start, at, pin=None, proposal=None):
    """Runs the hops of a pattern from the entities in "start".

    at:       only the relationships in force at that instant count; in a hop with observed_within,
              also those seen in the window that ends at that instant.
    pin:      {hop id: [ids]} restricts the result of a hop, for when the
              caller has already disambiguated (for example, the resource that owns an IP).
    proposal: ID of a proposal under trial whose edges must be visible.
              Without it, edges under trial are ignored.

    Returns {hop id: [{"from", "node", "edge", "depth"}]}.
    """
    pin = pin or {}
    arrival = {"start": list(start)}
    result = {}
    for hop in pattern["hops"]:
        origins = []
        for origin in validate.as_list(hop["starts_from"]):
            origins += arrival[origin]
        origins = sorted(set(origins))
        departure, destination = validate.sides(hop)
        inverse = hop.get("direction", "forward") == "reverse"
        up_to = int(hop.get("max_depth", 1))
        rel = f"`{hop['relationship']}`"
        # Without a time there is no window, as with the filter of edges in force.
        window = window_start(at, hop["observed_within"]) if hop.get("observed_within") and at else None
        if up_to > 1:
            arrow = f"<-[rs:{rel}*1..{up_to}]-" if inverse else f"-[rs:{rel}*1..{up_to}]->"
            condition = f"all(r IN rs WHERE {valid(window=bool(window))})"
            returned = "properties(last(rs)) AS edge, size(rs) AS depth"
        else:
            arrow = f"<-[r:{rel}]-" if inverse else f"-[r:{rel}]->"
            condition = valid(window=bool(window))
            returned = "properties(r) AS edge, 1 AS depth"
        rows = graph.cypher(
            f"MATCH (a:Entity:`{departure}`){arrow}(b:Entity:`{destination}`) "
            f"WHERE a.id IN $origins AND {condition} "
            f"RETURN DISTINCT a.id AS from, b AS node, {returned} ORDER BY depth, b.id",
            origins=origins, at=at, proposal=proposal, window_start=window) if origins else []
        if hop["id"] in pin:
            rows = [l for l in rows if l["node"]["id"] in pin[hop["id"]]]
        result[hop["id"]] = rows
        arrival[hop["id"]] = sorted({l["node"]["id"] for l in rows})
    # A fact group can be about the starting entities themselves (target: start), as in a pattern that
    # starts from a resource. Only then are they read, so the other patterns cost no extra query.
    if any(f["target"] == "start" for f in pattern.get("facts") or []):
        result["start"] = [{"from": None, "node": l["node"], "edge": None, "depth": 0} for l in graph.cypher(
            f"MATCH (n:Entity:`{pattern['start_type']}`) WHERE n.id IN $ids RETURN n AS node ORDER BY n.id",
            ids=sorted(set(start)))]
    return result


def trial_filter(facts, index, proposal):
    """Elasticsearch filters for data under trial: without a proposal, none; with one, only its
    own, and the originals it replaces are left out."""
    no_trial = {"bool": {"must_not": {"exists": {"field": "context.load_state"}}}}
    if not proposal:
        return [no_trial], []
    resp = facts.search(index, {"size": 10000, "_source": ["context.original"],
                                "query": {"term": {"context.proposal": proposal}}})
    replaced = sorted({h["_source"]["context"]["original"] for h in resp["hits"]["hits"]
                       if h["_source"].get("context", {}).get("original")})
    its_own = {"term": {"context.proposal": proposal}}
    filters = [{"bool": {"should": [no_trial, its_own], "minimum_should_match": 1}}]
    exclude = [{"bool": {"must": [no_trial, {"ids": {"values": replaced}}]}}] if replaced else []
    return filters, exclude


# Findings are sorted by severity in Elasticsearch itself, so the limit keeps the most severe ones
# (and, among equals, the most recent), not the most recent ones of any severity.
SEVERITY_SORT = {"_script": {"type": "number", "order": "asc", "script": {
    "lang": "painless",
    "params": {"order": SEVERITY_ORDER},
    "source": "def v = doc['vulnerability.severity']; "
              "return v.size() == 0 ? 9 : params.order.getOrDefault(v.value, 9);"}}}


def search_facts(facts, model, pattern, traversal, only_open=True, limit=200, proposal=None, at=None):
    """Searches the facts linked to the IDs found in the traversal.

    Elasticsearch only receives filters by ID: the correlation already happened in the graph. The
    relationship of each fact group says which document field holds the ID (the target, or the actor
    of a data access). A group with `within` and an investigation time `at` only takes the facts whose
    @timestamp falls in the window that ends at `at`.
    Facts under trial only show up with the ID of their proposal.
    Returns {fact id: [documents]}, findings sorted by severity, then most recent first.
    """
    return search_facts_with_totals(facts, model, pattern, traversal, only_open, limit, proposal, at)[0]


def fact_window(fact, at):
    """(start, end) of the time window of a fact group, or None when it has no window or no time."""
    if not fact.get("within") or not at:
        return None
    end = window_start(at, "PT0M")
    return window_start(at, fact["within"]), end


def search_facts_with_totals(facts, model, pattern, traversal, only_open=True, limit=200, proposal=None, at=None):
    """Like search_facts, plus {fact id: real number of matching documents}, beyond the limit."""
    result, totals = {}, {}
    for fact in pattern.get("facts") or []:
        ids = sorted({l["node"]["id"] for l in traversal.get(fact["target"], [])})
        if not ids:
            result[fact["id"]], totals[fact["id"]] = [], 0
            continue
        root = model.root(fact["from"])
        subtypes = model.descendants(fact["from"])
        index = model.index_of(root)
        trial, exclude = trial_filter(facts, index, proposal)
        relationship = model.relationships.get(fact["relationship"])
        field = relationship.field if relationship else "context.target.id"
        filters = [{"terms": {field: ids}}, {"terms": {"context.type": subtypes}}, *trial]
        window = fact_window(fact, at)
        if window:
            filters.append({"range": {"@timestamp": {"gte": window[0], "lte": window[1]}}})
        if only_open and root == "Finding":
            filters.append({"term": {"context.state": "open"}})
        sort = [{"@timestamp": "desc"}, {"context.id": "asc"}]
        if root == "Finding":
            sort.insert(0, SEVERITY_SORT)
        response = facts.search(index, {
            "size": limit, "track_total_hits": True,
            "query": {"bool": {"filter": filters, "must_not": exclude}}, "sort": sort,
        })
        result[fact["id"]] = [h["_source"] for h in response["hits"]["hits"]]
        totals[fact["id"]] = response["hits"]["total"]["value"]
    return result, totals
