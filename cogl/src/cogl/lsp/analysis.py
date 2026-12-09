"""What the language server answers, without the protocol.

Every function takes the path of a file, a position (0-based line and
character) when it needs one, and a ``Workspace``, and returns plain data:

  diagnostics(path, workspace)            -> [Diagnostic]
  completions(path, line, char, ws)       -> [Completion]
  hover(path, line, char, ws)             -> Hover or None
  definition(path, line, char, ws)        -> Location or None

Diagnostics come from the same functions as ``cogl validate`` and carry the
same text; positions come from the composed YAML. Completion, hover and
definition read the cursor context from the lines, so they work while the file
is not valid YAML.
"""
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

from cogl import checks, language, lint, normalizations
from cogl.lsp import positions
from cogl.lsp.context import cursor_context, scalar, word_at
from cogl.lsp.workspace import folder_of


@dataclass
class Diagnostic:
    range: tuple          # ((line, column), (line, column))
    message: str
    severity: str         # "error" or "warning"


@dataclass
class Completion:
    label: str
    kind: str             # keyword, value, type, mixin, relationship, enum, property, reference
    detail: str | None = None
    documentation: str | None = None
    insert_text: str | None = None
    sort_text: str | None = None
    range: tuple | None = None   # what the completion replaces: the word typed so far


@dataclass
class Hover:
    markdown: str
    range: tuple


@dataclass
class Location:
    path: Path
    range: tuple


STALE_WARNING = "ontology.yaml has errors; checked against its last valid version"
NO_MODEL_WARNING = "ontology.yaml has errors; only the grammar of this file was checked"
NO_ONTOLOGY_WARNING = "no ontology.yaml in this ontology folder; only the grammar of this file was checked"


# --- Diagnostics ------------------------------------------------------------------------
def _file_label(path, kind):
    """The name `cogl validate` puts before each message of a file."""
    return f"adapters/{Path(path).name}" if kind == "adapter" else Path(path).name


def diagnostics(path, workspace):
    kind = workspace.kind_of(path)
    text = workspace.text(path)
    if kind is None or text is None:
        return []
    lines = text.split("\n")
    grammar = workspace.grammar_of(path)
    if grammar is not None and grammar.problem:
        return [Diagnostic(positions.line_range(lines, 0), f"grammar {kind}: {grammar.problem}", "warning")]
    root, error_line = positions.compose(text)
    found = []      # [(Problem, message)]
    extra = []      # [Diagnostic] about the ontology in use
    name = Path(path).name
    if kind == "ontology":
        state = workspace.model_state(folder_of(path))
        if state.text == text:
            data, problems = state.data, state.problems
        else:  # an ontology file with another name than the folder's ontology.yaml
            data, problems = language.check_text(text, "ontology")
        found = [(p, f"ontology.yaml: {p}") for p in problems]
        if data is not None and not problems:
            found += [(w, f"ontology.yaml: {w}") for w in lint.lint_ontology(data, text)]
    elif grammar is not None:  # a project's own file: its YAML and its shape only
        data, problems = language.check_text(text, kind)
        found = [(p, f"{name}: {p}") for p in problems]
    else:
        try:
            data = language.load_yaml(text)
        except language.LanguageError as error:
            found = [(p, f"{name}: {p}") for p in error.errors]
        else:
            state = workspace.model_state(folder_of(path))
            label = _file_label(path, kind)
            problems = None
            if state.model is not None:
                try:
                    problems = (checks.validate_pattern(state.model, data, label) if kind == "pattern"
                                else checks.validate_adapter(state.model, data, label))
                except (KeyError, TypeError, AttributeError, IndexError):
                    problems = None
            if problems is None:
                problems = [p.with_prefix(f"{label}: ") for p in language.check_shape(data, kind)]
            found = [(p, str(p)) for p in problems]
            if state.text is None:
                extra.append(Diagnostic(positions.line_range(lines, 0), NO_ONTOLOGY_WARNING, "warning"))
            elif state.stale:
                extra.append(Diagnostic(positions.line_range(lines, 0), STALE_WARNING, "warning"))
            elif state.model is None:
                extra.append(Diagnostic(positions.line_range(lines, 0), NO_MODEL_WARNING, "warning"))
    result = []
    for problem, message in found:
        severity = getattr(problem, "severity", "error")
        result.append(Diagnostic(positions.problem_range(problem, root, lines, error_line), message, severity))
    return result + extra


