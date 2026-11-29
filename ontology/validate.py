#!/usr/bin/env python3
"""Validates the ontology, the investigation patterns, the source adapters and the proposals.

Two layers, as for the ontology file (ontology/language.py):

1. Shape: every file against its grammar in ontology/grammar/.
2. Meaning, against the resolved ontology (ontology/model.py): each hop of a
   pattern matches a declared relationship, starts from an earlier hop and
   chains compatible types; each adapter only uses known types,
   relationships and normalizations.

Every function accepts the ontology directory; the default is this directory.
The proposals are read from proposals/ next to the ontology directory.

Usage: python3 ontology/validate.py [directory]
"""
import sys
from pathlib import Path


try:
    from ontology import language, model as ontology_model, normalizations
except ImportError:  # run as a script: python3 ontology/validate.py
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from ontology import language, model as ontology_model, normalizations

ROOT = Path(__file__).resolve().parent


def _dir(directory):
    return Path(directory) if directory else ROOT


def load_model(directory=None):
    """The resolved ontology. Raises language.LanguageError when the file is not valid."""
    return ontology_model.load(_dir(directory))


def load_pattern(technique, directory=None):
    return language.read(_dir(directory) / "patterns" / f"{technique}.yaml", "pattern")


def load_adapters(directory=None):
    """{source: adapter} read from adapters/*.yaml, each checked against its grammar."""
    adapters = {}
    for path in sorted((_dir(directory) / "adapters").glob("*.yaml")):
        ad = language.read(path, "adapter")
        adapters[ad["source"]] = ad
    return adapters


def as_list(value):
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def sides(hop):
    """(start type, end type) of a hop, according to its direction."""
    if hop.get("direction", "forward") == "reverse":
        return hop.get("to"), hop.get("from")
    return hop.get("from"), hop.get("to")


def validate_pattern(model, pattern, file_name):
    """Grammar errors of the pattern or, when there are none, its meaning errors."""
    shape = language.check_shape(pattern, "pattern")
    if shape:
        return [f"{file_name}: {e}" for e in shape]
    errors = []
    start = pattern["start_type"]
    if start not in model.types:
        return [f"{file_name}: unknown start_type {start}"]
    arrival = {"start": start}  # hop id -> type the hop arrives at

    def check_relationship(where, hop, section):
        rel = model.relationships.get(hop["relationship"])
        if rel is None:
            errors.append(f"{where}: unknown relationship {hop['relationship']}")
            return False
        ok = True
        for side, allowed in (("from", rel.sources), ("to", rel.targets)):
            type_ = hop[side]
            if type_ not in model.types:
                errors.append(f"{where}: unknown type {type_}")
                ok = False
            elif not model.compatible(type_, allowed):
                errors.append(f"{where}: {type_} is not allowed in '{side}' of {rel.name} "
                              f"(allowed: {', '.join(allowed)})")
                ok = False
        if (section == "facts") != (rel.storage == "facts"):
            errors.append(f"{where}: {rel.name} is in the wrong section ({section})")
            ok = False
        return ok

    for hop in pattern["hops"]:
        where = f"{file_name}: hops.{hop['id']}"
        if not check_relationship(where, hop, "hops"):
            continue
        departure, destination = sides(hop)
        for origin in as_list(hop["starts_from"]):
            if origin not in arrival:
                errors.append(f"{where}: starts_from points to a nonexistent or later hop: {origin}")
            elif not model.same_lineage(departure, arrival[origin]):
                errors.append(f"{where}: starts from {departure}, but '{origin}' arrives at {arrival[origin]}")
        if hop["id"] in arrival:
            errors.append(f"{where}: repeated id")
        arrival[hop["id"]] = destination

    for fact in pattern.get("facts") or []:
        where = f"{file_name}: facts.{fact['id']}"
        if not check_relationship(where, fact, "facts"):
            continue
        target = fact["target"]
        if target not in arrival:
            errors.append(f"{where}: target points to a nonexistent hop: {target}")
        elif not model.same_lineage(fact["to"], arrival[target]):
            errors.append(f"{where}: looks for {fact['to']}, but '{target}' arrives at {arrival[target]}")
    return errors


