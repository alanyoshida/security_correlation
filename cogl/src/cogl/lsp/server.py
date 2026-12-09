"""The COGL language server over standard input and output (Language Server Protocol).

Start it with ``python -m cogl.lsp``. It answers for the files that match the
COGL patterns (``**/ontology.yaml``, ``**/adapters/*.yaml``,
``**/patterns/*.yaml`` by default) and ignores every other file.

Initialization options (all optional):

  docsUrl        base address of the documentation site, for the links of the
                 hover text (default http://127.0.0.1:8000, what mkdocs serve uses)
  filePatterns   list of globs of the files to answer for (default above)
  grammars       extra grammars for a project's own files: [{kind, schema, files}],
                 with the schema (JSON Schema in YAML) absolute or relative to the
                 workspace root, and the globs of its files. Those files get their
                 YAML and shape errors, key completion and key hover; a grammar that
                 cannot be used gives one warning on each of its files

This module only translates between the protocol and ``cogl.lsp.analysis``,
which holds the behavior and is tested without the protocol.
"""
import asyncio
import logging
import os

from lsprotocol import types
from pygls import uris
from pygls.lsp.server import LanguageServer

from cogl.lsp import analysis
from cogl.lsp.workspace import Workspace, folder_of, kind_of

DEBOUNCE_SECONDS = 0.3
VERSION = "0.1.0"

_SEVERITY = {"error": types.DiagnosticSeverity.Error, "warning": types.DiagnosticSeverity.Warning}
_KIND = {
    "keyword": types.CompletionItemKind.Keyword,
    "value": types.CompletionItemKind.Value,
    "type": types.CompletionItemKind.Class,
    "mixin": types.CompletionItemKind.Interface,
    "relationship": types.CompletionItemKind.Property,
    "enum": types.CompletionItemKind.Enum,
    "property": types.CompletionItemKind.Field,
    "reference": types.CompletionItemKind.Reference,
}

log = logging.getLogger(__name__)


class CoglLanguageServer(LanguageServer):
    def __init__(self):
        super().__init__("cogl", VERSION, text_document_sync_kind=types.TextDocumentSyncKind.Incremental)
        self.cogl = Workspace()
        self.uris = {}        # absolute path -> uri of the open COGL files
        self.pending = {}     # uri -> task waiting to publish its diagnostics

    # --- positions ---
    def lines_of(self, path):
        return (self.cogl.text(path) or "").split("\n")

    def to_core(self, path, position):
        """(line, character) in code points from a client position."""
        found = self.workspace.position_codec.position_from_client_units(self.lines_of(path), position)
        return found.line, found.character

    def to_client(self, path, core_range):
        lines = self.lines_of(path)
        codec = self.workspace.position_codec
        (start_line, start), (end_line, end) = core_range
        return types.Range(codec.position_to_client_units(lines, types.Position(start_line, start)),
                           codec.position_to_client_units(lines, types.Position(end_line, end)))

    def cogl_path(self, uri):
        """The file path of a uri the server answers for, or None."""
        path = uris.to_fs_path(uri)
        return path if path and self.cogl.is_cogl(path) else None

    # --- diagnostics ---
    def schedule(self, uri):
        task = self.pending.pop(uri, None)
        if task is not None:
            task.cancel()
        self.pending[uri] = asyncio.ensure_future(self._publish_later(uri))

    async def _publish_later(self, uri):
        try:
            await asyncio.sleep(DEBOUNCE_SECONDS)
        except asyncio.CancelledError:
            return
        self.pending.pop(uri, None)
        self.publish(uri)

    def publish(self, uri):
        path = self.cogl_path(uri)
        if path is None:
            return
        try:
            found = analysis.diagnostics(path, self.cogl)
        except Exception:  # a bug must not stop the server; it is logged and the file gets no diagnostics
            log.exception("diagnostics of %s failed", uri)
            found = []
        self.text_document_publish_diagnostics(types.PublishDiagnosticsParams(
            uri=uri,
            diagnostics=[types.Diagnostic(range=self.to_client(path, d.range), message=d.message,
                                          severity=_SEVERITY.get(d.severity, types.DiagnosticSeverity.Error),
                                          source="cogl") for d in found]))

    def changed(self, uri):
        """Text of an open file changed: check it, and its dependents when it is an ontology."""
        path = self.cogl_path(uri)
        if path is None:
            return
        self.cogl.set_text(path, self.workspace.get_text_document(uri).source)
        self.uris[self.cogl_key(path)] = uri
        self.schedule(uri)
        if kind_of(path) == "ontology":
            self.schedule_dependents(path)

    def schedule_dependents(self, ontology_path):
        for dependent in self.cogl.open_dependents(folder_of(ontology_path)):
            if dependent in self.uris:
                self.schedule(self.uris[dependent])

    @staticmethod
    def cogl_key(path):
        return os.path.abspath(str(path))


