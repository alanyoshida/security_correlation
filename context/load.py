"""Loads the data into Neo4j and Elasticsearch.

The full load reads the inventory graph, the spreadsheet, the incidents, the
risks and the raw sources. Each raw source goes to the bruto-<source> index;
the ones with an adapter in ontology/adapters/ become facts and edges through
the adapter. The owner and BU cascade is applied and written to both stores.
The full load replaces whatever was there before.

reload_source reprocesses a single source, without deleting the others (option --source).

Usage: python3 -m context.load [--source-dir data/synthetic] [--ontology DIR] [--source SOURCE]
"""
import argparse
import csv
import json
import sys
from pathlib import Path

from context import cascade
from context.adapt import EntityIndex, apply
from context.stores import Facts, Graph
from ontology import validate

BATCH = 500

FACTS_MAPPING = {
    "dynamic": True,
    "properties": {
        "@timestamp": {"type": "date"},
        "titulo": {"type": "text"},
        "descricao": {"type": "text"},
        "resolucao": {"type": "text"},
        "tecnica": {"type": "keyword"},
        "severidade": {"type": "keyword"},
        "event": {"properties": {"dataset": {"type": "keyword"}}},
        "vulnerability": {"properties": {"id": {"type": "keyword"}, "severity": {"type": "keyword"}}},
        "cloud": {"properties": {"provider": {"type": "keyword"},
                                 "account": {"properties": {"id": {"type": "keyword"}}}}},
        "contexto": {"properties": {
            "id": {"type": "keyword"}, "tipo": {"type": "keyword"}, "estado": {"type": "keyword"},
            "fonte": {"type": "keyword"}, "estado_carga": {"type": "keyword"},
            "proposta": {"type": "keyword"}, "original": {"type": "keyword"},
            "bu": {"type": "keyword"}, "dono": {"type": "keyword"},
            "nivel_de_origem_bu": {"type": "keyword"}, "nivel_de_origem_dono": {"type": "keyword"},
            "alvo": {"properties": {"id": {"type": "keyword"}, "tipo": {"type": "keyword"},
                                    "nome": {"type": "keyword"}}},
        }},
    },
}


def read_source_dir(source_dir):
    source_dir = Path(source_dir)
    data = {n: json.loads((source_dir / f"{n}.json").read_text(encoding="utf-8"))
            for n in ("grafo", "incidentes", "riscos")}
    with open(source_dir / "planilha_bus.csv", encoding="utf-8") as f:
        data["planilha"] = list(csv.DictReader(f))
    data["brutos"] = {c.stem: json.loads(c.read_text(encoding="utf-8"))
                      for c in sorted((source_dir / "brutos").glob("*.json"))}
    return data


def in_batches(items):
    for i in range(0, len(items), BATCH):
        yield items[i:i + BATCH]


def raw_index(source):
    return f"bruto-{source}"


