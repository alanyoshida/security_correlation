"""Ontology discovery: proposes field mappings and relationships from the data.

Nothing here writes to the stores, except the isolated trial (discovery.trial)
and the approval (discovery.decision), which are triggered by a person.
"""

from pathlib import Path as _Path

from cogl import language as _language

# Proposals are a file of this project, not of the language: register their grammar.
_language.register_grammar("proposal", _Path(__file__).resolve().parent / "grammar" / "proposal.schema.yaml")
