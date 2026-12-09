"""Attack paths: from the internet to the crown jewels (openspec/changes/attack-paths).

The shape of a path is the pattern ontology/patterns/CAMINHO-ATAQUE.yaml, so it changes by
edit proposal and is tested by cases like the other patterns. This module:

  1. runs the pattern from the internet node, at the given time and with the given proposal;
  2. rebuilds each chain from the "from" of the traversal rows:
       internet -EXPOSES-> entry point -ROUTES_TO-> compute   (or internet -EXPOSES-> compute)
       -USES_IDENTITY-> identity [-CAN_ASSUME*-> identity] -ACCESSES-> resource
     or internet -EXPOSES-> data store, in one step;
  3. keeps the chains that end at a resource designated by a crown jewel of the ontology in use
     (crown_jewels.yaml of the folder, so a declaration under trial counts without writing anything);
     with, optionally, one lateral step: compute -CONNECTS_TO-> compute seen in the window of the
     pattern, after which the identity of the second compute is followed;
  4. marks the exposed compute exploitable from the open findings on it, its image and its code
     (and the second compute of a lateral step, for the lateral factor);
  5. gives each path a priority from the weights in attack_paths.yaml, with the factors.

Read only. The list is cut at a limit, with the total.
"""
from pathlib import Path

import yaml

from context import crown_jewels as declarations
from context import tools as investigation
from ontology import validate

PATTERN = "CAMINHO-ATAQUE"
INTERNET = "internet"
MAX_PATHS = 200
FACT_LIMIT = 500
WEIGHTS_FILE = Path(__file__).resolve().parent / "attack_paths.yaml"


def weights():
    return yaml.safe_load(WEIGHTS_FILE.read_text(encoding="utf-8"))


def node_view(node):
    return {k: node.get(k) for k in ("id", "type", "name", "kind") if node.get(k) is not None}


def edge_view(relationship, edge):
    keep = ("source", "since", "until", "port", "protocol", "opened_by", "level", "flows", "bytes", "load_state",
            "proposal")
    return {"relationship": relationship, **{k: edge[k] for k in keep if edge and edge.get(k) is not None}}


def exploitable_findings(found_by_target, targets):
    """Open findings on the targets that make a step exploitable: a public exploit, or critical."""
    out = []
    for target in targets:
        for d in found_by_target.get(target, []):
            c, v = d.get("context") or {}, d.get("vulnerability") or {}
            severity = v.get("severity") or d.get("severity")
            if c.get("public_exploit") or severity == "critical":
                out.append({"id": c.get("id"), "title": d.get("title"), "severity": severity,
                            "public_exploit": bool(c.get("public_exploit")), "target": target})
    return sorted(out, key=lambda f: (not f["public_exploit"], f["severity"] != "critical", f["id"]))


def score(w, exposure, exploit, impact, access, lateral="direct"):
    factors = {"exposure": w["exposure"][exposure], "exploitability": w["exploitability"][exploit],
               "impact": w["impact"][impact], "access": w["access"][access], "lateral": w["lateral"][lateral]}
    value = 100
    for f in factors.values():
        value *= f
    return round(value), factors


def highest_impact(declaration):
    order = ["high", "medium", "low"]
    return min(declaration["impact"].values(), key=order.index)


def jewels_in_use(graph, ontology=None, base=None):
    """[{declaration, targets, missing, in_trial}] for the ontology folder in use, marking what it
    declares beyond the folder in force (base; an edit under trial brings its own folder)."""
    base = Path(base or validate.ROOT)
    found = declarations.read(ontology or base)
    resolved, missing = declarations.resolve(graph, found)
    edited = bool(ontology) and Path(ontology).resolve() != base.resolve()
    in_force = {k: set(v) for k, v in declarations.resolve(graph, declarations.read(base))[0].items()} if edited else {}
    out = []
    for d in found:
        targets = resolved[d["id"]]
        out.append({"id": d["id"], "node_id": declarations.node_id(d), "name": d["name"], "reason": d["reason"].strip(),
                    "owner": d.get("owner"), "impact": d["impact"], "targets": targets,
                    "missing": [m["target"] for m in missing if m["crown_jewel"] == d["id"]],
                    "in_trial": edited and bool(set(targets) - in_force.get(d["id"], set()))})
    return out


