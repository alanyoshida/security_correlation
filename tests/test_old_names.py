"""No old data name of ontology/name_map.yaml is left in the code or in the data files.

Looks for every old name of the map (the left column), as a whole word, in:

  - the string literals of every .py file (docstrings are prose and are checked
    by tests/test_english_code.py instead). A literal with spaces is prose or a
    query: there only code-shaped names count (with "_" or ".", CamelCase or
    UPPER_CASE) and names right after ".", ":" or "$" (a Cypher property, label
    or parameter), because free text may be in Portuguese;
  - the keys and string values of every .yaml, .json and .csv file, except the
    free text written for people (FREE_TEXT_KEYS), which may be in any language.

Left out: experiments/, openspec/, docs/, the generated data in data/ (checked by
the generator test), tests/data/old_format/, the built docs site in cogl/site/ and the files that must know the old
names. Old names that are also normal English or too short to mean anything are
skipped (SKIPPED_WORDS, and every name of three letters or less). A hyphen is part of a
word, so names of synthetic resources ("ou-producao") are content, not data names;
the raw index prefix is looked for as "bruto-".
"""
import ast
import csv
import io
import json
import re
import tokenize
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
NAME_MAP = ROOT / "ontology" / "name_map.yaml"

SKIPPED_DIRS = {".git", "__pycache__", ".venv", "node_modules", "out", "site", "cogl.egg-info", ".vscode-test",
                ".astro", "dist"}  # .astro, dist: the build of the website, out of git
SKIPPED_TOP = {"experiments", "openspec", "docs", "data", ".claude"}
SKIPPED_PATHS = {"tests/data/old_format", "cogl/site"}  # cogl/site: the built docs site, out of git
# Files that must know the old names, and which ones (None: all of them).
KNOWS_OLD_NAMES = {
    "ontology/name_map.yaml": None,
    "ontology/migrate.py": None,
    "cogl/src/cogl/language.py": {"tipos", "versao"},     # detection of a file in the old format
    "cogl/src/cogl/grammar/legacy_keywords.yaml": None,   # keywords of the format before COGL 1.0
    "tests/test_migrate.py": None,                         # reads tests/data/old_format
    "tests/test_ontology_language.py": None,               # reads the name map of the old format
    "cogl/tests/test_language.py": None,                   # old keywords must be refused
    "tests/test_file_grammars.py": None,                   # old keywords must be refused
    "tests/test_ontology_and_generator.py": {"EnderecoRede", "contexto.alvo.id", "contexto"},
    "tests/test_old_names.py": None,
    "tests/test_english_code.py": None,                    # its list of Portuguese words
    "cogl/src/cogl/refdocs.py": {"texto", "fonte"},        # Portuguese text of the reference pages
}
FREE_TEXT_KEYS = {"summary", "description", "question", "activity", "expected_output", "scenario", "notes",
                  "justification", "reason", "name"}
# Old names that are also normal English words or abbreviations.
SKIPPED_WORDS = {"local", "original", "repo", "media", "diff"}
SECTIONS = ("types", "relationships", "node_properties", "edge_properties", "fact_fields", "indices", "sources",
            "normalizations", "key_names", "local_names", "spreadsheet_columns", "pending", "synthetic_files")


def old_names():
    m = yaml.safe_load(NAME_MAP.read_text(encoding="utf-8"))
    pairs = []
    for kind in m["keys"].values():
        pairs += kind.items()
    for section in SECTIONS:
        table = m[section]
        if section == "normalizations":
            for group in table.values():
                pairs += group.items()
        else:
            pairs += table.items()
    for group in m["values"].values():
        pairs += group.items()
    names = set()
    for old, new in pairs:
        old = str(old).rstrip("-/")
        if old != str(new).rstrip("-/") and len(old) > 3 and old not in SKIPPED_WORDS and "<" not in old:
            names.add(old)
    return names


