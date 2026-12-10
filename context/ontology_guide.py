"""A guide to the ontology for the agents, generated from the declarations (openspec/changes/ontology-grounded-agents).

The agents query Neo4j and Elasticsearch themselves; the guide tells them, from ontology.yaml, the
patterns and the crown jewels, what exists, where it lives and how to ask for it:

  - the two stores and the conventions of each (labels, edge validity, the link from a fact to the graph);
  - every type, with its description, key and attributes;
  - every relationship with the way to query it: a Cypher pattern for the graph, the index and the
    link field for the facts;
  - the fields of each fact index that can be filtered and aggregated;
  - the investigation patterns, with the question of each hop;
  - the crown jewels declared.

guide(ontology_dir) is cached by the folder and the modification time of its files, so an approval or
an edit under trial (its own folder) gives a new guide.
"""
from functools import lru_cache
from pathlib import Path

from ontology import validate


def _signature(folder):
    folder = Path(folder)
    files = [folder / "ontology.yaml", folder / "crown_jewels.yaml", *sorted((folder / "patterns").glob("*.yaml"))]
    return tuple((str(p), p.stat().st_mtime_ns) for p in files if p.exists())


def guide(ontology_dir=None):
    folder = Path(ontology_dir or validate.ROOT)
    return _cached(str(folder), _signature(folder))


def _flatten(properties, prefix=""):
    """(field, type) of a mapping's properties, recursively."""
    out = []
    for name, spec in properties.items():
        path = f"{prefix}{name}"
        if "properties" in spec:
            out += _flatten(spec["properties"], path + ".")
        else:
            out.append((path, spec.get("type", "object")))
    return out


def fact_fields():
    """The fields mapped explicitly in the fact indices (the others are text: filter with match only)."""
    from context.load import FACTS_MAPPING
    return _flatten(FACTS_MAPPING["properties"])


def _first_paragraph(text):
    return " ".join((text or "").split())


@lru_cache(maxsize=16)
def _cached(folder, _signature):
    from context import crown_jewels
    m = validate.load_model(folder)
    lines = ["# Ontology guide (generated from the declarations; the source of truth for names)", ""]
    lines += [
        "## Stores",
        "- **Graph (Neo4j)**: entities and relationships. Every node has the label `Entity` plus its type and the "
        "type's ancestors (a Workload is `:Entity:Workload:Compute:Resource`), and the properties `id` and `name`. "
        "Every relationship has `source`, `since` and `until` (empty while in force): to ask for a moment, keep "
        "`r.since <= $at AND (r.until IS NULL OR r.until > $at)`. Data under trial has `load_state` and `proposal`.",
        "- **Facts (Elasticsearch)**: high-volume documents (findings, incidents, risks, flows), one index per fact "
        "root. A fact points at its graph entity with `context.target.id` (= the entity's `id`); `context.type`, "
        "`context.state` and `context.id` are keywords. Use the fact relationships below to know which index.",
        "- **Events (security events source)**: processes, connections, logins and resource accesses, read live "
        "and never copied, only with the tool `search_events` (entity IDs already found, a window of at most 7 "
        "days). The `activity` section of a pattern says what to look for in them.",
        "",
        "## Types",
    ]
    for t in m.types.values():
        storage = t.storage or "graph"
        parts = [f"- **{t.name}**" + (f" (is a {t.parent})" if t.parent else "") + ("; abstract" if t.abstract else "")
                 + f"; {storage}" + (f", index `{m.index_of(t.name)}`" if storage == "facts" else "")]
        if t.attributes:
            parts.append(f"attributes: {', '.join(sorted(t.attributes))}")
        if t.description:
            parts.append(_first_paragraph(t.description))
        lines.append(" — ".join(parts))
    lines += ["", "## Relationships (how to query each one)"]
    for r in m.relationships.values():
        attrs = sorted(r.attributes or {})
        sources, targets = "|".join(r.sources), "|".join(r.targets)
        if r.storage == "facts":
            roots = sorted({m.root(s) for s in r.sources})
            indices = ", ".join(f"`{m.index_of(x)}`" for x in roots)
            kinds = sorted({d for s in r.sources for d in m.descendants(s) if not m.types[d].abstract})
            how = (f"fact, not an edge: documents in {indices} with `context.type` in {kinds}, linked by "
                   f"`context.target.id` to the id of a {targets}")
        else:
            how = f"`(:{r.sources[0]})-[:{r.name}]->(:{r.targets[0]})`" + (
                f" (from {sources} to {targets})" if len(r.sources) > 1 or len(r.targets) > 1 else "")
            if r.transitive:
                how += "; transitive (use a variable length, e.g. *1..5)"
        lines.append(f"- **{r.name}**: {how}" + (f"; edge attributes: {', '.join(attrs)}" if attrs else "")
                     + (f". {_first_paragraph(r.description)}" if r.description else ""))
    lines += ["", "## Fact fields that filter and aggregate (keyword, number or date)"]
    lines.append(", ".join(f"`{f}`" for f, kind in fact_fields() if kind != "text")
                 + ". Fields not listed are text: use them in `match`, never in `term` or an aggregation.")
    lines += ["", "## Investigation patterns (prefer them: traverse runs one hop per relationship)"]
    for path in sorted((Path(folder) / "patterns").glob("*.yaml")):
        p = validate.load_pattern(path.stem, folder)
        hops = "; ".join(f"{h['id']} ({h['relationship']}): {h.get('question') or ''}" for h in p["hops"])
        lines.append(f"- **{p['technique']}** — {p.get('name') or ''}; starts at {p['start_type']}. Hops: {hops}")
    jewels = crown_jewels.read(folder)
    if jewels:
        lines += ["", "## Crown jewels (CrownJewel nodes, DESIGNATES the resources that hold them)"]
        lines += [f"- **{j['name']}** (`crown-jewel:{j['id']}`): {_first_paragraph(j['reason'])}" for j in jewels]
    return "\n".join(lines) + "\n"


def closest(name, known):
    """The known name closest to a wrong one, or None. Names that share the first word (USES_ROLE and
    USES_IDENTITY) come first: the verb says more than the spelling."""
    import difflib
    head = name.split("_")[0].lower()
    same = sorted(k for k in known if k.split("_")[0].lower() == head and k != name)
    pool, cutoff = (same, 0.0) if same and "_" in name else (sorted(known), 0.6)
    found = difflib.get_close_matches(name, pool, n=1, cutoff=cutoff)
    return found[0] if found else None


def type_names(model):
    return set(model.types) | {"Entity"}


def relationship_names(model):
    return set(model.relationships)
