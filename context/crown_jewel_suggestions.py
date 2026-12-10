"""Crown jewel suggestions: data stores that look like crown jewels and nobody declared
(openspec/specs/crown-jewel-suggestions).

For each Database or Bucket without a DESIGNATES edge in force, the signals of
crown_jewel_suggestions.yaml are checked, each with its evidence:

  classification   data_classification of the inventory in the configured classes
  business_risk    an open risk of the configured severities on the business unit of the resource or on it
  writers          at least min_writers identities with ACCESSES at level write
  observed_use     at least min_identities identities accessed it, or a denied attempt, in the window
  name             one of the configured words in the name, without accents and case

A store with no signal is not a candidate. Nothing here uses a language model, and nothing is written:
a suggestion becomes a proposal only when a person saves it in the editor (evidence.suggested_by).

  suggest(graph, facts, at=None, limit=None, only=None, proposal=None, ontology=None)
      -> {"total", "shown", "candidates"}

With a proposal under trial, its edges and facts count too, and a store declared by the ontology folder in
use (an edit under trial brings its own crown_jewels.yaml) is not a candidate.
"""
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

from context import tools as investigation

CONFIG_FILE = Path(__file__).resolve().parent / "crown_jewel_suggestions.yaml"
KINDS = ("classification", "business_risk", "writers", "observed_use", "name")


class ConfigError(ValueError):
    pass


def config(path=CONFIG_FILE):
    """The configuration, checked: a wrong key or type is an error with the key named."""
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    expected = {"classification": list, "risk_severities": list, "min_writers": int, "observed": dict,
                "name_words": list}
    for key, kind in expected.items():
        if not isinstance(data.get(key), kind) or isinstance(data.get(key), bool):
            raise ConfigError(f"{path.name}: {key} must be a {kind.__name__}")
    for key in ("window_days", "min_identities"):
        value = data["observed"].get(key)
        if not isinstance(value, int) or isinstance(value, bool) or value < 1:
            raise ConfigError(f"{path.name}: observed.{key} must be a positive integer")
    unknown = sorted(set(data) - set(expected))
    if unknown:
        raise ConfigError(f"{path.name}: unknown key {unknown[0]}")
    return data


def plain(text):
    """Lowercase, without accents."""
    return "".join(c for c in unicodedata.normalize("NFKD", text or "") if not unicodedata.combining(c)).lower()


def iso(moment):
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


IN_FORCE = "r.since <= $at AND (r.until IS NULL OR r.until > $at) AND (r.load_state IS NULL OR r.proposal = $proposal)"

STORES = f"""
MATCH (s:Entity) WHERE (s:Database OR s:Bucket) AND ($only IS NULL OR s.id = $only)
  AND NOT EXISTS {{ MATCH (:Entity)-[r:DESIGNATES]->(s) WHERE {IN_FORCE} }}
OPTIONAL MATCH (s)-[r:LOCATED_IN]->(scope:Entity) WHERE {IN_FORCE}
WITH s, head(collect(scope.name)) AS scope
OPTIONAL MATCH (s)-[r:BELONGS_TO]->(bu:Entity) WHERE {IN_FORCE}
WITH s, scope, collect(DISTINCT {{id: bu.id, name: bu.name}}) AS units
OPTIONAL MATCH (i:Entity)-[r:ACCESSES]->(s) WHERE {IN_FORCE} AND r.level = 'write'
RETURN s.id AS id, s.name AS name, s.type AS type, s.data_classification AS classification, scope,
       [u IN units WHERE u.id IS NOT NULL] AS units, collect(DISTINCT i.name) AS writers
"""


def risks_by_target(facts, severities, targets, proposal=None):
    """{target id: [{id, title, severity}]} of the open risks on the given targets."""
    if not targets:
        return {}
    trial, exclude = investigation.trial_filter(facts, "risks", proposal)
    body = {"size": 1000, "query": {"bool": {
        "filter": [{"terms": {"severity": severities}}, {"terms": {"context.target.id": sorted(targets)}}, *trial],
        "must_not": [{"terms": {"context.state": ["closed", "resolved"]}}, *exclude]}}}
    out = {}
    for hit in facts.search("risks", body)["hits"]["hits"]:
        doc = hit["_source"]
        ids = doc["context"]["target"]["id"]
        for target in ids if isinstance(ids, list) else [ids]:
            out.setdefault(target, []).append({"id": doc["context"]["id"], "title": doc.get("title"),
                                               "severity": doc.get("severity")})
    return out


