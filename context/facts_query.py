"""A closed subset of the Elasticsearch query language, for the investigation agent (read only).

check(query, aggs) walks the query and the aggregations and refuses any key outside the lists
below, with its path (for example "query.bool.filter[0].script"), before anything reaches
Elasticsearch. Scripts, joins, expensive queries and other indices (the audit, the raw sources)
are out by construction: only what is listed passes.
"""

MAX_SIZE = 50
MAX_BUCKETS = 50

# query clause -> what its body may hold
LEAF = {
    "term": "field_map", "terms": "field_map", "match": "field_map", "range": "range",
    "exists": {"field"}, "ids": {"values"}, "match_all": set(),
}
BOOL_KEYS = {"must", "filter", "should", "must_not", "minimum_should_match"}
RANGE_KEYS = {"gt", "gte", "lt", "lte", "format"}
MATCH_KEYS = {"query", "operator"}
TERM_KEYS = {"value"}
AGGS = {
    "terms": {"field", "size", "missing", "order", "min_doc_count"},
    "date_histogram": {"field", "calendar_interval", "min_doc_count", "format"},
    "cardinality": {"field"}, "value_count": {"field"}, "min": {"field"}, "max": {"field"},
    "missing": {"field"},  # documents without the field (e.g. findings without a business unit)
}


class QueryRefused(ValueError):
    """The query uses something outside the allowed subset; nothing was sent."""


def refuse(path, message):
    raise QueryRefused(f"{path}: {message}")


def check_query(node, path="query"):
    if not isinstance(node, dict) or len(node) != 1:
        refuse(path, "a query clause is an object with exactly one key")
    (kind, body), = node.items()
    here = f"{path}.{kind}"
    if kind == "bool":
        if not isinstance(body, dict):
            refuse(here, "must be an object")
        for key, value in body.items():
            if key not in BOOL_KEYS:
                refuse(f"{here}.{key}", f"not allowed; allowed: {', '.join(sorted(BOOL_KEYS))}")
            if key == "minimum_should_match":
                if not isinstance(value, (int, str)):
                    refuse(f"{here}.{key}", "must be a number or a text")
                continue
            for i, clause in enumerate(value if isinstance(value, list) else [value]):
                check_query(clause, f"{here}.{key}[{i}]")
        return
    if kind not in LEAF:
        refuse(here, f"query not allowed; allowed: bool, {', '.join(sorted(LEAF))}")
    rule = LEAF[kind]
    if not isinstance(body, dict):
        refuse(here, "must be an object")
    if rule in ("field_map", "range"):
        if len(body) != 1:
            refuse(here, "names exactly one field")
        (field, value), = body.items()
        check_field(field, f"{here}")
        if kind == "terms":
            if not isinstance(value, list) or len(value) > 500:
                refuse(f"{here}.{field}", "must be a list of at most 500 values")
        elif isinstance(value, dict):
            allowed = RANGE_KEYS if kind == "range" else MATCH_KEYS if kind == "match" else TERM_KEYS
            extra = sorted(set(value) - allowed)
            if extra:
                refuse(f"{here}.{field}.{extra[0]}", f"not allowed; allowed: {', '.join(sorted(allowed))}")
        elif kind == "range":
            refuse(f"{here}.{field}", "a range is an object with gt, gte, lt or lte")
        return
    extra = sorted(set(body) - rule)
    if extra:
        refuse(f"{here}.{extra[0]}", "not allowed")
    if kind == "ids" and (not isinstance(body.get("values"), list) or len(body["values"]) > 500):
        refuse(f"{here}.values", "must be a list of at most 500 IDs")


def check_field(field, path):
    if not isinstance(field, str) or not field or field.startswith("_") or len(field) > 200:
        refuse(path, f"field {field!r} is not allowed")


def check_aggs(aggs, path="aggs", depth=0):
    if not isinstance(aggs, dict) or not aggs:
        refuse(path, "must be an object of named aggregations")
    if depth > 2:
        refuse(path, "at most 3 levels of aggregations")
    for name, spec in aggs.items():
        here = f"{path}.{name}"
        if not isinstance(spec, dict):
            refuse(here, "must be an object")
        kinds = [k for k in spec if k != "aggs"]
        if len(kinds) != 1 or kinds[0] not in AGGS:
            refuse(here, f"one aggregation of: {', '.join(sorted(AGGS))}")
        kind = kinds[0]
        body = spec[kind]
        if not isinstance(body, dict):
            refuse(f"{here}.{kind}", "must be an object")
        extra = sorted(set(body) - AGGS[kind])
        if extra:
            refuse(f"{here}.{kind}.{extra[0]}", f"not allowed; allowed: {', '.join(sorted(AGGS[kind]))}")
        check_field(body.get("field"), f"{here}.{kind}.field")
        if kind == "terms":
            size = body.get("size", 10)
            if not isinstance(size, int) or not 1 <= size <= MAX_BUCKETS:
                refuse(f"{here}.terms.size", f"from 1 to {MAX_BUCKETS}")
            order = body.get("order")
            if order is not None and not (isinstance(order, dict) and len(order) == 1
                                          and set(order) <= {"_count", "_key"}
                                          and set(order.values()) <= {"asc", "desc"}):
                refuse(f"{here}.terms.order", "only {_count|_key: asc|desc}")
        if "aggs" in spec:
            check_aggs(spec["aggs"], f"{here}.aggs", depth + 1)


