"""Investigates an observable following an ATT&CK pattern and prints the report.

The report is built by code, without a language model: it shows the context
the agent would receive, with the source and the origin level of every fact.

Usage:
  python3 -m context.investigate --ip 10.20.3.17 --at 2026-11-20T03:12:00Z --scope pagamentos-prod
"""
import argparse
import json
import sys

from context.stores import Facts, Graph
from context.tools import resolve_observable, search_facts, traverse
from ontology import validate

OMITTED_PROPERTIES = {"id", "tipo", "nome", "sintetico", "valor", "escopo_nome"}

# Labels for the edge properties shown in the report.
EDGE_LABELS = {"nivel": "level", "nivel_de_origem": "origin level", "pod": "pod", "rede": "network"}


def investigate(value, at, scope=None, network=None, technique="T1071", graph=None, facts=None, proposal=None):
    """Returns a dictionary with candidates, traversal, facts and query counts."""
    onto = validate.load_ontology()
    pattern = validate.load_pattern(technique)
    graph, facts = graph or Graph(), facts or Facts()

    candidates = resolve_observable(graph, pattern["parte_de"], value, at, scope, network, proposal)
    out = {"technique": technique, "pattern": pattern, "observable": value, "at": at,
           "scope": scope, "network": network, "candidates": candidates, "traversal": {}, "facts": {}}
    if len(candidates) == 1:
        # An address is unique in its network, so the traversal starts from it and the
        # time filter picks the resource. For the other types, it starts from the entity itself.
        start = [candidates[0].get("endereco") or candidates[0]["id"]]
        out["traversal"] = traverse(graph, pattern, start, at, proposal=proposal)
        out["facts"] = search_facts(facts, onto, pattern, out["traversal"], proposal=proposal)
    out["queries"] = {"graph": graph.queries, "elasticsearch": facts.queries}
    return out


def _details(props):
    return ", ".join(f"{k}: {v}" for k, v in sorted(props.items())
                     if k not in OMITTED_PROPERTIES and v is not None)


def _node_line(row):
    node, edge = row["no"], row["aresta"]
    parts = [f"**{node.get('nome') or node['id']}** ({node['tipo']})"]
    if _details(node):
        parts.append(_details(node))
    origin = [f"source: {edge.get('fonte')}"]
    for key in ("nivel", "nivel_de_origem", "pod", "rede"):
        if edge.get(key):
            origin.append(f"{EDGE_LABELS[key]}: {edge[key]}")
    if edge.get("ate") or edge.get("pod"):
        origin.append(f"valid from {edge.get('desde')} until {edge.get('ate') or 'now'}")
    if row["profundidade"] > 1:
        origin.append(f"{row['profundidade']} hops away")
    return f"- {' · '.join(parts)}\n  `{node['id']}`\n  _{'; '.join(origin)}_"


def _fact_line(doc):
    c = doc["contexto"]
    if c["tipo"] == "Incidente":
        return (f"- **{c['id']}** {doc['titulo']} ({doc['tecnica']}, {doc['@timestamp'][:10]})\n"
                f"  Resolution: {doc['resolucao']}")
    if c["tipo"] == "Risco":
        return f"- **{c['id']}** {doc['titulo']} (severity {doc['severidade']})"
    extras = [doc["vulnerability"]["severity"], doc["event"]["dataset"]]
    if doc["vulnerability"].get("id"):
        extras.append(doc["vulnerability"]["id"])
    if c.get("exploit_publico"):
        extras.append("public exploit")
    if c.get("corrigido_na_versao"):
        extras.append(f"fixed in version {c['corrigido_na_versao']}")
    return f"- **{c['id']}** {doc['titulo']} ({', '.join(extras)})\n  target: {c['alvo'].get('nome')}"


def report(r):
    pattern = r["pattern"]
    lines = [f"# Investigation {r['technique']}: {pattern['nome']}", "",
             f"Observable: `{r['observable']}` at {r['at']}"
             + (f", given scope: {r['scope']}" if r["scope"] else "")
             + (f", given network: {r['network']}" if r["network"] else ""), ""]
    if not r["candidates"]:
        lines += ["**No entity found for this observable at this time.**",
                  "Next step: check the time of the alert or query the network logs."]
        return "\n".join(lines)
    if len(r["candidates"]) > 1:
        lines += ["**Ambiguous observable.** More than one resource had this value at that time. "
                  "Give the scope (`--scope`) or the network (`--network`) of the alert to continue.", ""]
        for c in r["candidates"]:
            lines.append(f"- **{c['nome']}** ({c['tipo']}) in {c.get('escopo')} [{c.get('cloud')}], "
                         f"network {c.get('rede')}\n  `{c['id']}`")
        return "\n".join(lines)

    if r["candidates"][0].get("rede"):
        lines += [f"Address resolved in network `{r['candidates'][0]['rede']}`.", ""]
    gaps = []
    lines += ["## Graph traversal", ""]
    for hop in pattern["saltos"]:
        found = r["traversal"].get(hop["id"], [])
        lines.append(f"### {hop['pergunta']}")
        if found:
            lines += [_node_line(l) for l in found]
            for l in found:
                level = l["aresta"].get("nivel_de_origem")
                # Project or account is the level at which the spreadsheet is reliable; above that it is a guess.
                if level in ("agrupador", "organizacao"):
                    gaps.append(f"{hop['id']}: answer inherited from level '{level}', confirm it.")
        else:
            lines.append("- nothing found")
            gaps.append(f"{hop['id']}: no answer in the graph ({hop['pergunta']})")
        lines.append("")

    lines += ["## Facts in Elasticsearch", ""]
    for fact in pattern.get("fatos") or []:
        docs = r["facts"].get(fact["id"], [])
        lines.append(f"### {fact['id'].replace('_', ' ')} ({len(docs)})")
        lines += [_fact_line(d) for d in docs] or ["- none"]
        lines.append("")

    lines += ["## Gaps and caveats", ""]
    lines += [f"- {l}" for l in gaps] or ["- none"]
    lines += ["", "## To query live in SecOps", ""]
    lines += [f"- {a}" for a in pattern.get("atividade") or []]
    lines += ["", f"_Queries: {r['queries']['graph']} to the graph, "
                  f"{r['queries']['elasticsearch']} to Elasticsearch._"]
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--ip", required=True)
    p.add_argument("--at", required=True, help="instant in UTC, such as 2026-11-20T03:12:00Z")
    p.add_argument("--scope", help="name or id of the alert's account or project, to disambiguate")
    p.add_argument("--network", help="network (VPC, VNet) of the address, to disambiguate")
    p.add_argument("--technique", default="T1071")
    p.add_argument("--proposal", help="ID of a proposal under trial, to see the result with it")
    p.add_argument("--json", action="store_true", help="prints the raw result as JSON")
    args = p.parse_args()
    r = investigate(args.ip, args.at, scope=args.scope, network=args.network, technique=args.technique,
                    proposal=args.proposal)
    print(json.dumps(r, ensure_ascii=False, indent=1) if args.json else report(r))
    return 0 if len(r["candidates"]) == 1 else 2


if __name__ == "__main__":
    sys.exit(main())
