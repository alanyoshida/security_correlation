"""Runs the discovery over every raw-* index and writes the proposals.

Reads from Elasticsearch and Neo4j; writes nothing to the stores. Writes only
in proposals/ (and the report in proposals/report.yaml).
"""
import time
import tracemalloc

from context import adapt
from context.adapt import EntityIndex
from context.load import COLLECTOR_ONLY_SOURCES, bu_and_owner_from_graph, raw_index, read_index
from discovery import mappings, profile, proposals, relationships
from discovery.workspace import Workspace, thresholds as read_thresholds, write_yaml
from ontology import validate


def raw_sources(facts):
    try:
        return sorted(s for s in (i.removeprefix("raw-") for i in facts.call("GET", "raw-*/_mapping"))
                      if s not in COLLECTOR_ONLY_SOURCES)  # they only feed a collector
    except Exception:  # no raw index
        return []


def mapping_impact(p, adapter, docs, index, model, graph):
    """How many facts gain a target, how many open findings gain a business unit and how many values resolve."""
    impact = {}
    _, ads = proposals.apply_diff(model, {p["source"]: adapter} if adapter else {}, p)
    new = ads[p["source"]]
    impact["resolved_values"] = round(p["evidence"]["unique_rate"] * p["evidence"]["distinct"])
    if not (adapter or {}).get("fact") or not p["diff"]["adapter"]["becomes_fact_target"]:
        return {**impact, "facts_gaining_target": 0, "findings_gaining_business_unit": 0}
    before = adapt.apply(adapter, docs, index, model.version)[0]
    after = adapt.apply(new, docs, index, model.version)[0]
    gained = [d for a, d in zip(before, after) if not a["context"].get("target") and d["context"].get("target")]
    with_bu = bu_and_owner_from_graph(graph, {d["context"]["target"]["id"] for d in gained})
    open_ = [d for d in gained if d["context"].get("state") == "open"
             and "business_unit" in with_bu.get(d["context"]["target"]["id"], {})]
    return {**impact, "facts_gaining_target": len(gained), "findings_gaining_business_unit": len(open_)}


def discover(workspace=None, graph=None, facts=None, write=True):
    """Returns (report, proposals). With write=True, updates the files in proposals/."""
    from context.stores import Facts, Graph
    workspace = workspace or Workspace()
    graph, facts = graph or Graph(), facts or Facts()
    start = time.perf_counter()
    tracemalloc.start()
    model = validate.load_model(workspace.ontology)
    adapters = validate.load_adapters(workspace.ontology)
    thresholds = read_thresholds()
    index = EntityIndex.from_graph(graph, model)
    usage = relationships.relationship_usage(graph)

    report, generated = {"sources": {}}, []
    for source in raw_sources(facts):
        ad = adapters.get(source)
        profiles, dates = profile.profile_index(facts, raw_index(source), thresholds)
        already = {e["field"] for e in ((ad or {}).get("entities") or {}).values() if e.get("field")}
        fields, maps = [], []
        for field, pf in profiles.items():
            r = mappings.classify(pf, index, model, thresholds, already)
            row = {"field": field, "class": r["class"], "distinct": pf["distinct"], "shape": pf["shape"]}
            if r.get("measure"):
                row.update({"type": r["measure"]["type"], "rate": r["measure"]["rate"],
                            "unique_rate": r["measure"]["unique_rate"]})
            for k in ("types", "reason"):
                if r.get(k):
                    row[k] = r[k]
            fields.append(row)
            if r["class"] == mappings.PROPOSAL:
                maps.append(proposals.from_mapping(source, ad, r, model, thresholds))
        docs = read_index(facts, raw_index(source))
        for p in maps:
            p["impact"] = mapping_impact(p, ad, docs, index, model, graph)
        if relationships.is_event_log(ad):
            # A log of events (a fact with an actor, such as a data access): the pair actor-target is the content
            # of each fact, not structure, so it never becomes a relationship of the graph (data-access-logs).
            cands, discarded = [], [{"source": source, "pair": [], "reason": "event_log", "support": len(docs)}]
        else:
            cands, discarded = relationships.candidates(source, ad, maps, docs, index, model, thresholds, usage)
        rels = []
        for c in cands:
            over = relationships.overlap(graph, c["existing_relationship"], c["pairs"]) if c["existing_relationship"] \
                else {"existing": 0, "sources": []}
            rels.append(proposals.from_relationship(c, dates, model, thresholds, over))
        report["sources"][source] = {
            "adapter": bool(ad), "fields": fields,
            "pairs": [{"from": c["from"]["field"], "to": c["to"]["field"], "support": c["support"],
                       "existing_relationship": c["existing_relationship"]} for c in cands],
            "discarded_pairs": discarded,
        }
        generated += maps + rels

    by_id = {p["id"]: p for p in generated}
    for p in generated:
        errors = proposals.validate_diff(model, adapters, p, by_id)
        if errors:
            p["state"], p["errors"] = "invalid", errors
        p["signature"] = proposals.signature(p)
    generated.sort(key=proposals.sort_key)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    report["measures"] = {"seconds": round(time.perf_counter() - start, 2), "peak_memory_mb": round(peak / 2**20, 1)}
    if write:
        generated = write_proposals(workspace, generated)
        write_yaml(workspace.proposals / "report.yaml",
                   {k: v for k, v in report.items() if k != "measures"})
    report["proposals"] = [p["id"] for p in generated]
    return report, generated


def write_proposals(workspace, generated):
    """Writes the new proposals, keeps judgments and trials of the pending ones and respects the decisions.

    An approved proposal does not come back. A rejected one only comes back if the evidence signature changes.
    Pending proposals that the discovery did not generate again are removed, unless they are under trial
    or are manual edits (kind edit, made in the portal editor).
    Raises ValueError, writing nothing, if a proposal does not follow the proposal grammar.
    """
    for p in generated:
        errors = proposals.shape_errors(p)
        if errors:
            raise ValueError(f"proposal {p.get('id')} does not follow the proposal grammar: {errors}")
    kept = []
    seen = set()
    for p in generated:
        state, _ = workspace.locate(p["id"])
        if state == "approved":
            continue
        if state == "rejected" and workspace.read(p["id"]).get("signature") == p["signature"]:
            continue
        if state in ("pending", "invalid"):
            previous = workspace.read(p["id"])
            p["judgments"] = previous.get("judgments") or []
            p["trial"] = previous.get("trial")
        for other in ("pending", "invalid"):
            path = workspace.proposals / other / f"{p['id']}.yaml"
            if path.exists():
                path.unlink()
        destination = "invalid" if p["state"] == "invalid" else "pending"
        write_yaml(workspace.folder(destination) / f"{p['id']}.yaml", p)
        seen.add(p["id"])
        kept.append(p)
    for state in ("pending", "invalid"):
        for path in sorted((workspace.proposals / state).glob("*.yaml")) if (workspace.proposals / state).exists() else []:
            previous = workspace.read(path.stem)
            if previous.get("kind") == "edit":
                continue  # a manual edit is not discovery's to remove
            if path.stem not in seen and not (previous.get("trial") or {}).get("active"):
                path.unlink()
    return kept
