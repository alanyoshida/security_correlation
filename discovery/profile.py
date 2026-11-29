"""Profile of the fields of a raw index, read from Elasticsearch through mapping and aggregations."""
import re
from collections import Counter

SHAPES = [
    ("arn_aws", re.compile(r"^arn:aws:", re.I)),
    ("recurso_gcp", re.compile(r"^//[\w.-]+\.googleapis\.com/", re.I)),
    ("id_instancia_aws", re.compile(r"^i-[0-9a-f]{8,}$")),
    ("digest", re.compile(r"sha256:[0-9a-f]{64}$")),
    ("ipv4", re.compile(r"^(\d{1,3}\.){3}\d{1,3}$")),
    ("email", re.compile(r"^[^@\s]+@[^@\s]+\.[a-z]+$", re.I)),
    ("url_git", re.compile(r"^(git@|https?://)[^/]+[:/][\w.-]+/[\w.-]+")),
    ("caminho_de_repo", re.compile(r"^[\w.-]+/[\w.-]+$")),
    ("numero", re.compile(r"^\d+$")),
]

ACCEPTED_TYPES = {"keyword", "long", "integer", "short"}
IGNORED_PREFIXES = ("carga.",)  # load metadata, not from the source


def shape(value):
    for name, pattern in SHAPES:
        if pattern.search(value):
            return name
    return "texto"


def fields(facts, index):
    """[(field, aggregatable field, type)] of the leaf fields that may identify something, and the date fields."""
    mapping = facts.call("GET", f"{index}/_mapping")
    props = next(iter(mapping.values()))["mappings"].get("properties", {})
    out, dates = [], []

    def walk(prefix, ps):
        for name, spec in sorted(ps.items()):
            path = f"{prefix}{name}"
            if "properties" in spec:
                walk(f"{path}.", spec["properties"])
                continue
            if path.startswith(IGNORED_PREFIXES):
                continue
            type_ = spec.get("type")
            if type_ == "date":
                dates.append(path)
            elif type_ in ACCEPTED_TYPES:
                out.append((path, path, type_))
            elif type_ == "text" and "keyword" in (spec.get("fields") or {}):
                out.append((path, f"{path}.keyword", "text"))

    walk("", props)
    return out, dates


def distinct_values(facts, index, aggregatable_field, maximum):
    values, after = [], None
    while len(values) < maximum:
        comp = {"size": min(1000, maximum - len(values)), "sources": [{"v": {"terms": {"field": aggregatable_field}}}]}
        if after:
            comp["after"] = after
        resp = facts.call("POST", f"{index}/_search", {"size": 0, "aggs": {"c": {"composite": comp}}})
        buckets = resp["aggregations"]["c"]["buckets"]
        values += [str(b["key"]["v"]) for b in buckets]
        after = resp["aggregations"]["c"].get("after_key")
        if not after or not buckets:
            break
    return sorted(values)


def profile_index(facts, index, thresholds):
    """{field: profile} of every candidate field of the index. Deterministic for the same data."""
    candidates, dates = fields(facts, index)
    total = facts.call("GET", f"{index}/_count")["count"]
    profiles = {}
    for field, aggregatable, type_ in candidates:
        resp = facts.call("POST", f"{index}/_search", {"size": 0, "aggs": {
            "presentes": {"value_count": {"field": aggregatable}}}})
        present = resp["aggregations"]["presentes"]["value"]
        values = distinct_values(facts, index, aggregatable, thresholds["max_distintos"])
        shapes = Counter(shape(v) for v in values)
        main_shape, how_many = (shapes.most_common(1)[0] if shapes else ("vazio", 0))
        profiles[field] = {
            "campo": field,
            "tipo_es": type_,
            "documentos": total,
            "presentes": present,
            "ausencia": round(1 - present / total, 3) if total else 1.0,
            "distintos": len(values),
            "forma": main_shape,
            "parcela_da_forma": round(how_many / len(values), 3) if values else 0.0,
            "amostra": values[: thresholds["amostras"]],
            "valores": values,
        }
    return profiles, dates
