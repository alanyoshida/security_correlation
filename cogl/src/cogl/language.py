"""Reading and checking files written in COGL (Context Ontology Graph Language).

Every file goes through two layers, and all errors of a layer come out together:

1. Shape: YAML without duplicate keys, then the grammar of the kind of file
   (cogl/grammar/ for the ontology, adapters and patterns; others can be registered).
2. Meaning (ontology file only): what a grammar cannot say, such as references
   to types that do not exist, cycles in the hierarchy and inherited storage.

Errors are plain strings in the form "element: key: reason".
"""
import difflib
from functools import lru_cache
from pathlib import Path

import jsonschema
import yaml

from cogl.problems import Problem

SUPPORTED_LANGUAGE = "1.0"
GRAMMAR_DIR = Path(__file__).resolve().parent / "grammar"
BUILTIN_RANGES = {"string", "integer", "float", "boolean", "datetime"}
KINDS = ("ontology", "adapter", "pattern")  # the grammars of the language itself
_REGISTERED = {}  # kind -> path of grammars registered by users of the package


class LanguageError(ValueError):
    """The file cannot be read as COGL. The message lists every error."""

    def __init__(self, errors):
        self.errors = list(errors)
        super().__init__("\n".join(self.errors))


# --- YAML without duplicate keys ---------------------------------------------------
class _UniqueKeyLoader(yaml.SafeLoader):
    pass


def _mapping_without_duplicates(loader, node, deep=False):
    seen = {}
    for key_node, _ in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in seen:
            raise yaml.constructor.ConstructorError(
                None, None, f"duplicate key {key!r} (first at line {seen[key] + 1})", key_node.start_mark)
        seen[key] = key_node.start_mark.line
    return yaml.SafeLoader.construct_mapping(loader, node, deep=deep)


_UniqueKeyLoader.add_constructor("tag:yaml.org,2002:map", _mapping_without_duplicates)


def load_yaml(text):
    """Parse YAML refusing duplicate keys. Raises LanguageError."""
    try:
        return yaml.load(text, Loader=_UniqueKeyLoader)
    except yaml.YAMLError as error:
        mark = getattr(error, "problem_mark", None)
        where = f"line {mark.line + 1}: " if mark else ""
        raise LanguageError([Problem(f"yaml: {where}{getattr(error, 'problem', None) or error}", target="document",
                                     line=mark.line if mark else 0, column=mark.column if mark else 0)]) from error


# --- Shape --------------------------------------------------------------------------
def register_grammar(kind, path):
    """Adds the grammar of another kind of file (for example a project's own files)."""
    _REGISTERED[kind] = Path(path)
    grammar.cache_clear()


def kinds():
    """Every kind of file with a grammar: the language's own and the registered ones."""
    return KINDS + tuple(k for k in _REGISTERED if k not in KINDS)


