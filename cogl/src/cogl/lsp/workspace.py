"""The files the language server answers for, and the ontology each one uses.

An ontology folder holds ``ontology.yaml``, ``adapters/*.yaml`` and
``patterns/*.yaml``. Adapters and patterns are checked against the ontology of
their folder. The text of an open file wins over the file on disk, so a type
added to an open ontology is seen by the patterns before it is saved.

The resolved model is kept per folder and rebuilt only when the text of the
ontology changes. When the ontology in use has errors, the last valid model of
the folder is kept (``ModelState.stale``) so that adapters and patterns are
still checked and completed.
"""
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from cogl import language, model as ontology_model
from cogl.lsp import context
from cogl.problems import Problem

DEFAULT_PATTERNS = ("**/ontology.yaml", "**/adapters/*.yaml", "**/patterns/*.yaml")
DEFAULT_DOCS_URL = "http://127.0.0.1:8000"


def glob_to_regex(pattern):
    """Regular expression for a glob with ``**`` (any folders), ``*`` and ``?``, matched on '/' paths."""
    out, i = "", 0
    if not pattern.startswith(("/", "**")):
        out = "(?:.*/)?"
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out += "(?:.*/)?"
            i += 3
        elif pattern.startswith("**", i):
            out += ".*"
            i += 2
        elif pattern[i] == "*":
            out += "[^/]*"
            i += 1
        elif pattern[i] == "?":
            out += "[^/]"
            i += 1
        else:
            out += re.escape(pattern[i])
            i += 1
    return re.compile(out)


def kind_of(path):
    """ontology, adapter or pattern from the name and folder of a file; None for other files."""
    path = Path(path)
    if path.suffix not in (".yaml", ".yml"):
        return None
    if path.name in ("ontology.yaml", "ontology.yml"):
        return "ontology"
    return {"adapters": "adapter", "patterns": "pattern"}.get(path.parent.name)


def folder_of(path):
    """The ontology folder of a COGL file."""
    path = Path(path)
    return path.parent if kind_of(path) == "ontology" else path.parent.parent


def _key(path):
    return os.path.abspath(str(path))


@dataclass
class ModelState:
    """The ontology a folder uses right now."""
    folder: Path
    path: Path                        # the folder's ontology.yaml
    text: str | None                  # its text (open or on disk); None when there is none
    data: dict | None = None          # parsed text, when it has no errors
    model: object = None              # resolved model: of the text, or the last valid one when stale
    problems: list = field(default_factory=list)   # errors of the text
    stale: bool = False               # the model is the last valid one, not the one of the text


class Workspace:
    def __init__(self, file_patterns=None, docs_url=DEFAULT_DOCS_URL):
        self.file_patterns = tuple(file_patterns or DEFAULT_PATTERNS)
        self._patterns = [glob_to_regex(p) for p in self.file_patterns]
        self.docs_url = (docs_url or DEFAULT_DOCS_URL).rstrip("/")
        self.open = {}          # absolute path -> text
        self._states = {}       # folder -> ModelState of the last text seen
        self._last_valid = {}   # folder -> (text, data, model)
        self._outlines = {}     # absolute path -> (text, outline)

    # --- files ---
    def is_cogl(self, path):
        """True for a file the server answers for: it matches the patterns and is a COGL kind."""
        posix = Path(_key(path)).as_posix()
        return kind_of(path) is not None and any(p.fullmatch(posix) for p in self._patterns)

    def set_text(self, path, text):
        self.open[_key(path)] = text

    def close(self, path):
        self.open.pop(_key(path), None)

    def text(self, path):
        """Open text of a file, else its text on disk, else None."""
        key = _key(path)
        if key in self.open:
            return self.open[key]
        try:
            return Path(key).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return None

    def open_dependents(self, folder):
        """Open adapters and patterns of an ontology folder."""
        folder = _key(folder)
        return [p for p in self.open if kind_of(p) in ("adapter", "pattern") and _key(folder_of(p)) == folder]

    def outline(self, path, text=None):
        """Outline of a file's current text, kept while the text does not change."""
        text = self.text(path) if text is None else text
        if text is None:
            return None
        key = _key(path)
        cached = self._outlines.get(key)
        if cached and cached[0] == text:
            return cached[1]
        tree = context.outline(text)
        self._outlines[key] = (text, tree)
        return tree

    # --- ontology ---
    def model_state(self, folder):
        folder = Path(_key(folder))
        path = folder / "ontology.yaml"
        text = self.text(path)
        cached = self._states.get(folder)
        if cached is not None and cached.text == text:
            return cached
        state = ModelState(folder, path, text)
        if text is not None:
            data, problems = language.check_text(text, "ontology")
            built = None
            if not problems:
                try:
                    built = ontology_model.build(data)
                except (KeyError, TypeError, ValueError, AttributeError) as error:
                    problems = [Problem(f"ontology: cannot resolve the model: {error}", target="document")]
            if built is not None:
                state.data, state.model = data, built
                self._last_valid[folder] = (text, data, built)
            else:
                state.problems = problems
                last = self._last_valid.get(folder) or self._valid_on_disk(path, text)
                if last is not None:
                    state.model, state.stale = last[2], True
        self._states[folder] = state
        return state

    def _valid_on_disk(self, path, open_text):
        """(text, data, model) of the saved ontology when it is valid and differs from the open text."""
        try:
            disk = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return None
        if disk == open_text:
            return None
        data, problems = language.check_text(disk, "ontology")
        if problems:
            return None
        try:
            return disk, data, ontology_model.build(data)
        except (KeyError, TypeError, ValueError, AttributeError):
            return None