def observed_by_target(facts, cfg, at, targets, proposal=None):
    """{target id: {"identities", "denied"}} of the data access facts in the window."""
    if not targets:
        return {}
    since = iso(at - timedelta(days=cfg["observed"]["window_days"]))
    trial, exclude = investigation.trial_filter(facts, "data_access", proposal)
    body = {"size": 0, "query": {"bool": {"filter": [
        {"terms": {"context.target.id": sorted(targets)}},
        {"range": {"@timestamp": {"gte": since, "lte": iso(at)}}}, *trial], "must_not": exclude}},
        "aggs": {"target": {"terms": {"field": "context.target.id", "size": len(targets)}, "aggs": {
            "done": {"filter": {"bool": {"must_not": [{"term": {"data_access.outcome": "failure"}}]}},
                     "aggs": {"identities": {"cardinality": {"field": "context.actor.id"}}}},
            "denied": {"filter": {"term": {"data_access.outcome": "failure"}}}}}}}
    try:
        buckets = facts.search("data_access", body)["aggregations"]["target"]["buckets"]
    except (KeyError, TypeError):
        return {}
    return {b["key"]: {"identities": b["done"]["identities"]["value"], "denied": b["denied"]["doc_count"],
                       "window_days": cfg["observed"]["window_days"]} for b in buckets}


def signals_of(row, cfg, risks, observed):
    out = []
    if row["classification"] in cfg["classification"]:
        out.append({"kind": "classification", "evidence": {"data_classification": row["classification"]}})
    found = [r for target in [row["id"], *(u["id"] for u in row["units"])] for r in risks.get(target, [])]
    if found:
        out.append({"kind": "business_risk", "evidence": {
            "business_units": sorted(u["name"] for u in row["units"]),
            "risks": sorted(found, key=lambda r: r["id"])}})
    if len(row["writers"]) >= cfg["min_writers"]:
        out.append({"kind": "writers", "evidence": {"identities": sorted(row["writers"])}})
    seen = observed.get(row["id"])
    if seen and (seen["identities"] >= cfg["observed"]["min_identities"] or seen["denied"]):
        out.append({"kind": "observed_use", "evidence": seen})
    words = [w for w in cfg["name_words"] if plain(w) in plain(row["name"])]
    if words:
        out.append({"kind": "name", "evidence": {"words": words}})
    return out


def suggest(graph, facts, at=None, limit=None, only=None, cfg=None, proposal=None, ontology=None):
    """The candidates, from more signals to fewer (then by name), cut at limit, with the total.

    only: the ID of one store, to check a single candidate (the editor saving a suggestion).
    proposal: a proposal under trial whose edges and facts count. ontology: the folder in use, whose
    crown_jewels.yaml also takes its stores out (an edit under trial).
    """
    cfg = cfg or config()
    at = at or datetime.now(timezone.utc)
    if isinstance(at, str):
        at = datetime.fromisoformat(at.replace("Z", "+00:00"))
    rows = graph.cypher(STORES, at=iso(at), only=only, proposal=proposal)
    if ontology:
        from context import crown_jewels as declarations
        declared = {t for targets in declarations.resolve(graph, declarations.read(ontology))[0].values()
                    for t in targets}
        rows = [r for r in rows if r["id"] not in declared]
    targets = {r["id"] for r in rows} | {u["id"] for r in rows for u in r["units"]}
    risks = risks_by_target(facts, cfg["risk_severities"], targets, proposal)
    observed = observed_by_target(facts, cfg, at, {r["id"] for r in rows}, proposal)
    candidates = []
    for row in rows:
        signals = signals_of(row, cfg, risks, observed)
        if signals:
            candidates.append({"id": row["id"], "name": row["name"], "type": row["type"], "scope": row["scope"],
                               "signals": signals})
    candidates.sort(key=lambda c: (-len(c["signals"]), c["name"] or "", c["id"]))
    shown = candidates if limit is None else candidates[:limit]
    return {"at": iso(at), "total": len(candidates), "shown": len(shown), "candidates": shown}


def draft(candidate):
    """The YAML of a crown jewel declaration for the candidate, to be completed by a person in the editor."""
    slug = "".join(c if c.isalnum() else "-" for c in plain(candidate["name"] or candidate["id"])).strip("-")
    return (f"  - id: {slug}\n"
            f"    name: {candidate['name']}\n"
            f"    reason: >\n      (por que este recurso é um pote de ouro)\n"
            f"    owner: (e-mail do time dono)\n"
            f"    impact: {{confidentiality: high, integrity: medium, availability: medium}}\n"
            f"    designates:\n      - {{id: \"{candidate['id']}\"}}\n")
