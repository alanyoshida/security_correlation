"""Style warnings for COGL files. They never make a file invalid.

  - a type, relationship or value list without description;
  - a value list declared in enums and never used as a range;
  - a relationship written below the approval marker without `proposal`.

Name conventions (CamelCase types, UPPER_SNAKE_CASE relationships) are not here:
the grammar already refuses other names.
"""
from pathlib import Path

from cogl import language
from cogl.problems import Problem

MARKER = "# --- Approved by proposal ---"


def lint_ontology(data, text=""):
    """Warnings for an already valid ontology file."""
    warnings = []
    for name, spec in (data.get("types") or {}).items():
        if not (spec or {}).get("description"):
            warnings.append(Problem(f"type {name}: description: missing; say what the type means",
                                    ("types", name), "key", "warning"))
    used = set()
    for spec in (data.get("types") or {}).values():
        used |= {(a or {}).get("range") for a in ((spec or {}).get("attributes") or {}).values()}
    for rel in data.get("relationships") or []:
        used |= {(a or {}).get("range") for a in (rel.get("attributes") or {}).values()}
    used |= {(a or {}).get("range") for a in ((data.get("edge_properties") or {}).get("attributes") or {}).values()}
    for name, spec in (data.get("enums") or {}).items():
        if name not in used:
            warnings.append(Problem(f"enum {name}: not used as the range of any property", ("enums", name), "key", "warning"))
        if not (spec or {}).get("description"):
            warnings.append(Problem(f"enum {name}: description: missing; say what the list is for",
                                    ("enums", name), "key", "warning"))
    below_marker = _names_below_marker(text)
    for i, rel in enumerate(data.get("relationships") or []):
        name = rel.get("name")
        if not rel.get("description"):
            warnings.append(Problem(f"relationship {name}: description: missing; say what the relationship means",
                                    ("relationships", i, "name"), "value", "warning"))
        if name in below_marker and not rel.get("proposal"):
            warnings.append(Problem(f"relationship {name}: proposal: missing below the approval marker; "
                                    "relationships written by hand go above it", ("relationships", i, "name"),
                                    "value", "warning"))
    return warnings


def _names_below_marker(text):
    names, below = set(), False
    for line in text.split("\n"):
        if line.strip() == MARKER:
            below = True
        elif below and line.strip().startswith("- name:"):
            names.add(line.split(":", 1)[1].strip())
        elif below and line and not line.startswith((" ", "#")):
            break
    return names


def lint_text(text, kind="ontology"):
    """Warnings for a file's text; none when it has errors (fix those first)."""
    if kind != "ontology":
        return []
    data, errors = language.check_text(text, kind)
    return [] if errors or data is None else lint_ontology(data, text)


def lint_folder(folder):
    """Warnings of an ontology folder, as 'file: message' strings."""
    path = Path(folder) / "ontology.yaml"
    return [w.with_prefix("ontology.yaml: ") for w in lint_text(path.read_text(encoding="utf-8"))]