def apply_cascade(graph_data, spreadsheet, types):
    """Returns the cascade results and the BU and owner nodes and edges it creates."""
    scopes = {n["id"]: {"nome": n["props"]["nome"], "nivel": n["props"]["nivel"], "pai": None}
              for n in graph_data["nos"] if n["tipo"] == "Escopo"}
    scope_of_resource = {}
    for a in graph_data["arestas"]:
        if a["rel"] == "FILHO_DE":
            scopes[a["de"]]["pai"] = a["para"]
        elif a["rel"] == "ESTA_EM":
            scope_of_resource[a["de"]] = a["para"]
    resources = [{"id": n["id"], "nome": n["props"]["nome"], "escopo": scope_of_resource[n["id"]]}
                 for n in graph_data["nos"] if "Recurso" in validate.ancestors(types, n["tipo"])]
    resolved, pending = cascade.resolve(resources, scopes, spreadsheet)
    runs = [(a["de"], a["para"]) for a in graph_data["arestas"] if a["rel"] == "EXECUTA"]
    built_from = [(a["de"], a["para"]) for a in graph_data["arestas"] if a["rel"] == "CONSTRUIDA_DE"]
    derived, code_pending = cascade.derive_from_execution(resolved, runs, built_from)
    pending.update(code_pending)

    from synthetic.generate import bu_id  # same id rule used in the risks
    nodes, edges = {}, []
    for entity_id, result in {**resolved, **derived}.items():
        for attribute, rel, type_ in (("bu", "PERTENCE_A", "BU"), ("dono", "TEM_DONO", "Responsavel")):
            entry = result.get(attribute)
            if not entry:
                continue
            is_derived = entry["nivel_de_origem"] == "execucao"
            for value in cascade.values(entry):
                target = bu_id(value) if attribute == "bu" else value
                nodes[target] = {"id": target, "tipo": type_, "props": {"nome": value}}
                edges.append({"de": entity_id, "rel": rel, "para": target, "props": {
                    "fonte": "derivado_da_execucao" if is_derived else "planilha",
                    "desde": f"{entry['atualizado_em']}T00:00:00Z",
                    "ate": None,
                    "nivel_de_origem": entry["nivel_de_origem"],
                }})
    return resolved, derived, pending, list(nodes.values()), edges


def create_edges(graph, edges):
    by_rel = {}
    for a in edges:
        by_rel.setdefault(a["rel"], []).append(a)
    for rel, rows in by_rel.items():
        for batch in in_batches(rows):
            graph.cypher(
                "UNWIND $linhas AS l MATCH (a:Entidade {id: l.de}), (b:Entidade {id: l.para}) "
                f"CREATE (a)-[r:`{rel}`]->(b) SET r = l.props", linhas=batch)


def load_graph(graph, nodes, edges, types):
    graph.cypher("MATCH (n:Entidade) DETACH DELETE n")
    graph.cypher("CREATE CONSTRAINT entidade_id IF NOT EXISTS FOR (n:Entidade) REQUIRE n.id IS UNIQUE")
    graph.cypher("CREATE INDEX endereco_valor IF NOT EXISTS FOR (n:EnderecoRede) ON (n.valor)")
    by_type = {}
    for node in nodes:
        by_type.setdefault(node["tipo"], []).append({"id": node["id"], "props": {**node["props"], "tipo": node["tipo"]}})
    for type_, rows in by_type.items():
        # Each node gets the label of its type and those of all its ancestors, so
        # that a pattern can ask for "Recurso" and find a Workload.
        labels = ":".join(f"`{t}`" for t in validate.ancestors(types, type_))
        for batch in in_batches(rows):
            graph.cypher(f"UNWIND $linhas AS l MERGE (n:Entidade {{id: l.id}}) SET n += l.props SET n:{labels}",
                         linhas=batch)
    create_edges(graph, edges)


def load_raw(facts, raw):
    count = {}
    for source, docs in raw.items():
        index = raw_index(source)
        facts.call("DELETE", f"{index}?ignore_unavailable=true")
        # carga.ordem is load metadata (not a source field): it gives the reading order.
        facts.call("PUT", index, {"mappings": {"dynamic": True, "properties": {
            "carga": {"properties": {"ordem": {"type": "long"}}}}}})
        numbered = [{**d, "carga": {"ordem": i}} for i, d in enumerate(docs)]
        count[index] = facts.bulk_write(
            index, numbered, lambda d: f"{d['carga']['ordem']:06d}") if docs else 0
    return count


def read_index(facts, index, query=None, batch=1000):
    """Every document of an index, in insertion order."""
    docs, after = [], None
    while True:
        body = {"size": batch, "sort": [{"carga.ordem": "asc"}], "query": query or {"match_all": {}}}
        if after:
            body["search_after"] = after
        hits = facts.call("POST", f"{index}/_search", body)["hits"]["hits"]
        docs += [{k: v for k, v in h["_source"].items() if k != "carga"} for h in hits]
        if len(hits) < batch:
            return docs
        after = hits[-1]["sort"]


