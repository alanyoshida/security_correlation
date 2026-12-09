"""Network flows: facts, external endpoints and summarised connections (openspec/changes/network-flows).

A flow record names addresses, not resources. Its source is the resource that held the source address,
in the record's network, at the start of the flow (HAS_ADDRESS in force): the same reasoning as the
traversal, so an address reassigned later never inherits the flows of its previous holder. This is a
load step of its own and not a COGL adapter, because adapters resolve an entity by a field and a key,
without time.

  build(graph, records, model_version)  ({flow docs}, [external nodes], [CONNECTS_TO edges], summary)

A destination in a known network resolves the same way; a destination that is not a private address
and not in any known network becomes an ExternalEndpoint ("external:<ip>"). Each source, destination,
port and protocol becomes one CONNECTS_TO edge with the first and last flow as since and until.
"""
import ipaddress

SOURCE = "vpc_flow"


# Internal address space (RFC 1918, carrier-grade NAT, loopback, link-local, unique local). Not
# ipaddress.is_private, which also counts the documentation ranges (203.0.113.0/24 and others).
INTERNAL = [ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10",
                                              "127.0.0.0/8", "169.254.0.0/16", "fc00::/7", "fe80::/10")]


def private(ip):
    try:
        address = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return any(address in n for n in INTERNAL if n.version == address.version)


class Holders:
    """Who held each address of the graph, and when (HAS_ADDRESS edges, including closed ones)."""

    def __init__(self, graph, addresses):
        self.by_address = {}
        if addresses:
            for r in graph.cypher(
                    "MATCH (res:Entity:Resource)-[h:HAS_ADDRESS]->(a:Entity:NetworkAddress) WHERE a.id IN $ids "
                    "AND h.load_state IS NULL RETURN a.id AS address, res.id AS resource, res.type AS type, "
                    "h.since AS since, h.until AS until", ids=sorted(addresses)):
                self.by_address.setdefault(r["address"], []).append(r)
        self.known = set(addresses) & set(self.by_address)

    def at(self, address, instant):
        for r in self.by_address.get(address, []):
            if r["since"] <= instant and (r["until"] is None or r["until"] > instant):
                return r
        return None


def build(graph, records, model_version):
    """The flow facts, the external endpoints and the summarised edges of the records."""
    addresses = {f"{r['network']}/{ip}" for r in records for ip in (r["src_ip"], r["dst_ip"])}
    holders = Holders(graph, addresses)
    docs, external, edges = [], {}, {}
    orphans, internal_unknown = [], 0
    for r in records:
        start = r["start"]
        src = holders.at(f"{r['network']}/{r['src_ip']}", start)
        dst_address = f"{r['network']}/{r['dst_ip']}"
        dst = holders.at(dst_address, start)
        if dst:
            peer = {"id": dst["resource"], "type": dst["type"]}
        elif dst_address in holders.known or private(r["dst_ip"]):
            peer, internal_unknown = None, internal_unknown + 1  # internal, but nobody held it then
        else:
            pid = f"external:{r['dst_ip']}"
            external.setdefault(pid, {"id": pid, "type": "ExternalEndpoint",
                                      "props": {"name": r["dst_ip"], "value": r["dst_ip"], "kind": "ip",
                                                "type": "ExternalEndpoint"}})
            peer = {"id": pid, "type": "ExternalEndpoint"}
        context = {"id": r["flow_id"], "type": "NetworkFlow", "source": SOURCE, **(
            {"target": {"id": src["resource"], "type": src["type"]}} if src else {})}
        if r.get("synthetic"):
            context["synthetic"] = True
        docs.append({
            "@timestamp": start, "title": f"{r['src_ip']} → {r['dst_ip']}:{r['dst_port']}/{r['protocol']}",
            "context": context,
            "flow": {k: r[k] for k in ("network", "src_ip", "src_port", "dst_ip", "dst_port", "protocol", "bytes",
                                       "packets", "start", "end", "action") if k in r},
            **({"destination": peer} if peer else {})})
        if not src:
            orphans.append(r["flow_id"])
            continue
        if not peer:
            continue
        key = (src["resource"], peer["id"], str(r["dst_port"]), r["protocol"])
        e = edges.get(key)
        if e is None:
            edges[key] = {"from": key[0], "relationship": "CONNECTS_TO", "to": key[1], "props": {
                "source": SOURCE, "since": start, "until": r["end"], "port": key[2], "protocol": key[3],
                "bytes": r.get("bytes") or 0, "flows": 1, "ontology_version": model_version}}
        else:
            p = e["props"]
            p["since"], p["until"] = min(p["since"], start), max(p["until"], r["end"])
            p["bytes"] += r.get("bytes") or 0
            p["flows"] += 1
    used = {e["to"] for e in edges.values()}
    external = {k: v for k, v in external.items() if k in used}  # a node only for a destination of some edge
    summary = {"flows": len(docs), "without_source": len(orphans), "orphan_ids": orphans,
               "internal_without_holder": internal_unknown, "external_endpoints": len(external),
               "connections": len(edges)}
    return docs, list(external.values()), list(edges.values()), summary


def write_graph(graph, model, external, edges):
    """Replaces the CONNECTS_TO edges of the flow source and adds the external endpoints."""
    from context.load import create_edges
    from context.search_index import SEARCH_SET
    graph.cypher("MATCH (:Entity)-[r:CONNECTS_TO]->(:Entity) WHERE r.source = $source DELETE r", source=SOURCE)
    graph.cypher("MATCH (n:Entity:ExternalEndpoint) WHERE NOT (n)--() DETACH DELETE n")
    if external:
        labels = ":".join(f"`{t}`" for t in model.ancestors("ExternalEndpoint"))
        graph.cypher(f"UNWIND $rows AS l MERGE (n:Entity {{id: l.id}}) SET n += l.props SET n:{labels} {SEARCH_SET}",
                     rows=[{"id": n["id"], "props": n["props"]} for n in external])
    create_edges(graph, edges)
