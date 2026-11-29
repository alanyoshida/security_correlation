"""The Python code is in English: names, comments and docstrings.

Reads every .py file of the project packages and of the tests with tokenize and
ast, and looks for accented letters and common Portuguese words in:

  - NAME tokens (identifiers split at snake_case and CamelCase boundaries);
  - comments;
  - docstrings.

String literals are left out on purpose: they mix human-facing messages with
the keys and values of the data contract, which stay in Portuguese until the
data is converted. For the same reason, two kinds of text are not checked:

  - keyword-argument names at call sites, because they name Cypher parameters
    and node, edge and finding properties (for example ``nome=name``);
  - words of comments and docstrings that are quoted, or that look like code
    or paths (they contain ``_``, ``.``, ``/``, ``-`` and similar), because
    they cite data keys and file names.
"""
import ast
import io
import keyword
import re
import tokenize
import unicodedata
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGES = ("ontology", "context", "discovery", "synthetic", "tests", "cogl")

# Common Portuguese words. Words that are also English words or Python names
# ("do", "as", "os", "a", "e") are left out to avoid false alarms.
PORTUGUESE_WORDS = frozenset("""
    de da das dos para com que nao uma um umas uns se por mais quando cada sem
    tipo tipos relacao relacoes fonte fontes proposta propostas carga grafo fato fatos
    ontologia validar gerar ler gravar buscar resolver aplicar nome valor valores
    chave campo campos lista erro erros pendente pendentes aprovar rejeitar
    entao tambem isso este esta pelo pela sobre entre depois antes sao ser tem onde
    porque mesmo outro dados arquivo caminho destino origem saida resumo escopo
    recurso alvo achado achados
""".split())

CODE_LIKE = re.compile(r"[_./\-@<>=$*#\\:]")
QUOTED = re.compile(r"\"[^\"]*\"|'[^']*'|`[^`]*`")


def source_files():
    for package in PACKAGES:
        yield from sorted((ROOT / package).rglob("*.py"))


def strip_accents(text):
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def accented(text):
    return sorted({c for c in text if c.isalpha() and not c.isascii()})


def identifier_words(name):
    words = []
    for part in name.split("_"):
        words += re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+", part)
    return [w.lower() for w in words]


def prose_words(text):
    words = []
    for chunk in QUOTED.sub(" ", text).split():
        chunk = chunk.strip(".,;:!?()[]{}")
        if not chunk or CODE_LIKE.search(chunk):
            continue
        words += re.findall(r"[a-z]+", strip_accents(chunk).lower())
    return words


def call_keyword_positions(tokens):
    """Positions of NAME tokens used as keyword arguments at call sites (not in a def or lambda)."""
    positions = set()
    stack = []  # for each open bracket: True when it is the parameter list of a def
    pending_def = False
    significant = [t for t in tokens if t.type not in (tokenize.NL, tokenize.COMMENT, tokenize.NEWLINE)]
    for i, t in enumerate(significant):
        if t.type == tokenize.NAME and t.string == "def":
            pending_def = True
        elif t.type == tokenize.OP and t.string in "([{":
            stack.append(pending_def and t.string == "(")
            pending_def = False
        elif t.type == tokenize.OP and t.string in ")]}":
            stack.pop()
        elif (t.type == tokenize.NAME and stack and not stack[-1] and i + 1 < len(significant)
              and significant[i + 1].type == tokenize.OP and significant[i + 1].string == "="):
            positions.add(t.start)
    return positions


def problems(path):
    text = path.read_text(encoding="utf-8")
    rel = path.relative_to(ROOT)
    found = []

    def check(kind, line, content, words):
        letters = accented(content)
        bad = sorted({w for w in words if w in PORTUGUESE_WORDS})
        if letters or bad:
            found.append(f"{rel}:{line}: {kind} {content.strip()[:80]!r}: {' '.join(letters + bad)}")

    tokens = list(tokenize.generate_tokens(io.StringIO(text).readline))
    keyword_args = call_keyword_positions(tokens)
    for t in tokens:
        if t.type == tokenize.NAME and not keyword.iskeyword(t.string) and t.start not in keyword_args:
            check("name", t.start[0], t.string, identifier_words(t.string))
        elif t.type == tokenize.COMMENT:
            check("comment", t.start[0], t.string, prose_words(t.string))
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            doc = ast.get_docstring(node, clean=False)
            if doc:
                line = node.body[0].lineno
                for offset, doc_line in enumerate(doc.splitlines()):
                    check("docstring", line + offset, doc_line, prose_words(doc_line))
    return found


class EnglishCode(unittest.TestCase):
    def test_names_comments_and_docstrings_are_in_english(self):
        # The splitting itself, so that an empty result means something.
        self.assertEqual(identifier_words("carregarOntologia_de_HTTPFonte"),
                         ["carregar", "ontologia", "de", "http", "fonte"])
        self.assertEqual(prose_words('Lê a fonte "fonte_x" de data/fonte.yaml'), ["le", "a", "fonte", "de"])
        self.assertEqual(accented("relação"), ["ã", "ç"])
        files = list(source_files())
        self.assertGreater(len(files), 20)
        found = [p for path in files for p in problems(path)]
        self.assertEqual(found, [], "\n" + "\n".join(found))


if __name__ == "__main__":
    unittest.main()