# --- Grammar ----------------------------------------------------------------------------
def _resolve(schema, root):
    """The schema with its $ref followed; the description of the referring schema wins."""
    seen = 0
    while isinstance(schema, dict) and "$ref" in schema and seen < 20:
        target = root
        for part in schema["$ref"].lstrip("#/").split("/"):
            target = target[part]
        merged = dict(target)
        if "description" in schema:
            merged["description"] = schema["description"]
        schema, seen = merged, seen + 1
    return schema if isinstance(schema, dict) else {}


def _alternatives(schema, root):
    schema = _resolve(schema, root)
    options = schema.get("oneOf") or schema.get("anyOf")
    if not options:
        return [schema]
    found = []
    for option in options:
        found += _alternatives(option, root)
    return found


def schemas_at(kind, path):
    """Alternatives of the grammar of `kind` at a path (several where the grammar has oneOf)."""
    root = language.grammar(kind)
    current = _alternatives(root, root)
    for part in path:
        following = []
        for schema in current:
            if isinstance(part, int):
                if isinstance(schema.get("items"), dict):
                    following += _alternatives(schema["items"], root)
            else:
                properties = schema.get("properties") or {}
                if part in properties:
                    following += _alternatives(properties[part], root)
                elif isinstance(schema.get("additionalProperties"), dict):
                    following += _alternatives(schema["additionalProperties"], root)
        current = following
    return current


def _keys_at(kind, path):
    """{key: description} of the keywords accepted at a path."""
    root = language.grammar(kind)
    keys = {}
    for schema in schemas_at(kind, path):
        for key, sub in (schema.get("properties") or {}).items():
            keys.setdefault(key, _resolve(sub, root).get("description"))
    return keys


def _is_object(schemas):
    return any(s.get("properties") for s in schemas)


@lru_cache(maxsize=None)
def keyword_metadata():
    from cogl.language import GRAMMAR_DIR
    return yaml.safe_load((GRAMMAR_DIR / "keywords.yaml").read_text(encoding="utf-8"))


# --- Names from the model ---------------------------------------------------------------
def _lineage_text(model, name):
    return " → ".join(model.types[name].lineage)


def _type_items(model, mixins=None, only=None, exclude=()):
    """Completions of types; mixins=True for mixins only, False for no mixins, None for both."""
    items = []
    for name in sorted(model.types):
        t = model.types[name]
        if name in exclude or (mixins is True and not t.mixin) or (mixins is False and t.mixin):
            continue
        if only is not None and not only(t):
            continue
        items.append(Completion(name, "mixin" if t.mixin else "type", _lineage_text(model, name), t.description))
    return items


def _relationship_items(model, storage=None, origin=None):
    items = []
    for name in sorted(model.relationships):
        rel = model.relationships[name]
        if storage is not None and rel.storage != storage:
            continue
        accepted = origin is not None and model.compatible(origin, rel.sources)
        items.append(Completion(name, "relationship", f"{', '.join(rel.sources)} → {', '.join(rel.targets)}",
                                rel.description, sort_text=("0" if accepted else "1") + name))
    if origin is not None:
        items.sort(key=lambda c: c.sort_text)
    return items


def _properties(model, data_path):
    """{property: spec} of the element (type, relationship or edge_properties) a path is inside."""
    if model is None or not data_path:
        return {}
    if data_path[0] == "types" and len(data_path) > 1 and data_path[1] in model.types:
        return model.types[data_path[1]].attributes
    if data_path[0] == "relationships" and len(data_path) > 1 and isinstance(data_path[1], int):
        relationships = model.data.get("relationships") or []
        rel = relationships[data_path[1]] if data_path[1] < len(relationships) else None
        own = model.relationships[rel["name"]].attributes if rel and rel.get("name") in model.relationships else {}
        return {**model.edge_attributes, **own}
    if data_path[0] == "edge_properties":
        return model.edge_attributes
    return {}


