"""Free Cypher, read only, shared by the Cypher screen of the portal and the investigation agent.

Two barriers: the query runs in a READ session (the database refuses writes), and before that
screen_query refuses what a read session would still allow (LOAD CSV reads files and URLs,
admin commands, procedures outside a short list). Every query has a time limit; a result cut at
the row limit is counted again (count_rows) so that the caller can say "N of M".
"""
import re

from context.search_index import SEARCH_PROPS

ALLOWED_PROCEDURES = {"db.labels", "db.relationshipTypes", "db.schema.visualization"}
BLOCKED = re.compile(r"(?<![\w.`$])(LOAD\s+CSV|SHOW|USE|TERMINATE|ALTER|GRANT|DENY|REVOKE|START|STOP)\b",
                     re.IGNORECASE)
CALL = re.compile(r"(?<![\w.`$])CALL\s+(?!\{|\()([A-Za-z_][\w.]*)", re.IGNORECASE)
STRINGS_AND_COMMENTS = re.compile(r"'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"|`[^`]*`|//[^\n]*|/\*.*?\*/", re.DOTALL)
TIMEOUT_SECONDS = 10
MAX_ROWS = 1000

EDGE_FIELDS = ("source", "since", "until", "rule", "proposal", "load_state", "origin_level", "level", "pod",
               "ontology_version", "port", "protocol", "opened_by")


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
        props = {k: v for k, v in dict(value).items() if k not in SEARCH_PROPS}  # entity-search-index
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


def run_read_only(driver, query, max_rows=MAX_ROWS):
    import neo4j

    @neo4j.unit_of_work(timeout=TIMEOUT_SECONDS)
    def work(tx):
        result = tx.run(query)
        records = result.fetch(max_rows + 1)
        return list(result.keys()), records

    with driver.session(default_access_mode=neo4j.READ_ACCESS) as session:
        return session.execute_read(work)


def count_rows(driver, query, shown):
    """{"total": n} of a read query that passed the row limit, counted within the same time limit;
    {"total_at_least": shown + 1} when the count does not fit (or the query cannot be wrapped)."""
    import neo4j
    from neo4j.exceptions import Neo4jError

    @neo4j.unit_of_work(timeout=TIMEOUT_SECONDS)
    def work(tx):
        return tx.run(f"CALL {{ {query.strip().rstrip(';')} }} RETURN count(*) AS total").single()["total"]

    try:
        with driver.session(default_access_mode=neo4j.READ_ACCESS) as session:
            return {"total": session.execute_read(work)}
    except Neo4jError:
        return {"total_at_least": shown + 1}


# --- checked against the ontology (openspec/changes/ontology-grounded-agents) -------------------------
MAP_LITERALS = re.compile(r"\{[^{}]*\}")
NODE_LABELS = re.compile(r"\(\s*[A-Za-z_]\w*\s*((?::\s*`?[A-Za-z_]\w*`?\s*)+)|\(\s*((?::\s*`?[A-Za-z_]\w*`?\s*)+)")
WHERE_LABELS = re.compile(r"\b[A-Za-z_]\w*((?::`?[A-Z]\w*`?)+)")
REL_TYPES = re.compile(r"\[\s*[A-Za-z_]?\w*\s*:\s*([^\]\*{]+)")


def names_in(query):
    """(labels, relationship types) a Cypher query names, outside texts, comments and map literals."""
    code = STRINGS_AND_COMMENTS.sub(" ", query)
    while MAP_LITERALS.search(code):
        code = MAP_LITERALS.sub(" ", code)
    labels = set()
    for m in NODE_LABELS.finditer(code):
        labels.update(x.strip("` ") for x in (m.group(1) or m.group(2)).split(":") if x.strip("` "))
    for m in WHERE_LABELS.finditer(re.sub(r"\[[^\]]*\]", " ", code)):  # relationship brackets hold types, not labels
        labels.update(x.strip("` ") for x in m.group(1).split(":") if x.strip("` "))
    rels = set()
    for m in REL_TYPES.finditer(code):
        rels.update(x.strip("` :!") for x in re.split(r"[|&]", m.group(1)) if x.strip("` :!"))
    return labels, rels


def check_names(query, types, relationships):
    """Reasons to refuse the query because it names a label or a relationship the ontology does not have."""
    from context.ontology_guide import closest
    labels, rels = names_in(query)
    problems = []
    for kind, wrong, known in (("label", labels - set(types), types), ("relationship", rels - set(relationships), relationships)):
        for name in sorted(wrong):
            close = closest(name, known)
            problems.append(f"{kind} {name} is not in the ontology" + (f"; did you mean {close}?" if close else ""))
    return problems
