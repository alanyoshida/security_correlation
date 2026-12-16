"""Meaning checks of adapters and patterns against the resolved ontology, and the
validation of a whole ontology folder (ontology.yaml, adapters/, patterns/).

Each check first runs the grammar of the file; meaning is checked only when the
shape is right. Errors are strings in the form "file: element: reason".
"""
import re
from pathlib import Path

from cogl import language, model as ontology_model, normalizations
from cogl.problems import Problem

# ID of a pattern, which is also its file name: an ATT&CK technique (T1071, T1078.004) or a
# local ID for what ATT&CK does not cover (TRIAGEM-IP). No slash and no "..", so it never
# leaves the patterns folder.
PATTERN_ID = r"^[A-Z][A-Z0-9]*(?:[.-][A-Z0-9]+)*$"
PATTERN_ID_MAX = 64


def valid_pattern_id(technique):
    return isinstance(technique, str) and len(technique) <= PATTERN_ID_MAX and bool(re.fullmatch(PATTERN_ID, technique))


def load_pattern(technique, directory):
    """The pattern in patterns/<technique>.yaml. An ID out of PATTERN_ID is treated as missing."""
    if not valid_pattern_id(technique):
        raise FileNotFoundError(f"invalid pattern id: {technique!r}")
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


DURATION = re.compile(r"^P(?!$)(?:(\d+)D)?(?:T(?=\d)(?:(\d+)H)?(?:(\d+)M)?)?$")


def duration(text):
    """timedelta of an ISO 8601 duration in days, hours and minutes (P30D, PT12H, P1DT6H)."""
    from datetime import timedelta
    found = DURATION.match(text or "")
    if not found:
        raise ValueError(f"invalid duration: {text!r} (use P30D, PT12H, P1DT6H)")
    days, hours, minutes = (int(g or 0) for g in found.groups())
    return timedelta(days=days, hours=hours, minutes=minutes)


def sides(hop):
    """(start type, end type) of a hop, according to its direction."""
    if hop.get("direction", "forward") == "reverse":
        return hop.get("to"), hop.get("from")
    return hop.get("from"), hop.get("to")


def validate_pattern(model, pattern, file_name):
    """Grammar errors of the pattern or, when there are none, its meaning errors."""
    shape = language.check_shape(pattern, "pattern")
    if shape:
        return [e.with_prefix(f"{file_name}: ") for e in shape]
    errors = []
    start = pattern["start_type"]
    if start not in model.types:
        return [Problem(f"{file_name}: unknown start_type {start}", ("start_type",))]
    arrival = {"start": start}  # hop id -> type the hop arrives at

    def check_relationship(where, at, hop, section):
        rel = model.relationships.get(hop["relationship"])
        if rel is None:
            errors.append(Problem(f"{where}: unknown relationship {hop['relationship']}", at + ("relationship",)))
            return False
        ok = True
        for side, allowed in (("from", rel.sources), ("to", rel.targets)):
            type_ = hop[side]
            if type_ not in model.types:
                errors.append(Problem(f"{where}: unknown type {type_}", at + (side,)))
                ok = False
            elif not model.compatible(type_, allowed):
                errors.append(Problem(f"{where}: {type_} is not allowed in '{side}' of {rel.name} "
                                      f"(allowed: {', '.join(allowed)})", at + (side,)))
                ok = False
        if (section == "facts") != (rel.storage == "facts"):
            errors.append(Problem(f"{where}: {rel.name} is in the wrong section ({section})", at + ("relationship",)))
            ok = False
        return ok

    for i, hop in enumerate(pattern["hops"]):
        where, at = f"{file_name}: hops.{hop['id']}", ("hops", i)
        if not check_relationship(where, at, hop, "hops"):
            continue
        departure, destination = sides(hop)
        origins = hop["starts_from"]
        for j, origin in enumerate(as_list(origins)):
            origin_at = at + ("starts_from",) + ((j,) if isinstance(origins, list) else ())
            if origin not in arrival:
                errors.append(Problem(f"{where}: starts_from points to a nonexistent or later hop: {origin}", origin_at))
            elif not model.same_lineage(departure, arrival[origin]):
                errors.append(Problem(f"{where}: starts from {departure}, but '{origin}' arrives at {arrival[origin]}",
                                      origin_at))
        if hop["id"] in arrival:
            errors.append(Problem(f"{where}: repeated id", at + ("id",)))
        arrival[hop["id"]] = destination

    for i, fact in enumerate(pattern.get("facts") or []):
        where, at = f"{file_name}: facts.{fact['id']}", ("facts", i)
        if not check_relationship(where, at, fact, "facts"):
            continue
        target = fact["target"]
        if target not in arrival:
            errors.append(Problem(f"{where}: target points to a nonexistent hop: {target}", at + ("target",)))
        elif not model.same_lineage(fact["to"], arrival[target]):
            errors.append(Problem(f"{where}: looks for {fact['to']}, but '{target}' arrives at {arrival[target]}",
                                  at + ("target",)))
    return errors