def _property_items(properties):
    return [Completion(name, "property", (spec or {}).get("range", "string"), (spec or {}).get("description"),
                       insert_text=f"{name}: ") for name, spec in sorted(properties.items())]


def _hop_ids(tree, section, before=None):
    ids = []
    for i in range(tree.item_count((section,))):
        if before is not None and i >= before:
            break
        value = tree.value((section, i), "id")
        if isinstance(value, str):
            ids.append(value)
    return ids


def _field(ctx):
    """(name of the field being typed, path of the mapping that holds it)."""
    if ctx.mode == "value":
        return ctx.key, ctx.path
    if ctx.mode == "item" and ctx.path and isinstance(ctx.path[-1], str):
        return ctx.path[-1], ctx.path[:-1]
    return None, ctx.path


def _dynamic(kind, ctx, model, tree):
    """Names from the ontology or from the file itself for the field at the cursor, or None."""
    field, holder = _field(ctx)
    if field is None:
        return None
    if kind == "ontology":
        if model is None:
            return []
        if field == "is_a" and holder[:1] == ("types",) and len(holder) == 2:
            is_mixin = tree.value(holder, "mixin") is True
            items = _type_items(model, mixins=is_mixin, exclude={holder[1]})
            return items + _new_names(tree, ("types",), model.types, exclude={holder[1]})
        if field == "mixins" and holder[:1] == ("types",):
            new = [c for c in _new_names(tree, ("types",), model.types, exclude={holder[1]}, kind="mixin")
                   if _declared_mixin(tree, c.label)]
            return _type_items(model, mixins=True, exclude={holder[1]}) + new
        if field in ("from", "to", "required_from") and holder[:1] == ("relationships",):
            items = _type_items(model, mixins=None if field != "required_from" else False)
            return items + _new_names(tree, ("types",), model.types)
        if field == "range":
            builtin = [Completion(r, "value", "value type", None) for r in sorted(language.BUILTIN_RANGES)]
            enums = [Completion(name, "enum", "enum", ", ".join(values)) for name, values in sorted(model.enums.items())]
            return builtin + enums + _new_names(tree, ("enums",), model.enums, kind="enum")
        if len(holder) == 3 and holder[0] == "types" and holder[2] == "unique_keys":
            return _property_items(_properties(model, holder))
        if field == "equals_string" and len(holder) >= 2 and holder[-2] == "slot_conditions":
            spec = _properties(model, holder).get(holder[-1]) or {}
            values = model.enums.get(spec.get("range"), [])
            enum_spec = ((model.data.get("enums") or {}).get(spec.get("range")) or {}).get("permissible_values") or {}
            return [Completion(v, "value", spec.get("range"), ((enum_spec.get(v) or {}).get("description")))
                    for v in values]
        return None
    if model is None:
        return [] if field in ("start_type", "from", "to", "type", "relationship") else None
    if kind == "pattern":
        section = holder[0] if holder else None
        if field == "start_type" and holder == ():
            return _type_items(model, mixins=False)
        if section in ("hops", "facts") and len(holder) == 2 and field in ("from", "to"):
            return _type_items(model)
        if section in ("hops", "facts") and len(holder) == 2 and field == "relationship":
            origin = tree.value(holder, "from")
            return _relationship_items(model, "graph" if section == "hops" else "facts",
                                       origin if isinstance(origin, str) else None)
        if section == "hops" and len(holder) == 2 and field == "starts_from":
            return [Completion(name, "reference", "earlier hop" if name != "start" else "the start type")
                    for name in ["start"] + _hop_ids(tree, "hops", before=holder[1])]
        if section == "facts" and len(holder) == 2 and field == "target":
            return [Completion(name, "reference", "hop" if name != "start" else "the start type")
                    for name in ["start"] + _hop_ids(tree, "hops")]
        return None
    # adapter
    entities = tree.keys(("entities",))
    if len(holder) == 2 and holder[0] == "entities" and field == "type":
        return _type_items(model, only=lambda t: t.storage == "graph")
    if holder == ("fact",) and field == "type":
        return _type_items(model, only=lambda t: t.storage == "facts")
    if len(holder) == 3 and holder[0] == "entities" and holder[2] == "normalization" and field in ("value", "key"):
        table = normalizations.VALUE if field == "value" else normalizations.KEY
        return [Completion(name, "value", f"{field} normalization", (function.__doc__ or "").strip() or None)
                for name, function in table.items()]
    if len(holder) == 2 and holder[0] == "relationships" and field == "relationship":
        local = tree.value(holder, "from")
        origin = tree.value(("entities", local), "type") if isinstance(local, str) else None
        return _relationship_items(model, "graph", origin if isinstance(origin, str) else None)
    if (len(holder) == 2 and holder[0] == "relationships" and field in ("from", "to")) or \
            (holder == ("fact",) and field == "target"):
        return [Completion(name, "reference", f"entity ({tree.value(('entities', name), 'type')})")
                for name in entities]
    return None


