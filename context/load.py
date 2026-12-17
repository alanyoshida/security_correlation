"""Loads the data into Neo4j and Elasticsearch.

The full load reads the inventory graph, the spreadsheet, the incidents, the
risks and the raw sources. Each raw source goes to the raw-<source> index;
the ones with an adapter in ontology/adapters/ become facts and edges through
the adapter. The raw sources are read one document at a time and written in batches of RAW_BATCH: raw
documents, facts of the adapter, owner and business unit, so that memory does not grow with the size of a
source (openspec/changes/archive/2026-12-09-streaming-load). The network flows are a source like the others: the
adapter vpc_flow resolves each address at the instant of the flow (openspec/changes/adapter-time-resolution).
The owner and business unit cascade is applied and written to
both stores. The full load replaces whatever was there before. At the end the
graph verifier (context/verify.py) runs on what was loaded and its count per
defect class goes into the summary; a defect does not undo the load. The check of
the split between the stores (context/storage_check.py) goes into the summary too,
under "storage"; a warning does not undo the load either.

reload_source reprocesses a single source, without deleting the others (option --source).
load_crown_jewels (re)creates the CrownJewel nodes and DESIGNATES edges from the declarations in
the ontology folder (crown_jewels.yaml); option --crown-jewels redoes only that, after an approval.

Usage: python3 -m context.load [--source-dir data/synthetic] [--ontology DIR] [--source SOURCE]
"""
import argparse
import csv
import json
import sys
from pathlib import Path

from context import cascade, computations, crown_jewels, search_index, storage_check, verify
from context.adapt import EntityIndex, apply, merge_edge
from context.stores import Facts, Graph
from ontology import validate

BATCH = 500
RAW_BATCH = 5000  # raw documents per batch of the load (openspec/changes/archive/2026-12-09-streaming-load)
FACT_ROOTS = ("Finding", "Incident", "Risk", "NetworkFlow", "DataAccess", "ApiCall", "ConfigChange")
# Raw sources that only feed a collector: no adapter, and discovery does not propose mappings for them.
COLLECTOR_ONLY_SOURCES = ("aws_config_items", "idp_config_items")  # RAW_SOURCE of context/config_history.py and context/idp_history.py

FACTS_MAPPING = {
    "dynamic": True,
    "properties": {
        "@timestamp": {"type": "date"},
        "title": {"type": "text"},
        "description": {"type": "text"},
        "resolution": {"type": "text"},
        "technique": {"type": "keyword"},
        "severity": {"type": "keyword"},
        "event": {"properties": {"dataset": {"type": "keyword"}}},
        "vulnerability": {"properties": {"id": {"type": "keyword"}, "severity": {"type": "keyword"}}},
        "cloud": {"properties": {"provider": {"type": "keyword"}, "region": {"type": "keyword"},
                                 "account": {"properties": {"id": {"type": "keyword"}}}}},
        "context": {"properties": {
            "id": {"type": "keyword"}, "type": {"type": "keyword"}, "state": {"type": "keyword"},
            "source": {"type": "keyword"}, "load_state": {"type": "keyword"},
            "proposal": {"type": "keyword"}, "original": {"type": "keyword"},
            "business_unit": {"type": "keyword"}, "owner": {"type": "keyword"},
            "business_unit_origin_level": {"type": "keyword"}, "owner_origin_level": {"type": "keyword"},
            "target": {"properties": {"id": {"type": "keyword"}, "type": {"type": "keyword"},
                                      "name": {"type": "keyword"}}},
            "actor": {"properties": {"id": {"type": "keyword"}, "type": {"type": "keyword"},
                                     "name": {"type": "keyword"}}},
        }},
        # Data access logs (DataAccess): the normalized operation and the action of the source.
        "data_access": {"properties": {"operation": {"type": "keyword"}, "action": {"type": "keyword"},
                                       "object": {"type": "keyword"}, "outcome": {"type": "keyword"},
                                       "error": {"type": "keyword"}}},
        # Management calls (ApiCall): the action, the service, the result and the resource named in the log.
        "api_call": {"properties": {"action": {"type": "keyword"}, "service": {"type": "keyword"},
                                    "outcome": {"type": "keyword"}, "error": {"type": "keyword"},
                                    "resource": {"type": "keyword"}}},
        # Configuration changes (ConfigChange): the resource, the setting and the values, filtered and aggregated.
        "config": {"properties": {"resource_arn": {"type": "keyword"}, "resource_type": {"type": "keyword"},
                                  "resource_name": {"type": "keyword"}, "status": {"type": "keyword"},
                                  # identity configuration (openspec/changes/identity-provider-config)
                                  "provider": {"type": "keyword"}, "provider_id": {"type": "keyword"},
                                  "object_type": {"type": "keyword"}, "object_id": {"type": "keyword"}}},
        "change": {"properties": {"setting": {"type": "keyword"}, "before": {"type": "keyword"},
                                  "after": {"type": "keyword"}}},
        "source": {"properties": {"ip": {"type": "keyword"}}},
        "user_agent": {"properties": {"original": {"type": "keyword"}}},
        # Network flows (adapter vpc_flow): keywords and numbers, so that they can be filtered and aggregated.
        "flow": {"properties": {
            "network": {"type": "keyword"}, "src_ip": {"type": "keyword"}, "dst_ip": {"type": "keyword"},
            "src_port": {"type": "integer"}, "dst_port": {"type": "integer"}, "protocol": {"type": "keyword"},
            "bytes": {"type": "long"}, "packets": {"type": "long"}, "start": {"type": "date"}, "end": {"type": "date"},
            "action": {"type": "keyword"}}},
        "destination": {"properties": {"id": {"type": "keyword"}, "type": {"type": "keyword"}}},
    },
}