@lru_cache(maxsize=None)
def grammar(kind):
    path = _REGISTERED.get(kind) or GRAMMAR_DIR / f"{kind}.schema.yaml"
    schema = yaml.safe_load(path.read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator.check_schema(schema)
    return schema


@lru_cache(maxsize=None)
def _old_keywords():
    """Keywords of the format before COGL 1.0 (in Portuguese), by kind of file, with the 1.0 one."""
    return yaml.safe_load((GRAMMAR_DIR / "legacy_keywords.yaml").read_text(encoding="utf-8"))


def _element(kind, path, data):
    """Readable name of the element at a JSON path, e.g. 'type Resource' or 'relationship ACCESSES'."""
    parts = list(path)
    if kind == "ontology" and parts:
        if parts[0] == "types" and len(parts) > 1:
            return f"type {parts[1]}", parts[2:]
        if parts[0] == "relationships" and len(parts) > 1:
            entry = (data.get("relationships") or [None] * (parts[1] + 1))[parts[1]] if isinstance(parts[1], int) else None
            name = entry.get("name") if isinstance(entry, dict) and entry.get("name") else f"#{parts[1] + 1}"
            return f"relationship {name}", parts[2:]
        if parts[0] == "enums" and len(parts) > 1:
            return f"enum {parts[1]}", parts[2:]
    if not parts:
        return kind, []
    return kind, parts


def _key_path(parts):
    return ".".join(str(p + 1) if isinstance(p, int) else str(p) for p in parts)


def _describe(kind, error, data):
    element, rest = _element(kind, error.absolute_path, data)
    at = tuple(error.absolute_path)
    validator = error.validator
    if validator == "additionalProperties":
        allowed = sorted((error.schema.get("properties") or {}).keys())
        unknown = sorted(set(error.instance) - set(allowed)) if isinstance(error.instance, dict) else []
        old = _old_keywords().get(kind, {})
        messages = []
        for key in unknown:
            where = _key_path(rest + [key])
            if key in old and old[key] in allowed:
                messages.append(Problem(f"{element}: {where}: keyword of the old format; use {old[key]!r}",
                                        at + (key,), "key"))
                continue
            close = difflib.get_close_matches(str(key), allowed, n=1, cutoff=0.6)
            hint = f"; did you mean {close[0]!r}?" if close else f"; accepted: {', '.join(allowed)}"
            messages.append(Problem(f"{element}: {where}: unknown key{hint}", at + (key,), "key"))
        return messages
    where = _key_path(rest) or "-"
    if validator == "required":
        missing = error.message.split("'")[1] if "'" in error.message else error.message
        return [Problem(f"{element}: {_key_path(rest + [missing])}: missing", at, "container")]
    if validator == "enum":
        return [Problem(f"{element}: {where}: {error.instance!r} is not accepted; accepted: "
                        f"{', '.join(map(str, error.validator_value))}", at)]
    if validator == "type":
        expected = error.validator_value if isinstance(error.validator_value, str) else " or ".join(error.validator_value)
        return [Problem(f"{element}: {where}: {error.instance!r} must be {expected}", at)]
    if validator == "pattern" and rest and rest[-1] in ("observed_within", "within"):
        return [Problem(f"{element}: {where}: {error.instance!r} is not a duration; use ISO 8601 in days, hours "
                        "and minutes, such as P30D, PT12H or P1DT6H", at)]
    if validator == "pattern":
        return [Problem(f"{element}: {where}: {error.instance!r} is not a valid name here", at)]
    if validator in ("minItems", "minProperties"):
        return [Problem(f"{element}: {where}: cannot be empty", at)]
    if validator == "uniqueItems":
        return [Problem(f"{element}: {where}: repeated item", at)]
    return [Problem(f"{element}: {where}: {error.message}", at)]


def check_shape(data, kind):
    """Errors of the grammar of `kind` for already parsed data."""
    if kind == "ontology":
        if isinstance(data, dict) and ("tipos" in data or "versao" in data):
            return [Problem("ontology: file is in the old Portuguese format; convert it with python3 -m ontology.migrate",
                            target="document")]
        version = data.get("language") if isinstance(data, dict) else None
        if version is not None and _newer(str(version)):
            return [Problem(f"ontology: language: version {version} is newer than the supported {SUPPORTED_LANGUAGE}",
                            ("language",))]
    validator = jsonschema.Draft202012Validator(grammar(kind))
    errors = []
    for error in sorted(validator.iter_errors(data), key=lambda e: [str(p) for p in e.absolute_path]):
        errors += _describe(kind, error, data if isinstance(data, dict) else {})
    return errors


def _newer(version):
    try:
        return tuple(int(x) for x in version.split(".")) > tuple(int(x) for x in SUPPORTED_LANGUAGE.split("."))
    except ValueError:
        return False


# --- Meaning (ontology) -------------------------------------------------------------
def _cycle(types, start):
    """The types of the cycle reached from `start` through is_a, or None."""
    path, current = [], start
    while current in types:
        if current in path:
            return path[path.index(current):]
        path.append(current)
        current = (types[current] or {}).get("is_a")
    return None


def check_meaning(data):
    """Errors that depend on references between elements of the ontology file."""
    errors = []
    types = data.get("types") or {}
    enums = data.get("enums") or {}
    relationships = data.get("relationships") or []
    edge_attributes = ((data.get("edge_properties") or {}).get("attributes")) or {}

    for name in sorted(set(types) & set(enums)):
        errors.append(Problem(f"type {name}: name: also used by an enum", ("types", name), "key"))

    reported_cycles = set()
    for name, spec in types.items():
        spec = spec or {}
        parent = spec.get("is_a")
        if parent is not None and parent not in types:
            errors.append(Problem(f"type {name}: is_a: unknown type {parent!r}", ("types", name, "is_a")))
        for i, mixin in enumerate(spec.get("mixins") or []):
            if mixin not in types:
                errors.append(Problem(f"type {name}: mixins: unknown mixin {mixin!r}", ("types", name, "mixins", i)))
            elif not (types[mixin] or {}).get("mixin"):
                errors.append(Problem(f"type {name}: mixins: {mixin!r} is not a mixin", ("types", name, "mixins", i)))
        cycle = _cycle(types, name)
        if cycle and frozenset(cycle) not in reported_cycles:
            reported_cycles.add(frozenset(cycle))
            errors.append(Problem(f"type {name}: is_a: cycle in the hierarchy ({' -> '.join(cycle + [cycle[0]])})",
                                  ("types", name, "is_a")))
    if reported_cycles:
        return errors  # the checks below walk the hierarchy

    for name, spec in types.items():
        spec = spec or {}
        at = ("types", name)
        if spec.get("is_a") is not None and spec["is_a"] not in types:
            continue  # already reported; root checks would only repeat it
        is_root = spec.get("is_a") is None
        if spec.get("mixin"):
            for key in ("storage", "key", "index"):
                if key in spec:
                    errors.append(Problem(f"type {name}: {key}: a mixin has no {key}", at + (key,), "key"))
            if spec.get("is_a") is not None and not (types.get(spec["is_a"]) or {}).get("mixin"):
                errors.append(Problem(f"type {name}: is_a: a mixin can only descend from a mixin", at + ("is_a",)))
            continue
        if is_root:
            for key in ("storage", "key"):
                if key not in spec:
                    errors.append(Problem(f"type {name}: {key}: missing on a root type", at, "key"))
            if spec.get("storage") == "facts" and "index" not in spec:
                errors.append(Problem(f"type {name}: index: missing on a root type whose storage is facts", at, "key"))
        else:
            for key in ("storage", "key", "index"):
                if key in spec:
                    errors.append(Problem(f"type {name}: {key}: comes from the root type; remove it here",
                                          at + (key,), "key"))
        known = _properties_of_type(types, name)
        errors += _check_ranges(f"type {name}", at + ("attributes",), spec.get("attributes"), enums)
        for key_name, props in (spec.get("unique_keys") or {}).items():
            for i, prop in enumerate(props):
                if prop not in known:
                    errors.append(Problem(f"type {name}: unique_keys.{key_name}: unknown property {prop!r}",
                                          at + ("unique_keys", key_name, i)))
        errors += _check_rules(f"type {name}", at, spec.get("rules"), known, enums)

    edge_at = ("edge_properties",)
    errors += _check_ranges("edge_properties", edge_at + ("attributes",), edge_attributes, enums)
    errors += _check_rules("edge_properties", edge_at, (data.get("edge_properties") or {}).get("rules"),
                           set(edge_attributes), enums)

    seen = set()
    for position, rel in enumerate(relationships, 1):
        if not isinstance(rel, dict):
            continue
        at = ("relationships", position - 1)
        name = rel.get("name") or f"#{position}"
        if name in seen:
            errors.append(Problem(f"relationship {name}: name: duplicated", at + ("name",)))
        seen.add(name)
        for side in ("from", "to", "required_from"):
            for i, type_ in enumerate(rel.get(side) or []):
                if type_ not in types:
                    errors.append(Problem(f"relationship {name}: {side}: unknown type {type_!r}", at + (side, i)))
        for i, type_ in enumerate(rel.get("required_from") or []):
            if type_ in types and not _accepts(types, rel.get("from") or [], type_):
                errors.append(Problem(f"relationship {name}: required_from: {type_!r} is not accepted in 'from'",
                                      at + ("required_from", i)))
        if rel.get("storage") == "facts" and (rel.get("required_from") or rel.get("single_source")):
            errors.append(Problem(f"relationship {name}: storage: restrictions apply to graph relationships only",
                                  at + ("storage",)))
        if rel.get("field") and rel.get("storage") != "facts":
            errors.append(Problem(f"relationship {name}: field: only a relationship with storage facts keeps "
                                  f"the ID in a document field", at + ("field",)))
        errors += _check_ranges(f"relationship {name}", at + ("attributes",), rel.get("attributes"), enums)
        known = set(edge_attributes) | set(rel.get("attributes") or {})
        errors += _check_rules(f"relationship {name}", at, rel.get("rules"), known, enums)
    return errors


def _check_ranges(element, at, attributes, enums):
    errors = []
    for attribute, spec in (attributes or {}).items():
        range_ = (spec or {}).get("range")
        if range_ and range_ not in BUILTIN_RANGES and range_ not in enums:
            errors.append(Problem(f"{element}: attributes: unknown range {range_!r}", at + (attribute, "range")))
    return errors


def _ranges(attributes):
    return [(a or {}).get("range") for a in (attributes or {}).values() if (a or {}).get("range")]


def _lineage(types, name):
    chain = []
    while name in types and name not in chain:
        chain.append(name)
        name = (types[name] or {}).get("is_a")
    return chain


def _with_mixins(types, name):
    found = []
    for t in _lineage(types, name):
        found.append(t)
        for mixin in (types[t] or {}).get("mixins") or []:
            found += [m for m in _lineage(types, mixin) if m not in found]
    return found


def _properties_of_type(types, name):
    return {p for t in _with_mixins(types, name) for p in ((types.get(t) or {}).get("attributes") or {})}


def _accepts(types, side, type_):
    return any(t in side for t in _with_mixins(types, type_))


def _check_rules(element, at, rules, known, enums):
    errors = []
    for position, rule in enumerate(rules or [], 1):
        for part in ("preconditions", "postconditions"):
            conditions = ((rule or {}).get(part) or {}).get("slot_conditions") or {}
            for prop, condition in conditions.items():
                where = at + ("rules", position - 1, part, "slot_conditions", prop)
                if prop not in known:
                    errors.append(Problem(f"{element}: rules.{position}.{part}: unknown property {prop!r}", where, "key"))
                range_ = (condition or {}).get("range")
                if range_ and range_ not in BUILTIN_RANGES and range_ not in enums:
                    errors.append(Problem(f"{element}: rules.{position}.{part}: unknown range {range_!r}",
                                          where + ("range",)))
    return errors


# --- Entry points ---------------------------------------------------------------------
def check_text(text, kind="ontology"):
    """(data, errors) for a file's text. data is None when the YAML cannot be read."""
    try:
        data = load_yaml(text)
    except LanguageError as error:
        return None, error.errors
    errors = check_shape(data, kind)
    if kind == "ontology" and not errors:
        errors = check_meaning(data)
    return data, errors


def read(path, kind="ontology"):
    """Parsed and checked file. Raises LanguageError with every error found."""
    path = Path(path)
    data, errors = check_text(path.read_text(encoding="utf-8"), kind)
    if errors:
        raise LanguageError([e.with_prefix(f"{path.name}: ") if isinstance(e, Problem) else f"{path.name}: {e}"
                             for e in errors])
    return data