def fact_index(onto, type_):
    return onto["tipos"][validate.ancestors(onto["tipos"], type_)[-1]]["indice"]


def apply_adapters(onto, adapters, raw, index, mark=None):
    """Facts by index, edges and pending items of every source with an adapter."""
    by_index, edges, pending = {}, [], {}
    for source, ad in sorted(adapters.items()):
        docs = raw.get(source, [])
        facts_, edges_, pend = apply(ad, docs, index, onto["versao"], mark)
        if ad.get("fato"):
            by_index.setdefault(fact_index(onto, ad["fato"]["tipo"]), []).extend(facts_)
        edges += edges_
        pending.update(pend)
    return by_index, edges, pending


def enrich(docs, resolved):
    """Writes owner and BU (and the level they came from) into each fact, by the target ID."""
    for doc in docs:
        target = (doc["contexto"].get("alvo") or {}).get("id")
        result = resolved.get(target, {}) if isinstance(target, str) else {}
        for attribute in cascade.ATTRIBUTES:
            if attribute in result:
                values = cascade.values(result[attribute])
                doc["contexto"][attribute] = values[0] if len(values) == 1 else values
                doc["contexto"][f"nivel_de_origem_{attribute}"] = result[attribute]["nivel_de_origem"]
    return docs


def fact_id(doc):
    c = doc["contexto"]
    return f"{c['id']}~{c['proposta']}" if c.get("estado_carga") == "em_teste" else c["id"]


def load_facts(facts, by_index, onto):
    count = {}
    for root in ("Achado", "Incidente", "Risco"):
        index = onto["tipos"][root]["indice"]
        facts.call("DELETE", f"{index}?ignore_unavailable=true")
        facts.call("PUT", index, {"mappings": FACTS_MAPPING})
        docs = by_index.get(index, [])
        count[index] = facts.bulk_write(index, docs, fact_id) if docs else 0
    return count


