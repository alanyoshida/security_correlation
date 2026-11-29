"""The examples and commands of the documentation pages, read so tests can run them.

Two kinds of fenced block are picked up, each by an HTML comment right before it:

  <!-- check: ontology|adapter|pattern [file=PATH] -->
  ```yaml
  ...
  ```
      A YAML example that must be valid. An ontology example is a piece of an
      ontology: it is merged into the ontology built so far on the same page
      (which starts as a copy of a base ontology) and the result is checked.
      Maps are merged key by key; in a list, an item with the `name` of an
      existing item is merged into it, an item equal to an existing one is
      left out and any other item is added at the end. An
      adapter or pattern example is a whole file, checked against the model
      of the ontology built so far. `file=PATH` says where a page tells the
      reader to save the block.

  <!-- run --> or <!-- run: GROUP -->
  ```console
  $ command
  expected output
  ```
      Commands to run, each line starting with "$ ", followed by what it prints.
      A group (for example "install") lets a test run some blocks apart.
"""
import copy
import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from cogl import checks, language, model as ontology_model

KINDS = ("ontology", "adapter", "pattern")
_FENCE = re.compile(r"^```(\w*)\s*$")
_CHECK = re.compile(r"^<!--\s*check:\s*(\w+)(?:\s+file=(\S+))?\s*-->\s*$")
_RUN = re.compile(r"^<!--\s*run(?::\s*(\w+))?\s*-->\s*$")


@dataclass
class Block:
    number: int        # position among the blocks of its kind on the page, from 1
    line: int          # line of the opening fence, from 1
    language: str      # language of the fence (yaml, console)
    text: str
    check: str = None  # ontology, adapter or pattern for a checked example
    file: str = None
    run: str = None    # group of a block to run: "default" or the name after "run:"


def blocks(text):
    """Every fenced block of a page, with the marker right before it, if any."""
    found, lines, i = [], text.split("\n"), 0
    while i < len(lines):
        opening = _FENCE.match(lines[i])
        if not opening:
            i += 1
            continue
        end = next((j for j in range(i + 1, len(lines)) if lines[j].strip() == "```"), len(lines))
        previous = next((lines[j] for j in range(i - 1, -1, -1) if lines[j].strip()), "")
        check, run = _CHECK.match(previous.strip()), _RUN.match(previous.strip())
        found.append(Block(0, i + 1, opening.group(1), "\n".join(lines[i + 1:end]) + "\n",
                           check.group(1) if check else None, check.group(2) if check else None,
                           (run.group(1) or "default") if run else None))
        i = end + 1
    for kind in ("check", "run"):
        marked = [b for b in found if (b.check if kind == "check" else b.run)]
        for number, block in enumerate(marked, 1):
            block.number = number
    return found


def examples(text):
    return [b for b in blocks(text) if b.check]


def unmarked_yaml(text):
    """YAML blocks without a check marker."""
    return [b for b in blocks(text) if b.language == "yaml" and not b.check]


def commands(block):
    """[(command, expected output)] of one console block."""
    found = []
    for line in block.text.rstrip("\n").split("\n"):
        if line.startswith("$ "):
            found.append([line[2:], []])
        elif found:
            found[-1][1].append(line)
    return [(command, "\n".join(output).strip("\n")) for command, output in found]


def sessions(text, group="default"):
    """[(command, expected output)] of the blocks of a group marked to run, in order."""
    return [pair for block in blocks(text) if block.run == group for pair in commands(block)]


def merge(base, piece):
    """`piece` merged into a copy of `base` (see the module docstring)."""
    if isinstance(base, dict) and isinstance(piece, dict):
        result = dict(base)
        for key, value in piece.items():
            result[key] = merge(base[key], value) if key in base else copy.deepcopy(value)
        return result
    if isinstance(base, list) and isinstance(piece, list):
        result = list(base)
        for item in piece:
            if item in result:
                continue
            name = item.get("name") if isinstance(item, dict) else None
            at = next((i for i, old in enumerate(result) if name and isinstance(old, dict) and old.get("name") == name),
                      None)
            if at is None:
                result.append(copy.deepcopy(item))
            else:
                result[at] = merge(result[at], item)
        return result
    return copy.deepcopy(piece)


def check_page(text, base_ontology):
    """(errors, ontology built by the page). Each error says which example failed and why."""
    ontology = copy.deepcopy(base_ontology)
    errors = []
    for block in examples(text):
        where = f"example {block.number} (line {block.line}, {block.check})"
        if block.check not in KINDS:
            errors.append(f"{where}: unknown kind; use one of {', '.join(KINDS)}")
            continue
        try:
            data = language.load_yaml(block.text)
        except language.LanguageError as error:
            errors += [f"{where}: {e}" for e in error.errors]
            continue
        if block.check == "ontology":
            merged = merge(ontology, data or {})
            found = language.check_shape(merged, "ontology") or language.check_meaning(merged)
            if not found:
                ontology = merged
        else:
            if language.check_shape(ontology, "ontology") or language.check_meaning(ontology):
                errors.append(f"{where}: the ontology of the page is not valid")
                continue
            check = checks.validate_adapter if block.check == "adapter" else checks.validate_pattern
            found = check(ontology_model.build(ontology), data, f"{block.check} example")
        errors += [f"{where}: {e}" for e in found]
    return errors, ontology


def check_pages(paths, base_folder, root=None):
    """Errors of the marked examples of every page, as 'page: example N (...): reason'.

    Pages are named by their path relative to `root` when it is given."""
    base = language.load_yaml((Path(base_folder) / "ontology.yaml").read_text(encoding="utf-8"))
    errors = []
    for path in map(Path, paths):
        name = path.relative_to(root).as_posix() if root else path.name
        found, _ = check_page(path.read_text(encoding="utf-8"), base)
        errors += [f"{name}: {e}" for e in found]
    return errors
