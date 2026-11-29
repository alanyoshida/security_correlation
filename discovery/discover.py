"""Runs the discovery over every bruto-* index and writes the proposals.

Reads from Elasticsearch and Neo4j; writes nothing to the stores. Writes only
in proposals/ (and the report in proposals/report.yaml).
"""
import time
import tracemalloc

from context import adapt
from context.adapt import EntityIndex
from context.load import bu_and_owner_from_graph, raw_index, read_index
from discovery import mappings, profile, proposals, relationships
from discovery.workspace import Workspace, thresholds as read_thresholds, write_yaml
from ontology import validate


def raw_sources(facts):
    try:
        return sorted(i.removeprefix("bruto-") for i in facts.call("GET", "bruto-*/_mapping"))
    except Exception:  # no raw index
        return []


def mapping_impact(p, adapter, docs, index, onto, graph):
    """How many facts gain a target, how many open findings gain a BU and how many values resolve."""
    impact = {}
    _, ads = proposals.apply_diff(onto, {p["fonte"]: adapter} if adapter else {}, p)
    new = ads[p["fonte"]]
    impact["valores_resolvidos"] = round(p["evidencia"]["taxa_unica"] * p["evidencia"]["distintos"])
    if not (adapter or {}).get("fato") or not p["diff"]["adaptador"]["vira_alvo_do_fato"]:
        return {**impact, "fatos_que_ganham_alvo": 0, "achados_que_ganham_bu": 0}
    before = adapt.apply(adapter, docs, index, onto["versao"])[0]
    after = adapt.apply(new, docs, index, onto["versao"])[0]
    gained = [d for a, d in zip(before, after) if not a["contexto"].get("alvo") and d["contexto"].get("alvo")]
    with_bu = bu_and_owner_from_graph(graph, {d["contexto"]["alvo"]["id"] for d in gained})
    open_ = [d for d in gained if d["contexto"].get("estado") == "aberto"
             and "bu" in with_bu.get(d["contexto"]["alvo"]["id"], {})]
    return {**impact, "fatos_que_ganham_alvo": len(gained), "achados_que_ganham_bu": len(open_)}


def discover(workspace=None, graph=None, facts=None, write=True):
    """Returns (report, proposals). With write=True, updates the files in proposals/."""
    from context.stores import Facts, Graph
    workspace = workspace or Workspace()
    graph, facts = graph or Graph(), facts or Facts()
    start = time.perf_counter()
    tracemalloc.start()
    onto = validate.load_ontology(workspace.ontology)
    adapters = validate.load_adapters(workspace.ontology)
    thresholds = read_thresholds()
    index = EntityIndex.from_graph(graph, onto["tipos"])
    usage = relationships.relationship_usage(graph)

    report, generated = {"fontes": {}}, []
    for source in raw_sources(facts):
        ad = adapters.get(source)
        profiles, dates = profile.profile_index(facts, raw_index(source), thresholds)
        already = {e["campo"] for e in ((ad or {}).get("entidades") or {}).values()}
        fields, maps = [], []
        for field, pf in profiles.items():
            r = mappings.classify(pf, index, onto["tipos"], thresholds, already)
            row = {"campo": field, "classe": r["classe"], "distintos": pf["distintos"], "forma": pf["forma"]}
            if r.get("medida"):
                row.update({"tipo": r["medida"]["tipo"], "taxa": r["medida"]["taxa"],
                            "taxa_unica": r["medida"]["taxa_unica"]})
            for k in ("tipos", "motivo"):
                if r.get(k):
                    row[k] = r[k]
            fields.append(row)
            if r["classe"] == mappings.PROPOSAL:
                maps.append(proposals.from_mapping(source, ad, r, onto, thresholds))
        docs = read_index(facts, raw_index(source))
        for p in maps:
            p["impacto"] = mapping_impact(p, ad, docs, index, onto, graph)
        cands, discarded = relationships.candidates(source, ad, maps, docs, index, onto, thresholds, usage)
        rels = []
        for c in cands:
            over = relationships.overlap(graph, c["relacao_existente"], c["pares"]) if c["relacao_existente"] \
                else {"existentes": 0, "fontes": []}
            rels.append(proposals.from_relationship(c, dates, onto, thresholds, over))
        report["fontes"][source] = {
            "adaptador": bool(ad), "campos": fields,
            "pares": [{"de": c["de"]["campo"], "para": c["para"]["campo"], "suporte": c["suporte"],
                       "relacao_existente": c["relacao_existente"]} for c in cands],
            "pares_descartados": discarded,
        }
        generated += maps + rels

    by_id = {p["id"]: p for p in generated}
    for p in generated:
        errors = proposals.validate_diff(onto, adapters, p, by_id)
        if errors:
            p["estado"], p["erros"] = "invalida", errors
        p["assinatura"] = proposals.signature(p)
    generated.sort(key=proposals.sort_key)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    report["medidas"] = {"segundos": round(time.perf_counter() - start, 2), "memoria_pico_mb": round(peak / 2**20, 1)}
    if write:
        generated = write_proposals(workspace, generated)
        write_yaml(workspace.proposals / "report.yaml",
                   {k: v for k, v in report.items() if k != "medidas"})
    report["propostas"] = [p["id"] for p in generated]
    return report, generated


def write_proposals(workspace, generated):
    """Writes the new proposals, keeps judgments and trials of the pending ones and respects the decisions.

    An approved proposal does not come back. A rejected one only comes back if the evidence signature changes.
    Pending proposals that the discovery did not generate again are removed, unless they are under trial.
    """
    kept = []
    seen = set()
    for p in generated:
        state, _ = workspace.locate(p["id"])
        if state == "approved":
            continue
        if state == "rejected" and workspace.read(p["id"]).get("assinatura") == p["assinatura"]:
            continue
        if state in ("pending", "invalid"):
            previous = workspace.read(p["id"])
            p["julgamentos"] = previous.get("julgamentos") or []
            p["teste"] = previous.get("teste")
        for other in ("pending", "invalid"):
            path = workspace.proposals / other / f"{p['id']}.yaml"
            if path.exists():
                path.unlink()
        destination = "invalid" if p["estado"] == "invalida" else "pending"
        write_yaml(workspace.folder(destination) / f"{p['id']}.yaml", p)
        seen.add(p["id"])
        kept.append(p)
    for state in ("pending", "invalid"):
        for path in sorted((workspace.proposals / state).glob("*.yaml")) if (workspace.proposals / state).exists() else []:
            if path.stem not in seen and not (workspace.read(path.stem).get("teste") or {}).get("ativo"):
                path.unlink()
    return kept
