#!/usr/bin/env python3
"""Validates this project's ontology folder and its discovery proposals.

The language checks (ontology, adapters, patterns) come from the cogl package
(cogl/checks.py). This module adds what belongs to the project: the default
folder (this one) and the proposals in proposals/, checked against the
proposal grammar that discovery registers.

Usage: python3 ontology/validate.py [directory]
"""
import sys
from pathlib import Path

try:
    import discovery  # noqa: F401  registers the proposal grammar
except ImportError:  # run as a script: python3 ontology/validate.py
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    import discovery  # noqa: F401

from cogl import checks, language, model as ontology_model
from cogl.checks import as_list, duration, sides, validate_adapter, validate_pattern  # noqa: F401  (used by the project)

ROOT = Path(__file__).resolve().parent


def _dir(directory):
    return Path(directory) if directory else ROOT


def load_model(directory=None):
    """The resolved ontology. Raises language.LanguageError when the file is not valid."""
    return ontology_model.load(_dir(directory))


def load_pattern(technique, directory=None):
    return checks.load_pattern(technique, _dir(directory))


def load_adapters(directory=None):
    return checks.load_adapters(_dir(directory))


def validate_proposal(proposal, file_name):
    """Grammar errors of a proposal."""
    return [f"{file_name}: {e}" for e in language.check_shape(proposal, "proposal")]


def validate_all(directory=None, proposals_dir=None):
    """(model or None, pattern paths, errors) for the ontology directory and the proposals."""
    root = _dir(directory)
    model, patterns, _, errors = checks.validate_folder(root)
    if model is None:
        return None, patterns, errors
    from context import crown_jewels
    errors += crown_jewels.errors(root)
    proposals = Path(proposals_dir) if proposals_dir else root.parent / "proposals"
    for path in sorted(proposals.glob("*/*.yaml")):
        proposal = checks.read_yaml(path, errors)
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