# The cascade attribute, the relationship that records it and the type of its target node.
CASCADE_EDGES = (("business_unit", "BELONGS_TO", "BusinessUnit"), ("owner", "OWNED_BY", "Owner"))


def read_source_dir(source_dir):
    """The small files, whole: graph, incidents, risks and spreadsheet. The raw sources are read in a stream
    (raw_files and iter_json_array)."""
    source_dir = Path(source_dir)
    data = {n: json.loads((source_dir / f"{n}.json").read_text(encoding="utf-8"))
            for n in ("graph", "incidents", "risks")}
    with open(source_dir / "business_units.csv", encoding="utf-8") as f:
        data["spreadsheet"] = list(csv.DictReader(f))
    return data


def raw_files(source_dir):
    return sorted((Path(source_dir) / "raw").glob("*.json"))


_SEPARATORS = " \t\r\n,"


def iter_json_array(path, chunk=1 << 20):
    """The documents of a file with a JSON array, one at a time, reading the file in blocks of chunk
    characters. An empty file has no documents."""
    decoder = json.JSONDecoder()
    with open(path, encoding="utf-8") as f:
        buf, pos, eof, opened = "", 0, False, False

        def fill():
            nonlocal buf, pos, eof
            data = f.read(chunk)
            eof = not data
            buf, pos = buf[pos:] + data, 0

        while True:
            while pos < len(buf) and buf[pos] in _SEPARATORS:
                pos += 1
            if pos >= len(buf):
                if eof:
                    if opened:
                        raise ValueError(f"{path}: the JSON array is not closed")
                    return
                fill()
                continue
            if not opened:
                if buf[pos] != "[":
                    raise ValueError(f"{path}: not a JSON array")
                opened, pos = True, pos + 1
                continue
            if buf[pos] == "]":
                return
            try:
                doc, end = decoder.raw_decode(buf, pos)
            except json.JSONDecodeError:
                if eof:
                    raise
                fill()  # the document goes on in the next block
                continue
            if end >= len(buf) and not eof:  # a number or a literal may go on in the next block
                fill()
                continue
            pos = end
            yield doc


def batches_of(items, size):
    """Lists of at most size items, from any iterable."""
    batch = []
    for item in items:
        batch.append(item)
        if len(batch) == size:
            yield batch
            batch = []
    if batch:
        yield batch


def in_batches(items):
    yield from batches_of(items, BATCH)


def raw_index(source):
    return f"raw-{source}"


