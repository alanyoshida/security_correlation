"""Isolated trial of a proposal: writes what it would create, marked with load_state in_trial.

The investigation tools only see this data when they receive the ID of the
proposal (see context/tools.visible and trial_filter).
"""
import copy

from context import adapt, computations
from context.adapt import EntityIndex
from context.load import (bu_and_owner_from_graph, create_edges, enrich, external_nodes, fact_id, fact_index, fact_indices,
                          raw_index, read_index, write_external)
from discovery import proposals
from discovery.workspace import Workspace, write_yaml
from ontology import validate

MARK = {"load_state": "in_trial"}


def _pending(workspace):
    return {p["id"]: p for p in workspace.all_in("pending")}


def discard(id_, workspace=None, graph=None, facts=None, update_file=True):
    from context.stores import Facts, Graph
    workspace = workspace or Workspace()
    state, path = workspace.locate(id_)
    if state is not None and workspace.read(id_).get("kind") == "edit":
        # An edit under trial wrote nothing to the stores (see discovery/edit.py).
        if update_file and state == "pending":
            p = workspace.read(id_)
            p["trial"] = None
            write_yaml(path, p)
        return {"edges": 0, "facts": 0}
    graph, facts = graph or Graph(), facts or Facts()
    n = graph.cypher("MATCH (:Entity)-[r]->(:Entity) WHERE r.proposal = $proposal AND r.load_state = 'in_trial' "
                     "DELETE r RETURN count(*) AS n", proposal=id_)[0]["n"]
    model = validate.load_model(workspace.ontology)
    removed = 0
    for index in fact_indices(model):
        r = facts.call("POST", f"{index}/_delete_by_query?refresh=true&ignore_unavailable=true", {"query": {
            "bool": {"filter": [{"term": {"context.proposal": id_}}, {"term": {"context.load_state": "in_trial"}}]}}})
        removed += r.get("deleted", 0)
    state, path = workspace.locate(id_)
    if update_file and state == "pending":
        p = workspace.read(id_)
        p["trial"] = None
        write_yaml(path, p)
    if update_file:  # a discard inside a new trial is part of that trial, which writes its own mark
        computations.mark(facts, "discard_trial", workspace.ontology, detail=id_, version=model.version)
    return {"edges": n, "facts": removed}


def prepare(id_, workspace=None, graph=None, facts=None, relationship_name=None):
    """Writes the edges and facts the proposal would create, marked as in_trial.

    relationship_name: for a new relationship, trials it already with the intended final name
    instead of the provisional one.
    """
    from context.stores import Facts, Graph
    workspace, graph, facts = workspace or Workspace(), graph or Graph(), facts or Facts()
    state, path = workspace.locate(id_)
    if state != "pending":
        raise ValueError(f"only a pending proposal can be trialed; {id_} is in {state}")
    p = workspace.read(id_)
    if p["kind"] == "edit":
        from discovery import edit
        return edit.prepare_trial(workspace, p, path)
    if p["kind"] == "new_relationship" and relationship_name:
        p = proposals.rename_relationship(p, relationship_name)
    by_id = _pending(workspace)
    by_id[id_] = p
    model = validate.load_model(workspace.ontology)
    adapters = validate.load_adapters(workspace.ontology)
    errors = proposals.validate_diff(model, adapters, p, by_id)
    if errors:
        raise ValueError(f"invalid proposal: {errors}")
    new_model, new_adapters = proposals.apply_diff(model, adapters, p, by_id)
    new_ad = new_adapters[p["source"]]
    current_ad = adapters.get(p["source"])

    discard(id_, workspace, graph, facts, update_file=False)
    docs = read_index(facts, raw_index(p["source"]))
    index = EntityIndex.from_graph(graph, model)
    mark = {**MARK, "proposal": id_}

    # Edges: only the rules that this proposal (or a pending dependency) adds.
    deps = {id_, *(d for d in p.get("depends_on") or [] if d in by_id)}
    only_new = copy.deepcopy(new_ad)
    only_new["relationships"] = [r for r in new_ad.get("relationships") or [] if r.get("proposal") in deps]
    only_new.pop("fact", None)
    _, edges, _ = adapt.apply(only_new, docs, index, new_model.version, mark)
    write_external(graph, new_model, external_nodes(index, edges))
    create_edges(graph, edges)

    # Facts: trial copies of the ones whose target changes with the proposal.
    copies = []
    if new_ad.get("fact"):
        before = adapt.apply(current_ad, docs, index, model.version)[0] if current_ad else [None] * len(docs)
        after = adapt.apply(new_ad, docs, index, new_model.version, mark)[0]
        for a, d in zip(before, after):
            if (a or {}).get("context", {}).get("target") != d["context"].get("target"):
                d["context"]["original"] = d["context"]["id"]
                copies.append(d)
        if copies:
            targets = {d["context"]["target"]["id"] for d in copies if d["context"].get("target")}
            enrich(copies, bu_and_owner_from_graph(graph, targets))
            facts.bulk_write(fact_index(model, new_ad["fact"]["type"]), copies, fact_id)

    summary = {"active": True, "edges": len(edges), "facts": len(copies),
               "relationship": p.get("relationship"), "ontology_version": model.version}
    original = workspace.read(id_)
    original["trial"] = summary
    write_yaml(path, original)
    computations.mark(facts, "trial", workspace.ontology, detail=id_, version=model.version)
    return summary