server = CoglLanguageServer()


@server.feature(types.INITIALIZE)
def initialize(ls, params):
    options = params.initialization_options if isinstance(params.initialization_options, dict) else {}
    patterns = options.get("filePatterns")
    root = uris.to_fs_path(params.root_uri) if params.root_uri else params.root_path
    if not root and params.workspace_folders:
        root = uris.to_fs_path(params.workspace_folders[0].uri)
    ls.cogl = Workspace(file_patterns=patterns if isinstance(patterns, list) and patterns else None,
                        docs_url=options.get("docsUrl") if isinstance(options.get("docsUrl"), str) else None,
                        grammars=options.get("grammars"), root=root)
    for grammar in ls.cogl.grammars:
        if grammar.problem:
            log.warning("grammar %s left out: %s", grammar.kind, grammar.problem)


@server.feature(types.TEXT_DOCUMENT_DID_OPEN)
def did_open(ls, params):
    ls.changed(params.text_document.uri)


@server.feature(types.TEXT_DOCUMENT_DID_CHANGE)
def did_change(ls, params):
    ls.changed(params.text_document.uri)


@server.feature(types.TEXT_DOCUMENT_DID_CLOSE)
def did_close(ls, params):
    uri = params.text_document.uri
    path = ls.cogl_path(uri)
    if path is None:
        return
    task = ls.pending.pop(uri, None)
    if task is not None:
        task.cancel()
    ls.cogl.close(path)
    ls.uris.pop(ls.cogl_key(path), None)
    ls.text_document_publish_diagnostics(types.PublishDiagnosticsParams(uri=uri, diagnostics=[]))
    if kind_of(path) == "ontology":
        ls.schedule_dependents(path)   # the saved ontology is now the one in use


@server.feature(types.TEXT_DOCUMENT_COMPLETION,
                types.CompletionOptions(trigger_characters=[" ", ":", "[", "{", ",", "-"]))
def completion(ls, params):
    path = ls.cogl_path(params.text_document.uri)
    if path is None:
        return None
    line, character = ls.to_core(path, params.position)
    items = []
    for c in analysis.completions(path, line, character, ls.cogl):
        insert = c.insert_text or c.label
        items.append(types.CompletionItem(
            label=c.label, kind=_KIND.get(c.kind), detail=c.detail, sort_text=c.sort_text,
            documentation=types.MarkupContent(types.MarkupKind.Markdown, c.documentation) if c.documentation else None,
            text_edit=types.TextEdit(ls.to_client(path, c.range), insert) if c.range else None,
            insert_text=None if c.range else insert))
    return types.CompletionList(is_incomplete=False, items=items)


@server.feature(types.TEXT_DOCUMENT_HOVER)
def hover(ls, params):
    path = ls.cogl_path(params.text_document.uri)
    if path is None:
        return None
    found = analysis.hover(path, *ls.to_core(path, params.position), ls.cogl)
    if found is None:
        return None
    return types.Hover(contents=types.MarkupContent(types.MarkupKind.Markdown, found.markdown),
                       range=ls.to_client(path, found.range))


@server.feature(types.TEXT_DOCUMENT_DEFINITION)
def definition(ls, params):
    path = ls.cogl_path(params.text_document.uri)
    if path is None:
        return None
    found = analysis.definition(path, *ls.to_core(path, params.position), ls.cogl)
    if found is None:
        return None
    return types.Location(uri=uris.from_fs_path(str(found.path)), range=ls.to_client(found.path, found.range))


def main():
    server.start_io()