def apply_cascade(graph_data, spreadsheet, model):
    """Returns the cascade results and the business unit and owner nodes and edges it creates."""
    scopes = {n["id"]: {"name": n["props"]["name"], "level": n["props"]["level"], "parent": None}
              for n in graph_data["nodes"] if n["type"] == "Scope"}
    scope_of_resource = {}
    for a in graph_data["edges"]:
        if a["relationship"] == "CHILD_OF":
            scopes[a["from"]]["parent"] = a["to"]
        elif a["relationship"] == "LOCATED_IN":
            scope_of_resource[a["from"]] = a["to"]
    resources = [{"id": n["id"], "name": n["props"]["name"], "scope": scope_of_resource[n["id"]]}
                 for n in graph_data["nodes"] if "Resource" in model.ancestors(n["type"])]
    resolved, pending = cascade.resolve(resources, scopes, spreadsheet)
    runs = [(a["from"], a["to"]) for a in graph_data["edges"] if a["relationship"] == "RUNS_IMAGE"]
    built_from = [(a["from"], a["to"]) for a in graph_data["edges"] if a["relationship"] == "BUILT_FROM"]
    derived, code_pending = cascade.derive_from_execution(resolved, runs, built_from)
    pending.update(code_pending)

    from synthetic.generate import bu_id  # same id rule used in the risks
    nodes, edges = {}, []
    for entity_id, result in {**resolved, **derived}.items():
        for attribute, rel, type_ in CASCADE_EDGES:
            entry = result.get(attribute)
            if not entry:
                continue
            is_derived = entry["origin_level"] == "execution"
            for value in cascade.values(entry):
                target = bu_id(value) if attribute == "business_unit" else value
                nodes[target] = {"id": target, "type": type_, "props": {"name": value}}
                edges.append({"from": entity_id, "relationship": rel, "to": target, "props": {
                    "source": "derived_from_execution" if is_derived else "spreadsheet",
                    "since": f"{entry['updated_at']}T00:00:00Z",
                    "until": None,
                    "origin_level": entry["origin_level"],
                }})
    return resolved, derived, pending, list(nodes.values()), edges


def cascade_for_created(graph_data, spreadsheet, model, created, adapter_edges):
    """Business unit and owner of the resources the adapters created (an entry point), by the same cascade as
    the inventory, through the LOCATED_IN the adapter gave them. Returns (nodes, edges) for those resources."""
    ids = {i for i, n in created.items() if n["type"] in model.types and "Resource" in model.ancestors(n["type"])}
    located = [e for e in adapter_edges if e["relationship"] == "LOCATED_IN" and e["from"] in ids]
    if not located:
        return [], []
    placed = {e["from"] for e in located}
    data = {"nodes": [n for n in graph_data["nodes"] if n["type"] == "Scope"] + [created[i] for i in sorted(placed)],
            "edges": [e for e in graph_data["edges"] if e["relationship"] == "CHILD_OF"] + located}
    _, _, _, nodes, edges = apply_cascade(data, spreadsheet, model)
    return nodes, edges


def create_edges(graph, edges):
    by_rel = {}
    for a in edges:
        by_rel.setdefault(a["relationship"], []).append(a)
    for rel, rows in by_rel.items():
        for batch in in_batches(rows):
            graph.cypher(
                "UNWIND $rows AS l MATCH (a:Entity {id: l.from}), (b:Entity {id: l.to}) "
                f"CREATE (a)-[r:`{rel}`]->(b) SET r = l.props", rows=batch)


def load_graph(graph, nodes, edges, model):
    graph.cypher("MATCH (n:Entity) DETACH DELETE n")
    graph.cypher("CREATE CONSTRAINT entity_id IF NOT EXISTS FOR (n:Entity) REQUIRE n.id IS UNIQUE")
    graph.cypher("CREATE INDEX address_value IF NOT EXISTS FOR (n:NetworkAddress) ON (n.value)")
    search_index.ensure(graph)  # text indexes of the entity search (entity-search-index)
    by_type = {}
    for node in nodes:
        by_type.setdefault(node["type"], []).append({"id": node["id"], "props": {**node["props"], "type": node["type"]}})
    for type_, rows in by_type.items():
        # Each node gets the label of its type and those of all its ancestors, so
        # that a pattern can ask for "Resource" and find a Workload.
        labels = ":".join(f"`{t}`" for t in model.ancestors(type_))
        for batch in in_batches(rows):
            graph.cypher(f"UNWIND $rows AS l MERGE (n:Entity {{id: l.id}}) SET n += l.props SET n:{labels} {search_index.SEARCH_SET}",
                         rows=batch)
    create_edges(graph, edges)