def rebuild(traversal):
    """Chains from the traversal rows, before the crown jewels and the facts are looked at."""
    rows = lambda hop: traversal.get(hop, [])
    by_from = {}
    for hop in ("routed", "lateral", "image", "repository", "identity", "assumable", "reach"):
        for r in rows(hop):
            by_from.setdefault((hop, r["from"]), []).append(r)

    starts = []  # (steps up to the compute, exposure kind, compute id)
    for e in rows("entry"):
        for r in by_from.get(("routed", e["node"]["id"]), []):
            starts.append(([(e["node"], edge_view("EXPOSES", e["edge"])), (r["node"], edge_view("ROUTES_TO", r["edge"]))],
                           e["node"].get("kind") or "load_balancer", r["node"]["id"]))
    for c in rows("exposed_compute"):
        starts.append(([(c["node"], edge_view("EXPOSES", c["edge"]))], "public_ip", c["node"]["id"]))

    def what_runs(compute):
        image = [r["node"]["id"] for r in by_from.get(("image", compute), [])]
        return [compute, *image, *(r["node"]["id"] for i in image for r in by_from.get(("repository", i), []))]

    chains = []
    for steps, exposure, compute in starts:
        # Direct, and with one lateral step to another compute the exposed one talked to (never itself).
        variants = [(steps, compute, None)] + [
            (steps + [(c["node"], edge_view("CONNECTS_TO", c["edge"]))], c["node"]["id"],
             {"compute": c["node"]["id"], "exploit_targets": what_runs(c["node"]["id"])})
            for c in by_from.get(("lateral", compute), []) if c["node"]["id"] != compute]
        for before, acting, lateral in variants:
            for u in by_from.get(("identity", acting), []):
                identity = u["node"]["id"]
                via = [([], identity)] + [
                    ([(a["node"], {**edge_view("CAN_ASSUME", a["edge"]), "depth": a.get("depth", 1)})], a["node"]["id"])
                    for a in by_from.get(("assumable", identity), [])]
                for assumed, last in via:
                    for acc in by_from.get(("reach", last), []):
                        chains.append({
                            "steps": before + [(u["node"], edge_view("USES_IDENTITY", u["edge"]))] + assumed
                                     + [(acc["node"], edge_view("ACCESSES", acc["edge"]))],
                            "exposure": exposure, "compute": compute, "exploit_targets": what_runs(compute),
                            "lateral": lateral, "target": acc["node"]["id"],
                            "access": (acc["edge"] or {}).get("level") or "read"})
    for d in rows("exposed_data"):
        chains.append({"steps": [(d["node"], edge_view("EXPOSES", d["edge"]))], "exposure": "data", "compute": None,
                       "exploit_targets": [], "lateral": None, "target": d["node"]["id"], "access": "data"})
    return chains


def attack_paths(graph, facts, at=None, proposal=None, ontology=None, crown_jewel=None, through=None,
                 limit=MAX_PATHS, base_ontology=None):
    """{paths, total, omitted, crown_jewels, weights}.

    ontology: the folder in use (an edit under trial brings its own); base_ontology: the folder in force,
    to tell what is under trial (default: ontology/). through: only the paths that pass by one of these IDs.
    """
    ontology = ontology or base_ontology
    w = weights()
    model = validate.load_model(ontology)
    pattern = validate.load_pattern(PATTERN, ontology)
    jewels = jewels_in_use(graph, ontology, base_ontology)
    designated = {}
    for j in jewels:
        if crown_jewel and j["id"] != crown_jewel:
            continue
        for t in j["targets"]:
            designated.setdefault(t, []).append(j)

    traversal = investigation.traverse(graph, pattern, [INTERNET], at, proposal=proposal)
    found, _ = investigation.search_facts_with_totals(facts, model, pattern, traversal, limit=FACT_LIMIT,
                                                       proposal=proposal, at=at)
    by_target = {}
    for docs in found.values():
        for d in docs:
            by_target.setdefault(((d.get("context") or {}).get("target") or {}).get("id"), []).append(d)

    internet = {"id": INTERNET, "type": "Internet", "name": "internet"}
    paths = []
    for chain in rebuild(traversal):
        for jewel in designated.get(chain["target"], []):
            findings = exploitable_findings(by_target, chain["exploit_targets"])
            if chain["exposure"] == "data":
                exploit = "data"
            elif any(f["public_exploit"] for f in findings):
                exploit = "public_exploit"
            else:
                exploit = "critical" if findings else "none"
            lateral_findings, lateral = [], "direct"
            if chain["lateral"]:
                lateral_findings = exploitable_findings(by_target, chain["lateral"]["exploit_targets"])
                lateral = ("public_exploit" if any(f["public_exploit"] for f in lateral_findings)
                           else "critical" if lateral_findings else "none")
            priority, factors = score(w, chain["exposure"], exploit, highest_impact(jewel), chain["access"], lateral)
            steps = [{"node": internet, "edge": None}] + [{"node": node_view(n), "edge": e} for n, e in chain["steps"]]
            ids = [s["node"]["id"] for s in steps]
            if through and not set(through) & set(ids):
                continue
            paths.append({
                "id": "|".join(ids) + f"|{jewel['id']}", "priority": priority, "factors": factors,
                "exposure": chain["exposure"], "exploitability": exploit,
                "potential": exploit == "none", "exploitable_by": findings,
                "lateral": bool(chain["lateral"]), "lateral_exploitability": None if lateral == "direct" else lateral,
                "lateral_exploitable_by": lateral_findings,
                "crown_jewel": {k: jewel[k] for k in ("id", "name", "impact", "in_trial")},
                "access": chain["access"], "steps": steps})
    paths.sort(key=lambda p: (-p["priority"], p["id"]))
    return {"paths": paths[:limit], "total": len(paths), "omitted": max(0, len(paths) - limit),
            "crown_jewels": jewels, "weights": w, "at": at, "proposal": proposal}
