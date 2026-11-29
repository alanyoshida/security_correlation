"""Meaning checks of adapters and patterns against the resolved ontology, and the
validation of a whole ontology folder (ontology.yaml, adapters/, patterns/).

Each check first runs the grammar of the file; meaning is checked only when the
shape is right. Errors are strings in the form "file: element: reason".
"""
from pathlib import Path

from cogl import language, model as ontology_model, normalizations


def load_pattern(technique, directory):
    return language.read(Path(directory) / "patterns" / f"{technique}.yaml", "pattern")


def load_adapters(directory):
    """{source: adapter} read from adapters/*.yaml, each checked against its grammar."""
    adapters = {}
    for path in sorted((Path(directory) / "adapters").glob("*.yaml")):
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


def read_yaml(path, errors):
    """Parsed file, or None after adding its YAML errors to `errors`."""
    try:
        return language.load_yaml(path.read_text(encoding="utf-8"))
    except language.LanguageError as error:
        errors += [f"{path.name}: {e}" for e in error.errors]
        return None


def validate_folder(directory):
    """(model or None, pattern paths, adapter paths, errors) for an ontology folder."""
    root = Path(directory)
    _, found = language.check_text((root / "ontology.yaml").read_text(encoding="utf-8"), "ontology")
    errors = [f"ontology.yaml: {e}" for e in found]
    patterns = sorted((root / "patterns").glob("*.yaml"))
    adapters = sorted((root / "adapters").glob("*.yaml"))
    if errors:
        return None, patterns, adapters, errors
    model = ontology_model.load(root)
    for path in patterns:
        pattern = read_yaml(path, errors)
        if pattern is not None:
            errors += validate_pattern(model, pattern, path.name)
    for path in adapters:
        ad = read_yaml(path, errors)
        if ad is not None:
            errors += validate_adapter(model, ad, f"adapters/{path.name}")
    return model, patterns, adapters, errors