def _new_names(tree, path, known, exclude=(), kind="type"):
    """Names declared in the file but not in the model yet (an ontology being edited)."""
    return [Completion(name, kind, "not checked yet") for name in tree.keys(path)
            if name not in known and name not in exclude]


def _declared_mixin(tree, name):
    """True when the file declares `name` with mixin: true, in block or flow style."""
    if tree.value(("types", name), "mixin") is True:
        return True
    entry = tree.entry(("types",), name)
    try:
        flow = yaml.safe_load(entry.value) if entry and entry.value else None
    except yaml.YAMLError:
        return False
    return isinstance(flow, dict) and flow.get("mixin") is True


# --- Completion -------------------------------------------------------------------------
def completions(path, line, character, workspace):
    kind = workspace.kind_of(path)
    text = workspace.text(path)
    grammar = workspace.grammar_of(path)
    if kind is None or text is None or (grammar is not None and grammar.problem):
        return []
    tree = workspace.outline(path, text)
    ctx = cursor_context(text, line, character, tree)
    if ctx is None:
        return []
    model = workspace.model_state(folder_of(path)).model if grammar is None else None
    replace = ((line, ctx.start), (line, character))
    items = []
    if ctx.mode == "key":
        items = _key_completions(kind, ctx.path, ctx.siblings, model, ctx.flow)
    else:
        target = schemas_at(kind, ctx.value_path)
        if ctx.mode == "item" and _is_object(target):
            items = _key_completions(kind, ctx.value_path, frozenset(), model, ctx.flow)
        else:
            dynamic = _dynamic(kind, ctx, model, tree) if grammar is None else None
            items = dynamic if dynamic is not None else _fixed_values(target)
            if ctx.mode == "item":
                items = [c for c in items if c.label not in ctx.items]
    for item in items:
        item.range = replace
    return items


def _key_completions(kind, path, siblings, model, flow):
    if kind == "ontology" and len(path) >= 2 and path[-1] == "slot_conditions":
        return [c for c in _property_items(_properties(model, path)) if c.label not in siblings]
    items = []
    schemas = schemas_at(kind, path)
    root = language.grammar(kind)
    for key, description in sorted(_keys_at(kind, path).items()):
        if key in siblings:
            continue
        sub = []
        for schema in schemas:
            if key in (schema.get("properties") or {}):
                sub += _alternatives(schema["properties"][key], root)
        block = not flow and any(s.get("type") in ("object", "array") for s in sub) and not any(
            s.get("type") in ("string", "boolean", "integer", "number") or "enum" in s for s in sub)
        items.append(Completion(key, "keyword", _origin(kind, key), description,
                                insert_text=f"{key}:" if block else f"{key}: "))
    return items


def _origin(kind, key):
    origin = ((keyword_metadata().get(kind) or {}).get(key) or {}).get("origin")
    return {"linkml": "LinkML keyword", "cogl": "COGL keyword"}.get(origin)