def check(query=None, aggs=None, size=10):
    if not isinstance(size, int) or not 0 <= size <= MAX_SIZE:
        refuse("size", f"from 0 to {MAX_SIZE}")
    if query is not None:
        check_query(query)
    if aggs is not None:
        check_aggs(aggs)


def buckets_view(aggregations):
    """The aggregation results, with "other" (the documents outside the returned buckets) for terms."""
    out = {}
    for name, value in (aggregations or {}).items():
        if not isinstance(value, dict):
            continue
        if "buckets" in value:
            out[name] = {"buckets": [{"key": b.get("key_as_string", b.get("key")), "count": b.get("doc_count"),
                                      **buckets_view({k: v for k, v in b.items() if isinstance(v, dict)})}
                                     for b in value["buckets"]]}
            if "sum_other_doc_count" in value:
                out[name]["other"] = value["sum_other_doc_count"]
        elif "doc_count" in value and "value" not in value:
            out[name] = {"count": value["doc_count"]}
        elif "value" in value:
            out[name] = {"value": value.get("value_as_string", value["value"])}
    return out


# --- fields checked against the index mapping (openspec/changes/ontology-grounded-agents) ---------------
AGGREGATABLE = {"keyword", "long", "integer", "short", "byte", "double", "float", "half_float", "scaled_float",
                "date", "boolean", "ip", "unsigned_long"}


def mapping_fields(mapping):
    """{field path: type} of an index mapping (GET <index>/_mapping), with multi-fields as path.sub."""
    out = {}

    def walk(properties, prefix=""):
        for name, spec in (properties or {}).items():
            path = f"{prefix}{name}"
            if "properties" in spec:
                walk(spec["properties"], path + ".")
                continue
            out[path] = spec.get("type", "object")
            for sub, sub_spec in (spec.get("fields") or {}).items():
                out[f"{path}.{sub}"] = sub_spec.get("type", "object")

    for index in mapping.values():
        walk(index.get("mappings", {}).get("properties"))
    return out


def fields_in(query=None, aggs=None):
    """[(field, use)] the query and the aggregations name; use is "term", "match", "range", "exists" or "agg"."""
    out = []

    def query_walk(node):
        if not isinstance(node, dict):
            return
        for kind, body in node.items():
            if kind == "bool":
                for key, value in body.items():
                    if key != "minimum_should_match":
                        for clause in value if isinstance(value, list) else [value]:
                            query_walk(clause)
            elif kind in ("term", "terms", "match", "range") and isinstance(body, dict):
                out.extend((field, kind if kind != "terms" else "term") for field in body)
            elif kind == "exists" and isinstance(body, dict):
                out.append((body.get("field"), "exists"))

    def aggs_walk(node):
        for spec in (node or {}).values():
            for kind, body in spec.items():
                if kind == "aggs":
                    aggs_walk(body)
                elif isinstance(body, dict) and body.get("field"):
                    out.append((body["field"], "agg"))

    query_walk(query)
    aggs_walk(aggs)
    return out


def check_fields(query, aggs, fields):
    """Reasons to refuse: a field the index does not have, or a text field where a keyword is needed."""
    import difflib
    problems = []
    for field, use in fields_in(query, aggs):
        kind = fields.get(field)
        if kind is None:
            close = difflib.get_close_matches(field, sorted(fields), n=1)
            problems.append(f"field {field} is not in the index" + (f"; did you mean {close[0]}?" if close else ""))
        elif use in ("agg", "term") and kind not in AGGREGATABLE:
            sub = next((f for f in (f"{field}.keyword",) if fields.get(f) in AGGREGATABLE), None)
            how = "an aggregation" if use == "agg" else "term or terms"
            problems.append(f"field {field} is {kind}: it cannot be used in {how}"
                            + (f"; use {sub}" if sub else "; use match to filter it"))
    return problems
