"""Reference pages of the documentation site, generated from the grammars.

  python -m cogl.refdocs [--out DIR] [--check]

writes DIR/{ontology,adapter,pattern}.md (default: cogl/docs/reference). Each
page has one entry per keyword of the grammar, with an anchor equal to the
keyword (the language server links to <docs_url>/reference/<kind>/#<keyword>):
where it appears (its paths in the grammar), the description, the kind of
value, the accepted values, whether it is required, its origin (LinkML or
COGL), an example and the note about LinkML.

The descriptions come from the grammars; origin, example and note come from
grammar/keywords.yaml. With --check nothing is written: the command fails when
a keyword has no metadata or a page on disk differs from the generated one.
The page text is in Portuguese, like the rest of the site.
"""
import argparse
import sys
from functools import lru_cache
from pathlib import Path

import yaml

from cogl import language

KINDS = ("ontology", "adapter", "pattern")
METADATA = language.GRAMMAR_DIR / "keywords.yaml"
DEFAULT_OUT = Path(__file__).resolve().parents[2] / "docs" / "reference"
ORIGINS = {"linkml": "LinkML", "cogl": "COGL (própria)"}

# Name shown in a path for the keys of a map, by the key that holds the map.
PLACEHOLDERS = {
    "types": "<Type>", "enums": "<Enum>", "attributes": "<property>", "permissible_values": "<value>",
    "slot_conditions": "<property>", "unique_keys": "<key>", "definitions": "<term>",
    "entities": "<local_name>", "fields": "<field>", "values": "<raw_value>", "fixed": "<field>",
}
TITLES = {"ontology": "Ontologia", "adapter": "Adaptador de fonte", "pattern": "Padrão de investigação"}
FILES = {"ontology": "ontology.yaml", "adapter": "adapters/<fonte>.yaml", "pattern": "patterns/<técnica>.yaml"}
JSON_TYPES = {"string": "texto", "boolean": "booleano", "integer": "número inteiro", "number": "número",
              "array": "lista", "object": "mapa", "null": "`null`"}
PLURALS = {"texto": "textos", "mapa": "mapas", "booleano": "booleanos", "número": "números",
           "número inteiro": "números inteiros"}


@lru_cache(maxsize=None)
def metadata():
    """{kind: {keyword: {origin, example, linkml_note?}}} from grammar/keywords.yaml."""
    return yaml.safe_load(METADATA.read_text(encoding="utf-8"))


# --- Walking a grammar ----------------------------------------------------------------
def _resolve(schema, root, chain=()):
    """The schema with its $ref followed; local keys (like description) win. Returns (schema, chain)."""
    while isinstance(schema, dict) and "$ref" in schema:
        name = schema["$ref"].rsplit("/", 1)[-1]
        if name in chain:
            break
        chain = chain + (name,)
        local = {k: v for k, v in schema.items() if k != "$ref"}
        schema = {**root["$defs"][name], **local}
    return schema, chain


def occurrences(schema):
    """[(keyword, path, resolved subschema, required)] for every key reachable from the root of a grammar."""
    found = []

    def walk(node, path, chain):
        node, chain = _resolve(node, schema, chain)
        if not isinstance(node, dict):
            return
        required = set(node.get("required") or [])
        for key, sub in (node.get("properties") or {}).items():
            resolved, _ = _resolve(sub, schema, chain)
            found.append((key, path + (key,), resolved, key in required))
            walk(sub, path + (key,), chain)
        extra = node.get("additionalProperties")
        if isinstance(extra, dict):
            holder = path[-1] if path else ""
            walk(extra, path + (PLACEHOLDERS.get(holder, "<name>"),), chain)
        if isinstance(node.get("items"), dict):
            walk(node["items"], path + ("[]",), chain)
        for alternative in node.get("oneOf") or []:
            walk(alternative, path, chain)

    walk(schema, (), ())
    return found


def all_keywords(schema):
    """Every key of every 'properties' map of a grammar, reachable or not."""
    keys = set()
    if isinstance(schema, dict):
        keys |= set(schema.get("properties") or {})
        for value in schema.values():
            keys |= all_keywords(value)
    elif isinstance(schema, list):
        for value in schema:
            keys |= all_keywords(value)
    return keys


def format_path(path):
    text = ""
    for part in path:
        text += "[]" if part == "[]" else (f".{part}" if text else part)
    return text


# --- Describing a value ---------------------------------------------------------------
def value_kind(schema, root):
    schema, _ = _resolve(schema, root)
    if not isinstance(schema, dict):
        return "qualquer"
    if "oneOf" in schema:
        return " ou ".join(value_kind(alt, root) for alt in schema["oneOf"])
    if "enum" in schema:
        return "texto"
    types = schema.get("type")
    if types is None:
        return "qualquer"
    names = []
    for type_ in types if isinstance(types, list) else [types]:
        name = JSON_TYPES.get(type_, type_)
        if type_ == "array" and isinstance(schema.get("items"), dict):
            item = value_kind(schema["items"], root)
            name = f"lista de {PLURALS.get(item, item)}"
        names.append(name)
    return " ou ".join(names)