# A declaration is about what matters now, not about a period: its edges hold for any instant.
DECLARATION_SINCE = "1970-01-01T00:00:00Z"


def load_crown_jewels(graph, ontology=None, model=None):
    """Replaces the CrownJewel nodes and their DESIGNATES edges with those of crown_jewels.yaml.

    A target that is not in the graph does not stop the others: it is reported in "missing".
    """
    model = model or validate.load_model(ontology)
    declarations = crown_jewels.read(ontology)
    graph.cypher("MATCH (n:Entity:CrownJewel) DETACH DELETE n")
    resolved, missing = crown_jewels.resolve(graph, declarations)
    labels = ":".join(f"`{t}`" for t in model.ancestors("CrownJewel"))
    nodes = [{"id": crown_jewels.node_id(d), "props": {
        "type": "CrownJewel", "name": d["name"], "reason": d["reason"].strip(), **({"owner": d["owner"]} if d.get("owner") else {}),
        **{k: v for k, v in d["impact"].items()}}} for d in declarations]
    if nodes:
        graph.cypher(f"UNWIND $rows AS l MERGE (n:Entity {{id: l.id}}) SET n += l.props SET n:{labels} {search_index.SEARCH_SET}", rows=nodes)
    edges = [{"from": crown_jewels.node_id(d), "relationship": "DESIGNATES", "to": rid,
              "props": {"source": "declaration", "since": DECLARATION_SINCE, "ontology_version": model.version}}
             for d in declarations for rid in resolved[d["id"]]]
    create_edges(graph, edges)
    return {"nodes": len(nodes), "edges": len(edges), "missing": missing}


# Fields kept in the raw document but not indexed: free-form state whose shape changes with the resource type
# (a list of IDs in one item, a list of objects in another), read back whole by the collector.
RAW_OPAQUE = {"aws_config_items": ("configuration", "supplementaryConfiguration"), "idp_config_items": ("configuration",)}


def reset_raw_index(facts, source):
    index = raw_index(source)
    facts.call("DELETE", f"{index}?ignore_unavailable=true")
    # load.order is load metadata (not a source field): it gives the reading order.
    properties = {"load": {"properties": {"order": {"type": "long"}}},
                  **{f: {"type": "object", "enabled": False} for f in RAW_OPAQUE.get(source, ())}}
    facts.call("PUT", index, {"mappings": {"dynamic": True, "properties": properties}})
    return index


def write_raw(facts, index, docs, first):
    """Writes a batch of raw documents numbered from first; returns how many."""
    numbered = [{**d, "load": {"order": first + i}} for i, d in enumerate(docs)]
    return facts.bulk_write(index, numbered, lambda d: f"{d['load']['order']:06d}") if docs else 0


def load_raw(facts, raw):
    count = {}
    for source, docs in raw.items():
        count[reset_raw_index(facts, source)] = write_raw(facts, raw_index(source), docs, 0)
    return count


def read_index_pages(facts, index, query=None, batch=1000):
    """The documents of an index in insertion order, one page (list) at a time."""
    after = None
    while True:
        body = {"size": batch, "sort": [{"load.order": "asc"}], "query": query or {"match_all": {}}}
        if after:
            body["search_after"] = after
        hits = facts.call("POST", f"{index}/_search", body)["hits"]["hits"]
        if hits:
            yield [{k: v for k, v in h["_source"].items() if k != "load"} for h in hits]
        if len(hits) < batch:
            return
        after = hits[-1]["sort"]


def read_index(facts, index, query=None, batch=1000):
    """Every document of an index, in insertion order."""
    return [doc for page in read_index_pages(facts, index, query, batch) for doc in page]


def fact_index(model, type_):
    return model.index_of(type_)


def fact_indices(model):
    return sorted({model.index_of(t) for t in FACT_ROOTS})


def merge_edges(edges, new):
    """Adds the edges of one batch to edges ({key: edge}) as the adapter does inside a batch: the earliest since
    of each edge, and the counts and sums of a summary edge added up."""
    for e in new:
        merge_edge(edges, e)


