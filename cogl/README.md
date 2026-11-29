# COGL

COGL (Context Ontology Graph Language) is the language of the security context
graph's ontology, source adapters and investigation patterns. This package holds
the grammars, the reader and checks, the resolved model, the graph verifier, the
`cogl` command line, the language server and the documentation site.

Install in the project's virtual environment:

    python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt -e './cogl[lsp,docs]'