def files():
    for path in sorted(ROOT.rglob("*")):
        rel = path.relative_to(ROOT)
        if not path.is_file() or set(rel.parts) & SKIPPED_DIRS or rel.parts[0] in SKIPPED_TOP:
            continue
        if any(str(rel).startswith(p) for p in SKIPPED_PATHS):
            continue
        if path.suffix in (".py", ".yaml", ".yml", ".json", ".csv"):
            yield path, str(rel)


def python_strings(text):
    """String literals that are not docstrings, as (line, text)."""
    docstrings = set()
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                docstrings.add(first.lineno)
    kinds = {tokenize.STRING} | {getattr(tokenize, n) for n in ("FSTRING_MIDDLE",) if hasattr(tokenize, n)}
    for t in tokenize.generate_tokens(io.StringIO(text).readline):
        if t.type in kinds and t.start[0] not in docstrings:
            yield t.start[0], t.string


def data_strings(data):
    """Keys and string values of parsed data, leaving out the free text."""
    if isinstance(data, dict):
        for key, value in data.items():
            yield str(key)
            if key not in FREE_TEXT_KEYS:
                yield from data_strings(value)
    elif isinstance(data, list):
        for item in data:
            yield from data_strings(item)
    elif isinstance(data, str):
        yield data


CODE_SHAPED = re.compile(r"[_.]|[a-z][A-Z]|^[A-Z]{2,}$")


def matches(pattern, piece):
    """Old names in one string. In prose or queries, only code-shaped ones or ones in a code position."""
    prose = bool(re.search(r"\s", piece))
    for m in pattern.finditer(piece):
        word = m.group(1)
        before = piece[m.start() - 1] if m.start() else ""
        if not prose or CODE_SHAPED.search(word) or (before and before in ".:$"):
            yield word
    if re.search(r"(?<![\w-])bruto-", piece):
        yield "bruto-"


def problems():
    names = old_names()
    pattern = re.compile(r"(?<![\w-])(" + "|".join(sorted(map(re.escape, names), key=len, reverse=True)) + r")(?![\w-])")
    found = []
    for path, rel in files():
        allowed = KNOWS_OLD_NAMES.get(rel, set())
        if rel in KNOWS_OLD_NAMES and allowed is None:
            continue
        text = path.read_text(encoding="utf-8")
        if path.suffix == ".py":
            pieces = list(python_strings(text))
        elif path.suffix == ".csv":
            pieces = [(0, cell) for row in csv.reader(io.StringIO(text)) for cell in row]
        else:
            data = json.loads(text) if path.suffix == ".json" else yaml.safe_load(text)
            pieces = [(0, s) for s in data_strings(data)]
        for line, piece in pieces:
            for word in matches(pattern, piece):
                if word not in allowed:
                    found.append(f"{rel}:{line or '-'}: {word!r} in {piece.strip()[:70]!r}")
    return found


class OldNames(unittest.TestCase):
    def test_the_search_finds_old_names(self):
        names = old_names()
        for name in ("EnderecoRede", "TEM_ENDERECO", "contexto.alvo.id", "nivel_de_origem", "achados", "bruto",
                     "fonte_x", "minusculas", "em_teste", "pendente"):
            self.assertIn(name, names)
        self.assertNotIn("id", names)
        pattern = re.compile(r"(?<![\w-])(" + "|".join(sorted(map(re.escape, names), key=len, reverse=True)) + r")(?![\w-])")
        self.assertEqual(list(matches(pattern, "MATCH (n:Entidade) WHERE r.fonte = $quando")),
                         ["Entidade", "fonte", "quando"])
        self.assertEqual(list(matches(pattern, "contexto.alvo.id")), ["contexto.alvo.id"])
        self.assertEqual(list(matches(pattern, "bruto-snyk")), ["bruto-"])
        self.assertEqual(list(matches(pattern, "Recurso sem dono definido")), [])
        self.assertEqual(list(matches(pattern, "ou-producao")), [])

    def test_no_old_data_name_is_left(self):
        found = problems()
        self.assertEqual(found, [], "\n" + "\n".join(found))


if __name__ == "__main__":
    unittest.main()