def load(source_dir="data/synthetic", graph=None, facts=None, ontology=None):
    onto = validate.load_ontology(ontology)
    adapters = validate.load_adapters(ontology)
    types = onto["tipos"]
    data = read_source_dir(source_dir)
    graph, facts = graph or Graph(), facts or Facts()

    resolved, derived, pending, extra_nodes, extra_edges = apply_cascade(
        data["grafo"], data["planilha"], types)
    nodes = data["grafo"]["nos"] + extra_nodes
    index = EntityIndex.from_file(nodes, types)
    by_index, adapter_edges, adapter_pending = apply_adapters(onto, adapters, data["brutos"], index)
    pending.update(adapter_pending)
    by_index.setdefault(onto["tipos"]["Incidente"]["indice"], []).extend(data["incidentes"])
    by_index.setdefault(onto["tipos"]["Risco"]["indice"], []).extend(data["riscos"])
    for docs in by_index.values():
        enrich(docs, {**resolved, **derived})

    load_graph(graph, nodes, data["grafo"]["arestas"] + extra_edges + adapter_edges, types)
    raw_count = load_raw(facts, data["brutos"])
    facts_count = load_facts(facts, by_index, onto)
    Path(source_dir, "pendencias.json").write_text(
        json.dumps(pending, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    in_database = graph.cypher(
        "MATCH (n:Entidade) WITH count(n) AS nos MATCH ()-[r]->() RETURN nos, count(r) AS arestas")[0]
    summary = {
        "ontology_version": onto["versao"],
        "files": {"nodes": len(data["grafo"]["nos"]), "edges": len(data["grafo"]["arestas"])},
        "derived_from_spreadsheet": {"nodes": len(extra_nodes), "edges": len(extra_edges)},
        "adapter_edges": len(adapter_edges),
        "neo4j": {"nodes": in_database["nos"], "edges": in_database["arestas"]},
        "elasticsearch": {i: facts.call("GET", f"{i}/_count")["count"]
                          for i in {**facts_count, **raw_count}},
        "fact_files": facts_count,
        "raw": raw_count,
        "cascade": {a: cascade.summary_by_level(resolved, a) for a in cascade.ATTRIBUTES},
        "derived_from_execution": {a: sum(1 for r in derived.values() if a in r) for a in cascade.ATTRIBUTES},
        "pending": {k: len(v) for k, v in pending.items()},
    }
    expected = {"nodes": len(nodes), "edges": len(data["grafo"]["arestas"]) + len(extra_edges) + len(adapter_edges)}
    summary["consistent"] = summary["neo4j"] == expected and summary["elasticsearch"] == {**facts_count, **raw_count}
    return summary


def bu_and_owner_from_graph(graph, ids):
    """Cascade result read from the definitive edges of the graph, in the format of cascade.resolve."""
    rows = graph.cypher(
        "MATCH (n:Entidade)-[r:PERTENCE_A|TEM_DONO]->(b:Entidade) WHERE n.id IN $ids AND r.estado IS NULL "
        "RETURN n.id AS id, type(r) AS rel, b.nome AS valor, r.nivel_de_origem AS nivel ORDER BY valor",
        ids=sorted(ids))
    result = {}
    for l in rows:
        attribute = "bu" if l["rel"] == "PERTENCE_A" else "dono"
        entry = result.setdefault(l["id"], {}).setdefault(
            attribute, {"valores": [], "nivel_de_origem": l["nivel"]})
        entry["valores"].append(l["valor"])
    return result


def reload_source(source, graph=None, facts=None, ontology=None, proposal=None):
    """Reprocesses a single source: deletes its edges and facts and reapplies the current adapter.

    Data from other sources is not touched. Data under trial from other proposals
    of the same source also stays; the data of the given proposal is replaced.
    """
    onto = validate.load_ontology(ontology)
    ad = validate.load_adapters(ontology).get(source)
    graph, facts = graph or Graph(), facts or Facts()
    graph.cypher("MATCH ()-[r]->() WHERE r.fonte = $fonte AND (r.estado IS NULL OR r.proposta = $p) DELETE r",
                 fonte=source, p=proposal)
    condition = {"bool": {"filter": [{"term": {"contexto.fonte": source}}], "should": [
        {"bool": {"must_not": {"exists": {"field": "contexto.estado_carga"}}}},
        {"term": {"contexto.proposta": proposal or "-"}}], "minimum_should_match": 1}}
    indices = sorted({t["indice"] for t in onto["tipos"].values() if (t or {}).get("indice")})
    for index in indices:
        facts.call("POST", f"{index}/_delete_by_query?refresh=true&ignore_unavailable=true",
                   {"query": condition})
    if not ad:
        return {"source": source, "edges": 0, "facts": 0}
    docs = read_index(facts, raw_index(source))
    index = EntityIndex.from_graph(graph, onto["tipos"])
    new, edges, pending = apply(ad, docs, index, onto["versao"])
    create_edges(graph, edges)
    if new:
        targets = {f["contexto"]["alvo"]["id"] for f in new if f["contexto"].get("alvo")}
        enrich(new, bu_and_owner_from_graph(graph, targets))
        facts.bulk_write(fact_index(onto, ad["fato"]["tipo"]), new, fact_id)
    return {"source": source, "edges": len(edges), "facts": len(new),
            "pending": {k: len(v) for k, v in pending.items()}}


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--source-dir", default="data/synthetic")
    p.add_argument("--ontology", default=None, help="ontology directory (default: ontology/)")
    p.add_argument("--source", default=None, help="reprocesses only this source")
    args = p.parse_args()
    if args.source:
        print(json.dumps(reload_source(args.source, ontology=args.ontology), ensure_ascii=False, indent=1))
        return 0
    summary = load(args.source_dir, ontology=args.ontology)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if summary["consistent"] else 1


if __name__ == "__main__":
    sys.exit(main())