def is_event_log(adapter):
    """A source whose fact has an actor (who did what to which entity) is a log of events. The pair actor and
    target is the content of each fact, in the facts store: it never becomes a graph edge, so the volume of the
    log never reaches the graph. Discovery uses the same test to not propose those pairs as relationships."""
    return bool(((adapter or {}).get("fact") or {}).get("actor"))


def address_errors(model, ent, where, at):
    """Errors of an entity resolved by address and instant: a type that can hold an address (an origin of
    HAS_ADDRESS), no scope (the network already tells the holders apart) and an external type kept in the graph."""
    errors, type_ = [], ent["type"]
    has_address = model.relationships.get("HAS_ADDRESS")
    if has_address is None:
        errors.append(Problem(f"{where}: address needs the relationship HAS_ADDRESS in the ontology", at + ("address",)))
    elif type_ in model.types and not model.compatible(type_, has_address.sources):
        errors.append(Problem(f"{where}: {type_} does not hold addresses, so it cannot declare address "
                              f"(allowed: {', '.join(has_address.sources)})", at + ("type",)))
    if ent.get("scope"):
        errors.append(Problem(f"{where}: address and scope cannot go together; the network tells the holders apart",
                              at + ("scope",)))
    external = ent["address"].get("external")
    if external is not None:
        if external not in model.types:
            errors.append(Problem(f"{where}: unknown external type {external}", at + ("address", "external")))
        elif not model.is_graph_entity(external):
            errors.append(Problem(f"{where}: external type {external} is not a graph entity",
                                  at + ("address", "external")))
    return errors


FORMS = ("normalization", "address", "fixed", "create")
RESERVED_EDGE_PROPERTIES = ("source", "since", "until", "rule", "proposal", "ontology_version")


def form_errors(model, ent, where, at):
    """Errors of the form of an entity: exactly one of FORMS, a field unless fixed, fixed only on a type with the
    fixed key, and create with attributes the type has, the required ones declared."""
    errors, type_ = [], ent["type"]
    forms = [f for f in FORMS if ent.get(f) is not None]
    if len(forms) != 1:
        errors.append(Problem(f"{where}: declare exactly one of {', '.join(FORMS)}"
                              + (f" (found {', '.join(forms)})" if forms else ""), at))
    if ent.get("fixed") is None and not ent.get("field"):
        errors.append(Problem(f"{where}: field is required unless the entity is fixed", at))
    known = type_ in model.types
    if ent.get("fixed") is not None:
        if ent.get("field"):
            errors.append(Problem(f"{where}: a fixed entity has no field", at + ("field",)))
        if known and model.types[type_].key != "fixed_id":
            allowed = sorted(t.name for t in model.types.values() if t.key == "fixed_id" and not t.abstract)
            errors.append(Problem(f"{where}: {type_} has no fixed key, so it cannot be fixed "
                                  f"(allowed: {', '.join(allowed)})", at + ("fixed",)))
    create = ent.get("create")
    if create is not None and known:
        attributes = model.types[type_].attributes
        for name in create["attributes"]:
            if name not in attributes:
                errors.append(Problem(f"{where}: {type_} has no attribute {name}", at + ("create", "attributes", name)))
        for name, spec in attributes.items():
            if spec.get("required") and name not in create["attributes"]:
                errors.append(Problem(f"{where}: create must read the required attribute {name} of {type_}",
                                      at + ("create", "attributes")))
    return errors


