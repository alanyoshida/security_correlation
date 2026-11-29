"""Decides, for each field of a source, whether it identifies entities of an existing type.

For each normalization combination (value, key) and each graph type, measures
the share of distinct values that match some entity of the type (taxa) and
exactly one (taxa_unica). Never proposes a new type.
"""
from ontology import normalizations, validate

# Possible classifications of a field.
PROPOSAL, WEAK, AMBIGUOUS, AMBIGUOUS_VALUES, NO_MATCH, CARDINALITY, ALREADY_MAPPED = (
    "proposta", "fraco", "ambiguo", "valores_ambiguos", "sem_casamento", "cardinalidade", "ja_mapeado")


def graph_types(types):
    return sorted(t for t in types if (types[validate.ancestors(types, t)[-1]] or {}).get("armazenamento") == "grafo")


def measure(values, index, candidate_types):
    """{type: measure of the best combination} with taxa, taxa_unica, normalization, hits and failures."""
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
                "tipo": type_, "valor": value, "chave": key,
                "taxa": round(len(of_type) / total, 3), "taxa_unica": round(len(unique) / total, 3),
                "acertos": unique, "ambiguos": sorted(v for v, ids in of_type.items() if len(ids) > 1),
                "falhas": sorted(v for v in values if v not in of_type),
            }
            sort_key = (m["taxa"], m["taxa_unica"], -order)
            if best is None or sort_key > best[0]:
                best = (sort_key, m)
        if best and best[1]["taxa"] > 0:
            best_by_type[type_] = best[1]
    return best_by_type


def representatives(passing, types):
    """Passing types, without the ancestors that a more specific type already covers with an equal or higher taxa."""
    def covered(m):
        return any(o is not m and m["tipo"] in validate.ancestors(types, o["tipo"]) and o["taxa"] >= m["taxa"]
                   for o in passing)
    return sorted(m["tipo"] for m in passing if not covered(m))


def classify(profile, index, types, thresholds, already_mapped=()):
    """Classification of the field and, when there is one, the chosen measure."""
    result = {"campo": profile["campo"], "distintos": profile["distintos"], "forma": profile["forma"]}
    if profile["campo"] in already_mapped:
        return {**result, "classe": ALREADY_MAPPED}
    ratio = profile["distintos"] / profile["documentos"] if profile["documentos"] else 0
    if profile["distintos"] < thresholds["min_distintos"] or ratio < thresholds["min_razao_distintos"]:
        return {**result, "classe": CARDINALITY,
                "motivo": f"{profile['distintos']} valores distintos em {profile['documentos']} documentos"}
    measures = measure(profile["valores"], index, graph_types(types))
    result["taxas"] = {t: m["taxa"] for t, m in sorted(measures.items(), key=lambda x: (-x[1]["taxa"], x[0]))[:6]}
    passing = [m for m in measures.values() if m["taxa"] >= thresholds["taxa_proposta"]]
    if not passing:
        best = max(measures.values(), key=lambda m: (m["taxa"], m["tipo"]), default=None)
        if best and best["taxa"] >= thresholds["taxa_fraca"]:
            return {**result, "classe": WEAK, "medida": best}
        return {**result, "classe": NO_MATCH}
    # Passing types that are not of the same lineage: the field is ambiguous, nothing is chosen.
    if any(not validate.same_lineage(types, a["tipo"], b["tipo"]) for a in passing for b in passing):
        return {**result, "classe": AMBIGUOUS, "tipos": representatives(passing, types)}
    # Same lineage: the highest taxa; on a tie, the most specific type.
    chosen = max(passing, key=lambda m: (m["taxa"], m["taxa_unica"], len(validate.ancestors(types, m["tipo"]))))
    if chosen["taxa_unica"] < thresholds["taxa_proposta"]:
        return {**result, "classe": AMBIGUOUS_VALUES, "medida": chosen}
    return {**result, "classe": PROPOSAL, "medida": chosen}