def _fixed_values(schemas):
    items, seen = [], set()
    for schema in schemas:
        for value in schema.get("enum") or []:
            if value not in seen:
                seen.add(value)
                items.append(Completion(str(value), "value", None, schema.get("description")))
        types = schema.get("type")
        types = types if isinstance(types, list) else [types]
        if "boolean" in types:
            for value in ("true", "false"):
                if value not in seen:
                    seen.add(value)
                    items.append(Completion(value, "value", "boolean", schema.get("description")))
    return items


# --- Hover ------------------------------------------------------------------------------
def hover(path, line, character, workspace):
    kind = workspace.kind_of(path)
    text = workspace.text(path)
    grammar = workspace.grammar_of(path)
    if kind is None or text is None or (grammar is not None and grammar.problem):
        return None
    found = word_at(text, line, character)
    if found is None:
        return None
    word, start, end = found
    tree = workspace.outline(path, text)
    ctx = cursor_context(text, line, end, tree)
    if ctx is None:
        return None
    where = ((line, start), (line, end))
    if ctx.mode == "key" and ctx.prefix == word:
        keys = _keys_at(kind, ctx.path)
        if word in keys:
            if grammar is not None:  # a project's grammar has no page in the COGL reference
                markdown = f"**{word}** — {kind} key" + (f"\n\n{keys[word]}" if keys[word] else "")
                return Hover(markdown, where)
            return Hover(_keyword_markdown(kind, word, keys[word], workspace.docs_url), where)
    if grammar is not None:
        return None
    model = workspace.model_state(folder_of(path)).model
    markdown = _name_markdown(model, word) if model is not None else None
    return Hover(markdown, where) if markdown else None


def keyword_link(docs_url, kind, word):
    return f"{docs_url}/reference/{kind}/#{word}"


def _keyword_markdown(kind, word, description, docs_url):
    meta = (keyword_metadata().get(kind) or {}).get(word) or {}
    origin = {"linkml": "from LinkML", "cogl": "COGL's own"}.get(meta.get("origin"), "")
    parts = [f"**{word}** — {kind} keyword" + (f", {origin}" if origin else "")]
    if description:
        parts.append(description)
    if meta.get("linkml_note"):
        parts.append(f"*Difference from LinkML:* {meta['linkml_note']}")
    if meta.get("example"):
        parts.append(f"```yaml\n{str(meta['example']).rstrip()}\n```")
    parts.append(f"[Reference]({keyword_link(docs_url, kind, word)})")
    return "\n\n".join(parts)


def _declared_in(model, type_name, attribute):
    raw = model.data.get("types") or {}
    t = model.types[type_name]
    for name in list(t.lineage) + sorted(t.accepted_as - set(t.lineage)):
        if attribute in ((raw.get(name) or {}).get("attributes") or {}):
            return name
    return type_name


def _attribute_line(name, spec, origin=None):
    spec = spec or {}
    facts = [spec.get("range", "string")]
    if spec.get("required"):
        facts.append("required")
    if spec.get("multivalued"):
        facts.append("multivalued")
    line = f"- `{name}`: {', '.join(facts)}"
    if origin:
        line += f" (from {origin})"
    if spec.get("description"):
        line += f" — {spec['description']}"
    return line


def _type_markdown(model, name):
    t = model.types[name]
    flags = [f for f, on in (("abstract", t.abstract), ("mixin", t.mixin)) if on]
    parts = [f"**{name}** — {'mixin' if t.mixin else 'type'}" + (f" ({', '.join(flags)})" if flags and not t.mixin
                                                                   else "")]
    if t.description:
        parts.append(t.description.strip())
    parts.append("Lineage: " + " → ".join(t.lineage))
    mixins = sorted(t.accepted_as - set(t.lineage))
    if mixins:
        parts.append("Mixins: " + ", ".join(mixins))
    if t.storage:
        store = f"Storage: `{t.storage}`"
        if t.key:
            store += f" · key: `{t.key}`"
        if t.index:
            store += f" · index: `{t.index}`"
        parts.append(store)
    if t.attributes:
        lines = [_attribute_line(attr, spec, None if (origin := _declared_in(model, name, attr)) == name else origin)
                 for attr, spec in t.attributes.items()]
        parts.append("Attributes:\n" + "\n".join(lines))
    if t.unique_keys:
        parts.append("Unique keys: " + "; ".join(f"`{k}` ({', '.join(v)})" for k, v in t.unique_keys.items()))
    if t.rules:
        parts.append("Rules:\n" + "\n".join(f"- {(r or {}).get('description', '')}" for r in t.rules))
    return "\n\n".join(parts)