def validate_adapter(model, ad, file_name):
    """Grammar errors of the adapter or, when there are none, its meaning errors:
    types, relationships, normalizations and local names."""
    shape = language.check_shape(ad, "adapter")
    if shape:
        return [f"{file_name}: {e}" for e in shape]
    errors = []
    entities = ad["entities"]
    for local, ent in entities.items():
        where = f"{file_name}: entities.{local} (field {ent['field']})"
        type_ = ent["type"]
        if type_ not in model.types:
            errors.append(f"{where}: unknown type {type_}")
        elif not model.is_graph_entity(type_):
            errors.append(f"{where}: {type_} is not a graph entity")
        norm = ent["normalization"]
        if norm["value"] not in normalizations.VALUE:
            errors.append(f"{where}: unknown value normalization {norm['value']}")
        if norm["key"] not in normalizations.KEY:
            errors.append(f"{where}: unknown key normalization {norm['key']}")
    fact = ad.get("fact")
    if fact:
        type_ = fact["type"]
        if type_ not in model.types:
            errors.append(f"{file_name}: unknown fact.type {type_}")
        elif not model.is_fact(type_):
            errors.append(f"{file_name}: fact.type {type_} is not a fact type")
        for local in as_list(fact["target"]):
            if local not in entities:
                errors.append(f"{file_name}: fact.target names a nonexistent entity {local}")
    ids = set()
    for rule in ad["relationships"]:
        where = f"{file_name}: relationships.{rule['id']}"
        if rule["id"] in ids:
            errors.append(f"{where}: repeated id")
        ids.add(rule["id"])
        rel = model.relationships.get(rule["relationship"])
        if rel is None:
            errors.append(f"{where}: unknown relationship {rule['relationship']}")
            continue
        if rel.storage == "facts":
            errors.append(f"{where}: {rel.name} is a facts relationship and does not become an edge")
        for side, allowed in (("from", rel.sources), ("to", rel.targets)):
            local = rule[side]
            if local not in entities:
                errors.append(f"{where}: {side} names a nonexistent entity {local}")
                continue
            type_ = entities[local]["type"]
            if type_ in model.types and not model.compatible(type_, allowed):
                errors.append(f"{where}: {type_} is not allowed in '{side}' of {rel.name} "
                              f"(allowed: {', '.join(allowed)})")
    return errors


def validate_proposal(proposal, file_name):
    """Grammar errors of a proposal."""
    return [f"{file_name}: {e}" for e in language.check_shape(proposal, "proposal")]


def _read_yaml(path, errors):
    try:
        return language.load_yaml(path.read_text(encoding="utf-8"))
    except language.LanguageError as error:
        errors += [f"{path.name}: {e}" for e in error.errors]
        return None


def validate_all(directory=None, proposals_dir=None):
    """(model or None, pattern paths, errors) for the ontology directory and the proposals."""
    root = _dir(directory)
    path = root / "ontology.yaml"
    _, errors = language.check_text(path.read_text(encoding="utf-8"), "ontology")
    errors = [f"ontology.yaml: {e}" for e in errors]
    patterns = sorted((root / "patterns").glob("*.yaml"))
    if errors:
        return None, patterns, errors
    model = load_model(root)
    for path in patterns:
        pattern = _read_yaml(path, errors)
        if pattern is not None:
            errors += validate_pattern(model, pattern, path.name)
    for path in sorted((root / "adapters").glob("*.yaml")):
        ad = _read_yaml(path, errors)
        if ad is not None:
            errors += validate_adapter(model, ad, f"adapters/{path.name}")
    proposals = Path(proposals_dir) if proposals_dir else root.parent / "proposals"
    for path in sorted(proposals.glob("*/*.yaml")):
        proposal = _read_yaml(path, errors)
        if proposal is not None:
            errors += validate_proposal(proposal, f"proposals/{path.parent.name}/{path.name}")
    return model, patterns, errors


def main():
    directory = sys.argv[1] if len(sys.argv) > 1 else None
    model, patterns, errors = validate_all(directory)
    if errors:
        print("\n".join(errors))
        return 1
    n_ad = len(list((_dir(directory) / "adapters").glob("*.yaml")))
    print(f"ok: {len(model.types)} types, {len(model.relationships)} relationships, "
          f"{len(patterns)} pattern(s), {n_ad} adapter(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