def validate_adapter(model, ad, file_name):
    """Grammar errors of the adapter or, when there are none, its meaning errors:
    types, relationships, normalizations and local names."""
    shape = language.check_shape(ad, "adapter")
    if shape:
        return [e.with_prefix(f"{file_name}: ") for e in shape]
    errors = []
    entities = ad["entities"]
    for local, ent in entities.items():
        where, at = (f"{file_name}: entities.{local} "
                     + (f"(field {ent['field']})" if ent.get("field") else f"(fixed {ent.get('fixed')})")), ("entities", local)
        type_ = ent["type"]
        if type_ not in model.types:
            errors.append(Problem(f"{where}: unknown type {type_}", at + ("type",)))
        elif not model.is_graph_entity(type_):
            errors.append(Problem(f"{where}: {type_} is not a graph entity", at + ("type",)))
        norm, address = ent.get("normalization"), ent.get("address")
        errors += form_errors(model, ent, where, at)
        if norm:
            if norm["value"] not in normalizations.VALUE:
                errors.append(Problem(f"{where}: unknown value normalization {norm['value']}",
                                      at + ("normalization", "value")))
            if norm["key"] not in normalizations.KEY:
                errors.append(Problem(f"{where}: unknown key normalization {norm['key']}", at + ("normalization", "key")))
        if address:
            errors += address_errors(model, ent, where, at)
        scope = ent.get("scope")
        if scope:
            if scope["value"] not in normalizations.VALUE:
                errors.append(Problem(f"{where}: unknown value normalization {scope['value']} in scope",
                                      at + ("scope", "value")))
            if scope["key"] not in normalizations.KEY:
                errors.append(Problem(f"{where}: unknown key normalization {scope['key']} in scope",
                                      at + ("scope", "key")))
            located = model.relationships.get("LOCATED_IN")
            if located is None:
                errors.append(Problem(f"{where}: scope needs the relationship LOCATED_IN in the ontology", at + ("scope",)))
            elif type_ in model.types and not model.compatible(type_, located.sources):
                errors.append(Problem(f"{where}: {type_} cannot be LOCATED_IN a scope, so it cannot declare one",
                                      at + ("scope",)))
    fact = ad.get("fact")
    if fact:
        type_ = fact["type"]
        if type_ not in model.types:
            errors.append(Problem(f"{file_name}: unknown fact.type {type_}", ("fact", "type")))
        elif not model.is_fact(type_):
            errors.append(Problem(f"{file_name}: fact.type {type_} is not a fact type", ("fact", "type")))
        targets = fact["target"]
        for j, local in enumerate(as_list(targets)):
            if local not in entities:
                errors.append(Problem(f"{file_name}: fact.target names a nonexistent entity {local}",
                                      ("fact", "target") + ((j,) if isinstance(targets, list) else ())))
        for field, local in (fact.get("links") or {}).items():
            if local not in entities:
                errors.append(Problem(f"{file_name}: fact.links.{field} names a nonexistent entity {local}",
                                      ("fact", "links", field)))
        actor = fact.get("actor")
        if actor is not None and actor not in entities:
            errors.append(Problem(f"{file_name}: fact.actor names a nonexistent entity {actor}", ("fact", "actor")))
    if is_event_log(ad) and ad["relationships"]:
        errors.append(Problem(f"{file_name}: relationships: a log of events (fact with actor) does not create graph "
                              "edges; the actor and target of each event stay in the fact", ("relationships",)))
    ids = set()
    for i, rule in enumerate(ad["relationships"]):
        where, at = f"{file_name}: relationships.{rule['id']}", ("relationships", i)
        if rule["id"] in ids:
            errors.append(Problem(f"{where}: repeated id", at + ("id",)))
        ids.add(rule["id"])
        rel = model.relationships.get(rule["relationship"])
        if rel is None:
            errors.append(Problem(f"{where}: unknown relationship {rule['relationship']}", at + ("relationship",)))
            continue
        if rel.storage == "facts":
            errors.append(Problem(f"{where}: {rel.name} is a facts relationship and does not become an edge",
                                  at + ("relationship",)))
        for side, allowed in (("from", rel.sources), ("to", rel.targets)):
            local = rule[side]
            if local not in entities:
                errors.append(Problem(f"{where}: {side} names a nonexistent entity {local}", at + (side,)))
                continue
            type_ = entities[local]["type"]
            if type_ in model.types and not model.compatible(type_, allowed):
                errors.append(Problem(f"{where}: {type_} is not allowed in '{side}' of {rel.name} "
                                      f"(allowed: {', '.join(allowed)})", at + (side,)))
        if rule.get("until") and rule.get("summary"):
            errors.append(Problem(f"{where}: until and summary cannot go together; summary.until rules", at + ("until",)))
        for name in rule.get("attributes") or {}:
            if name in RESERVED_EDGE_PROPERTIES:
                errors.append(Problem(f"{where}: attribute {name} is reserved", at + ("attributes", name)))
            elif name not in rel.attributes:
                errors.append(Problem(f"{where}: {rel.name} has no attribute {name}", at + ("attributes", name)))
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