def accepted(schema, root):
    schema, _ = _resolve(schema, root)
    if not isinstance(schema, dict):
        return []
    notes = []
    if "enum" in schema:
        notes.append("um de " + ", ".join(f"`{v}`" for v in schema["enum"]))
    if "pattern" in schema:
        notes.append(f"segue `{schema['pattern']}`")
    if "minimum" in schema:
        notes.append(f"a partir de {schema['minimum']}")
    if schema.get("minItems", 0) >= 1 or schema.get("minProperties", 0) >= 1:
        notes.append("não pode ser vazio")
    if schema.get("uniqueItems"):
        notes.append("sem itens repetidos")
    names = schema.get("propertyNames")
    if isinstance(names, dict):
        names, _ = _resolve(names, root)
        if "pattern" in names:
            notes.append(f"nomes seguem `{names['pattern']}`")
    if isinstance(schema.get("items"), dict):
        notes += [f"cada item: {n}" for n in accepted(schema["items"], root)]
    for alternative in schema.get("oneOf") or []:
        notes += accepted(alternative, root)
    return list(dict.fromkeys(notes))


# --- Rendering ------------------------------------------------------------------------
def entries(schema):
    """{keyword: [(paths, description, value, accepted, required)]}, keywords sorted, groups in grammar order."""
    grouped = {}
    for keyword, path, sub, required in occurrences(schema):
        facts = (" ".join(str(sub.get("description", "")).split()), value_kind(sub, schema),
                 "; ".join(accepted(sub, schema)), required)
        groups = grouped.setdefault(keyword, {})
        groups.setdefault(facts, []).append(format_path(path))
    return {k: [(paths,) + facts for facts, paths in grouped[k].items()] for k in sorted(grouped)}


def render(kind, schema=None, meta=None):
    """Text of the reference page of one kind of file."""
    schema = schema if schema is not None else language.grammar(kind)
    meta = meta if meta is not None else metadata().get(kind, {})
    found = entries(schema)
    lines = [
        f"# Referência: {TITLES[kind].lower()}",
        "",
        f"<!-- Gerada por `python -m cogl.refdocs` a partir de `cogl/src/cogl/grammar/{kind}.schema.yaml` "
        "e `keywords.yaml`. Não edite à mão. -->",
        "",
        f"Palavras do arquivo `{FILES[kind]}`. A descrição de cada uma vem da gramática "
        f"(`{kind}.schema.yaml`), em inglês, como aparece no editor. Os caminhos usam `[]` para "
        "\"cada item da lista\" e `<...>` para um nome escolhido por quem escreve.",
        "",
        " · ".join(f"[`{k}`](#{k})" for k in found),
        "",
    ]
    for keyword, groups in found.items():
        info = meta.get(keyword) or {}
        lines += [f"## `{keyword}` {{ #{keyword} }}", "",
                  f"**Origem:** {ORIGINS.get(info.get('origin'), '?')}", ""]
        for paths, description, value, accepted_values, required in groups:
            lines.append("**Onde aparece:** " + ", ".join(f"`{p}`" for p in paths))
            lines.append("")
            lines.append(f"- **Descrição:** {description or '—'}")
            lines.append(f"- **Valor:** {value}")
            lines.append(f"- **Valores aceitos:** {accepted_values or '—'}")
            lines.append(f"- **Obrigatória:** {'sim' if required else 'não'}")
            lines.append("")
        if info.get("linkml_note"):
            lines += [f"**Diferença em relação ao LinkML:** {' '.join(str(info['linkml_note']).split())}", ""]
        if info.get("example"):
            lines += ["**Exemplo:**", "", "```yaml", str(info["example"]).rstrip("\n"), "```", ""]
    return "\n".join(lines).rstrip("\n") + "\n"


# --- Checks ---------------------------------------------------------------------------
def metadata_problems(schemas=None, meta=None):
    """Keywords without metadata, metadata without keyword and bad origins, as messages."""
    meta = meta if meta is not None else metadata()
    problems = []
    for kind in KINDS:
        schema = (schemas or {}).get(kind) or language.grammar(kind)
        in_grammar = {keyword for keyword, _, _, _ in occurrences(schema)} | all_keywords(schema)
        entries_ = (meta or {}).get(kind) or {}
        for keyword in sorted(in_grammar - set(entries_)):
            problems.append(f"{kind}: keyword {keyword!r} has no entry in keywords.yaml")
        for keyword in sorted(set(entries_) - in_grammar):
            problems.append(f"{kind}: keywords.yaml has {keyword!r}, which is not in the grammar")
        for keyword, info in sorted(entries_.items()):
            if not isinstance(info, dict) or info.get("origin") not in ORIGINS:
                problems.append(f"{kind}: {keyword}: origin must be one of {', '.join(ORIGINS)}")
    return problems


def stale_pages(out=DEFAULT_OUT, schemas=None, meta=None):
    """Kinds whose page on disk is missing or differs from the generated one."""
    stale = []
    for kind in KINDS:
        path = Path(out) / f"{kind}.md"
        page = render(kind, (schemas or {}).get(kind), (meta or {}).get(kind) if meta else None)
        if not path.exists() or path.read_text(encoding="utf-8") != page:
            stale.append(kind)
    return stale


def write(out=DEFAULT_OUT):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for kind in KINDS:
        (out / f"{kind}.md").write_text(render(kind), encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m cogl.refdocs", description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="folder of the reference pages")
    parser.add_argument("--check", action="store_true", help="write nothing; fail if a page is stale")
    args = parser.parse_args(argv)
    problems = metadata_problems()
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    if args.check:
        stale = stale_pages(args.out)
        for kind in stale:
            print(f"{args.out}/{kind}.md is stale; run python -m cogl.refdocs", file=sys.stderr)
        return 1 if stale else 0
    write(args.out)
    print(f"wrote {', '.join(f'{k}.md' for k in KINDS)} to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