def external_nodes(index, edges):
    """The nodes the adapters made: the ones for external addresses that some edge reaches (a node only for a
    document without edges, such as a flow without source, is left out), the ones created from documents and
    the fixed ones the graph did not have."""
    ends = {e["from"] for e in edges} | {e["to"] for e in edges}
    return [n for i, n in index.external.items() if i in ends] + list(index.created.values())


def write_external(graph, model, nodes):
    """Creates (MERGE) the external nodes, with the labels of their type and its ancestors."""
    by_type = {}
    for n in nodes:
        by_type.setdefault(n["type"], []).append({"id": n["id"], "props": {**n["props"], "type": n["type"]}})
    for type_, rows in by_type.items():
        labels = ":".join(f"`{t}`" for t in model.ancestors(type_))
        graph.cypher(f"UNWIND $rows AS l MERGE (n:Entity {{id: l.id}}) SET n += l.props SET n:{labels} "
                     f"{search_index.SEARCH_SET}", rows=rows)


def drop_missing_created(graph, source, kept):
    """Deletes, with their edges, the nodes a source created that no document of the new load brought."""
    graph.cypher("MATCH (n:Entity) WHERE n.source = $source AND NOT n.id STARTS WITH 'external:' "
                 "AND NOT n.id IN $kept DETACH DELETE n", source=source, kept=sorted(kept))


def drop_orphan_external(graph, source):
    """Deletes the external nodes of a source that no edge reaches any more."""
    graph.cypher("MATCH (n:Entity) WHERE n.source = $source AND n.kind = 'ip' AND n.id STARTS WITH 'external:' "
                 "AND NOT (n)--() DELETE n", source=source)


def merge_pending(pending, new):
    for key, values in new.items():
        pending[key] = sorted(set(pending.get(key, [])) | set(values))


def enrich(docs, resolved):
    """Writes owner and business unit (and the level they came from) into each fact, by the target ID."""
    for doc in docs:
        target = (doc["context"].get("target") or {}).get("id")
        result = resolved.get(target, {}) if isinstance(target, str) else {}
        for attribute in cascade.ATTRIBUTES:
            if attribute in result:
                values = cascade.values(result[attribute])
                doc["context"][attribute] = values[0] if len(values) == 1 else values
                doc["context"][f"{attribute}_origin_level"] = result[attribute]["origin_level"]
    return docs


def fact_id(doc):
    c = doc["context"]
    return f"{c['id']}~{c['proposal']}" if c.get("load_state") == "in_trial" else c["id"]


def reset_fact_indices(facts, model):
    count = {}
    for root in FACT_ROOTS:
        index = model.index_of(root)
        facts.call("DELETE", f"{index}?ignore_unavailable=true")
        facts.call("PUT", index, {"mappings": FACTS_MAPPING})
        count[index] = 0
    return count


def load_facts(facts, by_index, model):
    count = reset_fact_indices(facts, model)
    for index, docs in by_index.items():
        count[index] += facts.bulk_write(index, docs, fact_id) if docs else 0
    return count


def load_sources(facts, model, adapters, source_dir, index, enrichment, batch_size):
    """Reads each raw source in a stream and writes it in batches: raw documents, then the facts of the
    adapter with owner and business unit. Returns the counts, the adapter edges and the pending items."""
    facts_count, raw_count = reset_fact_indices(facts, model), {}
    edges, pending = {}, {}
    # The sources that create nodes go first, so the facts of the others can target what they created
    # (a configuration change of a load balancer that cloud_exposure creates).
    creates = lambda ad: any(e.get("create") for e in ((ad or {}).get("entities") or {}).values())
    for path in sorted(raw_files(source_dir), key=lambda p: (not creates(adapters.get(p.stem)), p.stem)):
        source, ad = path.stem, adapters.get(path.stem)
        raw = reset_raw_index(facts, source)
        raw_count[raw] = 0
        for batch in batches_of(iter_json_array(path), batch_size):
            raw_count[raw] += write_raw(facts, raw, batch, raw_count[raw])
            if not ad:
                continue
            new, new_edges, new_pending = apply(ad, batch, index, model.version)
            merge_edges(edges, new_edges)
            merge_pending(pending, new_pending)
            if ad.get("fact") and new:
                target = fact_index(model, ad["fact"]["type"])
                facts_count[target] += facts.bulk_write(target, enrich(new, enrichment), fact_id)
    return facts_count, raw_count, list(edges.values()), pending


