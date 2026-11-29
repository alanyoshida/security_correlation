"""Isolated trial of a proposal: writes what it would create, marked as em_teste.

The investigation tools only see this data when they receive the ID of the
proposal (see context/tools.visible and trial_filter).
"""
import copy

from context import adapt
from context.adapt import EntityIndex
from context.load import (bu_and_owner_from_graph, create_edges, enrich, fact_id, fact_index, raw_index,
                          read_index)
from discovery import proposals
from discovery.workspace import Workspace, write_yaml
from ontology import validate

MARK = {"estado": "em_teste", "estado_carga": "em_teste"}


def _pending(workspace):
    return {p["id"]: p for p in workspace.all_in("pending")}


def discard(id_, workspace=None, graph=None, facts=None, update_file=True):
    from context.stores import Facts, Graph
    workspace, graph, facts = workspace or Workspace(), graph or Graph(), facts or Facts()
    n = graph.cypher("MATCH ()-[r]->() WHERE r.proposta = $p AND r.estado = 'em_teste' "
                     "DELETE r RETURN count(*) AS n", p=id_)[0]["n"]
    onto = validate.load_ontology(workspace.ontology)
    removed = 0
    for index in sorted({t["indice"] for t in onto["tipos"].values() if (t or {}).get("indice")}):
        r = facts.call("POST", f"{index}/_delete_by_query?refresh=true&ignore_unavailable=true", {"query": {
            "bool": {"filter": [{"term": {"contexto.proposta": id_}}, {"term": {"contexto.estado_carga": "em_teste"}}]}}})
        removed += r.get("deleted", 0)
    state, path = workspace.locate(id_)
    if update_file and state == "pending":
        p = workspace.read(id_)
        p["teste"] = None
        write_yaml(path, p)
    return {"edges": n, "facts": removed}


def prepare(id_, workspace=None, graph=None, facts=None, relationship_name=None):
    """Writes the edges and facts the proposal would create, marked as em_teste.

    relationship_name: for a new relationship, trials it already with the intended final name
    instead of the provisional one.
    """
    from context.stores import Facts, Graph
    workspace, graph, facts = workspace or Workspace(), graph or Graph(), facts or Facts()
    state, path = workspace.locate(id_)
    if state != "pending":
        raise ValueError(f"only a pending proposal can be trialed; {id_} is in {state}")
    p = workspace.read(id_)
    if p["especie"] == "relacao_nova" and relationship_name:
        p = proposals.rename_relationship(p, relationship_name)
    by_id = _pending(workspace)
    by_id[id_] = p
    onto = validate.load_ontology(workspace.ontology)
    adapters = validate.load_adapters(workspace.ontology)
    errors = proposals.validate_diff(onto, adapters, p, by_id)
    if errors:
        raise ValueError(f"invalid proposal: {errors}")
    new_onto, new_adapters = proposals.apply_diff(onto, adapters, p, by_id)
    new_ad = new_adapters[p["fonte"]]
    current_ad = adapters.get(p["fonte"])

    discard(id_, workspace, graph, facts, update_file=False)
    docs = read_index(facts, raw_index(p["fonte"]))
    index = EntityIndex.from_graph(graph, onto["tipos"])
    mark = {**MARK, "proposta": id_}

    # Edges: only the rules that this proposal (or a pending dependency) adds.
    deps = {id_, *(d for d in p.get("depende_de") or [] if d in by_id)}
    only_new = copy.deepcopy(new_ad)
    only_new["relacoes"] = [r for r in new_ad.get("relacoes") or [] if r.get("proposta") in deps]
    only_new.pop("fato", None)
    _, edges, _ = adapt.apply(only_new, docs, index, new_onto["versao"], mark)
    create_edges(graph, edges)

    # Facts: trial copies of the ones whose target changes with the proposal.
    copies = []
    if new_ad.get("fato"):
        before = adapt.apply(current_ad, docs, index, onto["versao"])[0] if current_ad else [None] * len(docs)
        after = adapt.apply(new_ad, docs, index, new_onto["versao"], mark)[0]
        for a, d in zip(before, after):
            if (a or {}).get("contexto", {}).get("alvo") != d["contexto"].get("alvo"):
                d["contexto"]["original"] = d["contexto"]["id"]
                copies.append(d)
        if copies:
            targets = {d["contexto"]["alvo"]["id"] for d in copies if d["contexto"].get("alvo")}
            enrich(copies, bu_and_owner_from_graph(graph, targets))
            facts.bulk_write(fact_index(onto, new_ad["fato"]["tipo"]), copies, fact_id)

    # This summary is written into the proposal file, so its keys are data.
    summary = {"ativo": True, "arestas": len(edges), "fatos": len(copies),
               "relacao": p.get("relacao"), "ontologia_versao": onto["versao"]}
    original = workspace.read(id_)
    original["teste"] = summary
    write_yaml(path, original)
    return summary
