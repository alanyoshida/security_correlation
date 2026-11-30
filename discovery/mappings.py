"""Decides, for each field of a source, whether it identifies entities of an existing type.

For each normalization combination (value, key) and each graph type, measures
the share of distinct values that match some entity of the type (rate) and
exactly one (unique_rate). Never proposes a new type.
"""
from cogl import normalizations

# Possible classifications of a field.
PROPOSAL, WEAK, AMBIGUOUS, AMBIGUOUS_VALUES, NO_MATCH, LOW_CARDINALITY, ALREADY_MAPPED = (
    "proposal", "weak", "ambiguous", "ambiguous_values", "no_match", "low_cardinality", "already_mapped")


def graph_types(model):
    return sorted(t for t in model.types if model.is_graph_entity(t))


def measure(values, index, candidate_types):
    """{type: measure of the best combination} with rate, unique_rate, normalization, hits and failures."""
    by_combination = {}
    for value, key in normalizations.COMBINATIONS:
        matched = {}
        for v in values:
            ids = index.candidates(v, value, key)
            if ids:
                matched[v] = ids
        by_combination[(value, key)] = matched
    best_by_type = {}
    total = len(values) or 1
    for type_ in candidate_types:
        best = None
        for order, (value, key) in enumerate(normalizations.COMBINATIONS):
            of_type = {v: [i for i in ids if type_ in index.lineage.get(i, ())]
                       for v, ids in by_combination[(value, key)].items()}
            of_type = {v: ids for v, ids in of_type.items() if ids}
            unique = {v: ids[0] for v, ids in of_type.items() if len(ids) == 1}
            m = {
                "type": type_, "value": value, "key": key,
                "rate": round(len(of_type) / total, 3), "unique_rate": round(len(unique) / total, 3),
                "hits": unique, "ambiguous": sorted(v for v, ids in of_type.items() if len(ids) > 1),
                "failures": sorted(v for v in values if v not in of_type),
            }
            sort_key = (m["rate"], m["unique_rate"], -order)
            if best is None or sort_key > best[0]:
                best = (sort_key, m)
        if best and best[1]["rate"] > 0:
            best_by_type[type_] = best[1]
    return best_by_type


def representatives(passing, model):
    """Passing types, without the ancestors that a more specific type already covers with an equal or higher rate."""
    def covered(m):
        return any(o is not m and m["type"] in model.ancestors(o["type"]) and o["rate"] >= m["rate"]
                   for o in passing)
    return sorted(m["type"] for m in passing if not covered(m))


def classify(profile, index, model, thresholds, already_mapped=()):
    """Classification of the field and, when there is one, the chosen measure."""
    result = {"field": profile["field"], "distinct": profile["distinct"], "shape": profile["shape"]}
    if profile["field"] in already_mapped:
        return {**result, "class": ALREADY_MAPPED}
    # Only the absolute number of distinct values: a ratio to the number of documents would drop
    # an account field just because each account has many findings. Enumerations that pass this
    # (severity, status) are left out by the match rate, since their values identify no entity.
    if profile["distinct"] < thresholds["min_distinct"]:
        return {**result, "class": LOW_CARDINALITY,
                "reason": f"{profile['distinct']} distinct values in {profile['documents']} documents"}
    measures = measure(profile["values"], index, graph_types(model))
    result["rates"] = {t: m["rate"] for t, m in sorted(measures.items(), key=lambda x: (-x[1]["rate"], x[0]))[:6]}
    passing = [m for m in measures.values() if m["rate"] >= thresholds["proposal_rate"]]
    if not passing:
        best = max(measures.values(), key=lambda m: (m["rate"], m["type"]), default=None)
        if best and best["rate"] >= thresholds["weak_rate"]:
            return {**result, "class": WEAK, "measure": best}
        return {**result, "class": NO_MATCH}
    # Passing types that are not of the same lineage: the field is ambiguous, nothing is chosen.
    if any(not model.same_lineage(a["type"], b["type"]) for a in passing for b in passing):
        return {**result, "class": AMBIGUOUS, "types": representatives(passing, model)}
    # Same lineage: the highest rate; on a tie, the most specific type.
    chosen = max(passing, key=lambda m: (m["rate"], m["unique_rate"], len(model.ancestors(m["type"]))))
    if chosen["unique_rate"] < thresholds["proposal_rate"]:
        return {**result, "class": AMBIGUOUS_VALUES, "measure": chosen}
    return {**result, "class": PROPOSAL, "measure": chosen}