def verify_loaded(graph, model):
    """Defects of the graph as it is in Neo4j (context.verify), read only."""
    return verify.verify(model, *verify.read_graph(graph.cypher))


def load(source_dir="data/synthetic", graph=None, facts=None, ontology=None, batch_size=RAW_BATCH):
    model = validate.load_model(ontology)
    adapters = validate.load_adapters(ontology)
    data = read_source_dir(source_dir)
    graph, facts = graph or Graph(), facts or Facts()

    resolved, derived, pending, extra_nodes, extra_edges = apply_cascade(
        data["graph"], data["spreadsheet"], model)
    nodes = data["graph"]["nodes"] + extra_nodes
    index = EntityIndex.from_file(nodes, model, data["graph"]["edges"] + extra_edges)
    enrichment = {**resolved, **derived}
    facts_count, raw_count, adapter_edges, adapter_pending = load_sources(
        facts, model, adapters, source_dir, index, enrichment, batch_size)
    external = external_nodes(index, adapter_edges)
    pending.update(adapter_pending)
    owners_nodes, owners_edges = cascade_for_created(data["graph"], data["spreadsheet"], model, index.created,
                                                     adapter_edges)
    known = {n["id"] for n in nodes + external}
    nodes += [n for n in owners_nodes if n["id"] not in known]
    extra_edges += owners_edges
    for type_, docs in (("Incident", data["incidents"]), ("Risk", data["risks"])):
        if docs:
            facts_count[model.index_of(type_)] += facts.bulk_write(
                model.index_of(type_), enrich(docs, enrichment), fact_id)

    load_graph(graph, nodes + external, data["graph"]["edges"] + extra_edges + adapter_edges, model)
    jewels = load_crown_jewels(graph, ontology, model)
    Path(source_dir, "pending.json").write_text(
        json.dumps(pending, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    in_database = graph.cypher(
        "MATCH (n:Entity) WITH count(n) AS nodes "
        "OPTIONAL MATCH (:Entity)-[r]->(:Entity) RETURN nodes, count(r) AS edges")[0]
    defects = verify_loaded(graph, model)
    summary = {
        "ontology_version": model.version,
        "files": {"nodes": len(data["graph"]["nodes"]), "edges": len(data["graph"]["edges"])},
        "derived_from_spreadsheet": {"nodes": len(extra_nodes), "edges": len(extra_edges)},
        "adapter_edges": len(adapter_edges),
        "crown_jewels": {"nodes": jewels["nodes"], "edges": jewels["edges"]},
        "external_nodes": len(external) - len(index.created),
        "created_nodes": len(index.created),
        "neo4j": {"nodes": in_database["nodes"], "edges": in_database["edges"]},
        "elasticsearch": {i: facts.call("GET", f"{i}/_count")["count"]
                          for i in {**facts_count, **raw_count}},
        "fact_files": facts_count,
        "raw": raw_count,
        "cascade": {a: cascade.summary_by_level(resolved, a) for a in cascade.ATTRIBUTES},
        "derived_from_execution": {a: sum(1 for r in derived.values() if a in r) for a in cascade.ATTRIBUTES},
        "pending": {k: len(v) for k, v in pending.items()},
        "defects": {**verify.summary(defects),
                    **({"crown_jewel_target_missing": len(jewels["missing"])} if jewels["missing"] else {})},
    }
    if jewels["missing"]:
        summary["crown_jewel_targets_missing"] = jewels["missing"]
    # The split between the stores (context/storage_check.py): counts and warnings; a warning does not undo the load.
    split = storage_check.check(graph, facts, model)
    summary["storage"] = {"graph": {"nodes": split["graph"]["nodes"], "edges": split["graph"]["edges"]},
                          "facts": split["facts"], "external_endpoints": split["external_endpoints"],
                          "warnings": [w["message"] for w in split["warnings"]]}
    expected = {"nodes": len(nodes) + jewels["nodes"] + len(external),
                "edges": len(data["graph"]["edges"]) + len(extra_edges) + len(adapter_edges) + jewels["edges"]}
    summary["consistent"] = summary["neo4j"] == expected and summary["elasticsearch"] == {**facts_count, **raw_count}
    computations.mark(facts, "load", ontology, detail=source_dir, version=model.version)
    return summary


def bu_and_owner_from_graph(graph, ids):
    """Cascade result read from the definitive edges of the graph, in the format of cascade.resolve."""
    rows = graph.cypher(
        "MATCH (n:Entity)-[r:BELONGS_TO|OWNED_BY]->(b:Entity) WHERE n.id IN $ids AND r.load_state IS NULL "
        "RETURN n.id AS id, type(r) AS relationship, b.name AS value, r.origin_level AS level ORDER BY value",
        ids=sorted(ids))
    result = {}
    for l in rows:
        attribute = "business_unit" if l["relationship"] == "BELONGS_TO" else "owner"
        entry = result.setdefault(l["id"], {}).setdefault(
            attribute, {"values": [], "origin_level": l["level"]})
        entry["values"].append(l["value"])
    return result


def reload_source(source, graph=None, facts=None, ontology=None, proposal=None):
    """Reprocesses a single source: deletes its edges and facts and reapplies the current adapter.

    Data from other sources is not touched. Data under trial from other proposals
    of the same source also stays; the data of the given proposal is replaced.
    """
    model = validate.load_model(ontology)
    ad = validate.load_adapters(ontology).get(source)
    graph, facts = graph or Graph(), facts or Facts()
    graph.cypher("MATCH (:Entity)-[r]->(:Entity) WHERE r.source = $source "
                 "AND (r.load_state IS NULL OR r.proposal = $proposal) DELETE r",
                 source=source, proposal=proposal)
    condition = {"bool": {"filter": [{"term": {"context.source": source}}], "should": [
        {"bool": {"must_not": {"exists": {"field": "context.load_state"}}}},
        {"term": {"context.proposal": proposal or "-"}}], "minimum_should_match": 1}}
    for index in fact_indices(model):
        facts.call("POST", f"{index}/_delete_by_query?refresh=true&ignore_unavailable=true",
                   {"query": condition})
    if not ad:
        computations.mark(facts, "source", ontology, detail=source, version=model.version)
        return {"source": source, "edges": 0, "facts": 0}
    index = EntityIndex.from_graph(graph, model)
    edges, pending, count = {}, {}, 0
    # One page of the raw index at a time (openspec/changes/archive/2026-12-09-streaming-load).
    for page in read_index_pages(facts, raw_index(source), batch=RAW_BATCH):
        new, new_edges, new_pending = apply(ad, page, index, model.version)
        merge_edges(edges, new_edges)
        merge_pending(pending, new_pending)
        if new:
            targets = {f["context"]["target"]["id"] for f in new if f["context"].get("target")}
            enrich(new, bu_and_owner_from_graph(graph, targets))
            count += facts.bulk_write(fact_index(model, ad["fact"]["type"]), new, fact_id)
    write_external(graph, model, external_nodes(index, list(edges.values())))
    create_edges(graph, list(edges.values()))
    drop_orphan_external(graph, source)
    if any(e.get("create") for e in ad["entities"].values()):
        drop_missing_created(graph, source, index.touched.get(source, ()))
    computations.mark(facts, "source", ontology, detail=source, version=model.version)
    return {"source": source, "edges": len(edges), "facts": count,
            "pending": {k: len(v) for k, v in pending.items()}}


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--source-dir", default="data/synthetic")
    p.add_argument("--ontology", default=None, help="ontology directory (default: ontology/)")
    p.add_argument("--source", default=None, help="reprocesses only this source")
    p.add_argument("--crown-jewels", action="store_true", help="redoes only the crown jewels (crown_jewels.yaml)")
    args = p.parse_args()
    if args.crown_jewels:
        result = load_crown_jewels(Graph(), args.ontology)
        computations.mark(Facts(), "crown_jewels", args.ontology)
        print(json.dumps(result, ensure_ascii=False, indent=1))
        return 0
    if args.source:
        print(json.dumps(reload_source(args.source, ontology=args.ontology), ensure_ascii=False, indent=1))
        return 0
    summary = load(args.source_dir, ontology=args.ontology)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if summary["consistent"] else 1


if __name__ == "__main__":
    sys.exit(main())