def _side(model, side):
    accepted = model.accepted_types(side)
    text = ", ".join(side)
    return text + (f" (accepts {', '.join(accepted)})" if accepted and list(accepted) != list(side) else "")


def _relationship_markdown(model, name):
    rel = model.relationships[name]
    parts = [f"**{name}** — relationship ({rel.storage})"]
    if rel.description:
        parts.append(rel.description.strip())
    parts.append(f"From: {_side(model, rel.sources)}\n\nTo: {_side(model, rel.targets)}")
    restrictions = []
    if rel.required_from:
        restrictions.append(f"required from {', '.join(rel.required_from)}")
    if rel.single_source:
        restrictions.append("single source")
    if rel.transitive:
        restrictions.append("transitive")
    if restrictions:
        parts.append("Restrictions: " + "; ".join(restrictions))
    if rel.attributes:
        parts.append("Attributes:\n" + "\n".join(_attribute_line(a, s) for a, s in rel.attributes.items()))
    if rel.rules:
        parts.append("Rules:\n" + "\n".join(f"- {(r or {}).get('description', '')}" for r in rel.rules))
    if rel.proposal:
        parts.append(f"Proposal: `{rel.proposal}`")
    return "\n\n".join(parts)


def _enum_markdown(model, name):
    spec = (model.data.get("enums") or {}).get(name) or {}
    parts = [f"**{name}** — enum"]
    if spec.get("description"):
        parts.append(spec["description"])
    values = spec.get("permissible_values") or {}
    parts.append("Values:\n" + "\n".join(f"- `{v}`" + (f" — {(d or {}).get('description')}"
                                                         if (d or {}).get("description") else "")
                                         for v, d in values.items()))
    return "\n\n".join(parts)


def _name_markdown(model, word):
    if word in model.types:
        return _type_markdown(model, word)
    if word in model.relationships:
        return _relationship_markdown(model, word)
    if word in model.enums:
        return _enum_markdown(model, word)
    return None


# --- Definition -------------------------------------------------------------------------
def definition(path, line, character, workspace):
    kind = workspace.kind_of(path)
    text = workspace.text(path)
    if kind is None or text is None or workspace.grammar_of(path) is not None:
        return None
    found = word_at(text, line, character)
    if found is None:
        return None
    word = found[0]
    tree = workspace.outline(path, text)
    ctx = cursor_context(text, line, found[2], tree)
    field, holder = _field(ctx) if ctx is not None else (None, ())
    if kind == "pattern" and field in ("starts_from", "target"):
        for i in range(tree.item_count(("hops",))):
            entry = tree.entry(("hops", i), "id")
            if entry is not None and scalar(entry.value) == word:
                return Location(Path(path), _value_range(entry, word))
    if kind == "adapter" and field in ("from", "to", "target") and holder[:1] in (("relationships",), ("fact",)):
        entry = tree.entry(("entities",), word)
        if entry is not None:
            return Location(Path(path), ((entry.line, entry.column), (entry.line, entry.column + len(word))))
    ontology = Path(folder_of(path)) / "ontology.yaml"
    ontology_tree = workspace.outline(ontology)
    if ontology_tree is None:
        return None
    for section in ("types", "enums"):
        entry = ontology_tree.entry((section,), word)
        if entry is not None:
            return Location(ontology, ((entry.line, entry.column), (entry.line, entry.column + len(word))))
    for i in range(ontology_tree.item_count(("relationships",))):
        entry = ontology_tree.entry(("relationships", i), "name")
        if entry is not None and scalar(entry.value) == word:
            return Location(ontology, _value_range(entry, word))
    return None


def _value_range(entry, word):
    column = entry.value_column or entry.column
    return (entry.line, column), (entry.line, column + len(word))

