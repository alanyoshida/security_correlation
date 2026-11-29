// Small Language Server Protocol client for Monaco, over the portal's WebSocket bridge (design P11).
// It uses only what the COGL server answers: open and change documents, diagnostics,
// completion, hover and go to definition. File names are file:///workspace/ontology/...
import { monaco } from "./monaco";
import { users } from "./auth";

export const ROOT = "file:///workspace";
type Pending = { resolve: (v: any) => void; reject: (e: Error) => void };
export type BridgeInfo = { role: string; can_save: boolean };

export class CoglClient {
  private ws: WebSocket | null = null;
  private nextId = 1;
  private pending = new Map<number, Pending>();
  private versions = new Map<string, number>();
  private disposables: monaco.IDisposable[] = [];
  onClose: (reason: string) => void = () => {};

  async connect(): Promise<BridgeInfo> {
    const user = await users.getUser();
    if (!user) throw new Error("no session");
    const scheme = window.location.protocol === "https:" ? "wss" : "ws";
    const ws = new WebSocket(`${scheme}://${window.location.host}/api/lsp`);
    this.ws = ws;
    const info = await new Promise<BridgeInfo>((resolve, reject) => {
      ws.onopen = () => ws.send(JSON.stringify({ token: user.access_token }));
      ws.onclose = (e) => { reject(new Error(e.reason || `closed (${e.code})`)); this.onClose(e.reason || `closed (${e.code})`); };
      ws.onmessage = (e) => {
        const m = JSON.parse(e.data);
        if (m.bridge === "ready") { ws.onmessage = (ev) => this.receive(JSON.parse(ev.data)); resolve(m); }
      };
    });
    await this.request("initialize", { processId: null, rootUri: ROOT, capabilities: {
      textDocument: { hover: { contentFormat: ["markdown", "plaintext"] }, completion: { completionItem: { snippetSupport: false, documentationFormat: ["markdown"] } },
        publishDiagnostics: {}, definition: {} } } });
    this.notify("initialized", {});
    return info;
  }

  close() {
    this.disposables.forEach((d) => d.dispose());
    this.ws?.close();
  }

  private send(message: object) {
    if (this.ws?.readyState === WebSocket.OPEN) this.ws.send(JSON.stringify({ jsonrpc: "2.0", ...message }));
  }

  request<T = any>(method: string, params: unknown): Promise<T> {
    const id = this.nextId++;
    this.send({ id, method, params });
    return new Promise<T>((resolve, reject) => this.pending.set(id, { resolve, reject }));
  }

  notify(method: string, params: unknown) {
    this.send({ method, params });
  }

  private receive(m: any) {
    if (m.id !== undefined && this.pending.has(m.id)) {
      const p = this.pending.get(m.id)!;
      this.pending.delete(m.id);
      m.error ? p.reject(new Error(m.error.message)) : p.resolve(m.result);
    } else if (m.method === "textDocument/publishDiagnostics") {
      const model = monaco.editor.getModel(monaco.Uri.parse(m.params.uri));
      if (model) monaco.editor.setModelMarkers(model, "cogl", m.params.diagnostics.map((d: any) => ({
        startLineNumber: d.range.start.line + 1, startColumn: d.range.start.character + 1,
        endLineNumber: d.range.end.line + 1, endColumn: d.range.end.character + 1, message: d.message,
        severity: d.severity === 1 ? monaco.MarkerSeverity.Error : monaco.MarkerSeverity.Warning, source: "cogl" })));
    }
  }

  open(model: monaco.editor.ITextModel) {
    const uri = model.uri.toString();
    this.versions.set(uri, 1);
    this.notify("textDocument/didOpen", { textDocument: { uri, languageId: "yaml", version: 1, text: model.getValue() } });
    this.disposables.push(model.onDidChangeContent(() => {
      const version = (this.versions.get(uri) ?? 1) + 1;
      this.versions.set(uri, version);
      this.notify("textDocument/didChange", { textDocument: { uri, version }, contentChanges: [{ text: model.getValue() }] });
    }));
  }

  registerProviders() {
    const position = (model: monaco.editor.ITextModel, p: monaco.Position) =>
      ({ textDocument: { uri: model.uri.toString() }, position: { line: p.lineNumber - 1, character: p.column - 1 } });
    const range = (r: any) => new monaco.Range(r.start.line + 1, r.start.character + 1, r.end.line + 1, r.end.character + 1);
    const text = (v: any) => (typeof v === "string" ? v : v?.value ?? "");
    this.disposables.push(
      monaco.languages.registerCompletionItemProvider("yaml", {
        triggerCharacters: [" ", ":", "[", "{", ",", "-"],
        provideCompletionItems: async (model, p) => {
          const result = await this.request("textDocument/completion", position(model, p));
          const items: any[] = Array.isArray(result) ? result : result?.items ?? [];
          const word = model.getWordUntilPosition(p);
          const fallback = new monaco.Range(p.lineNumber, word.startColumn, p.lineNumber, word.endColumn);
          return { suggestions: items.map((it) => ({
            label: it.label, kind: monaco.languages.CompletionItemKind.Keyword, detail: it.detail,
            documentation: it.documentation ? { value: text(it.documentation) } : undefined,
            insertText: it.textEdit?.newText ?? it.insertText ?? it.label,
            range: it.textEdit?.range ? range(it.textEdit.range) : fallback })) };
        },
      }),
      monaco.languages.registerHoverProvider("yaml", {
        provideHover: async (model, p) => {
          const h = await this.request("textDocument/hover", position(model, p));
          if (!h) return null;
          const contents = Array.isArray(h.contents) ? h.contents : [h.contents];
          return { contents: contents.map((c: any) => ({ value: text(c), isTrusted: false })), range: h.range ? range(h.range) : undefined };
        },
      }),
      monaco.languages.registerDefinitionProvider("yaml", {
        provideDefinition: async (model, p) => {
          const d = await this.request("textDocument/definition", position(model, p));
          const list = !d ? [] : Array.isArray(d) ? d : [d];
          return list.map((l: any) => ({ uri: monaco.Uri.parse(l.uri ?? l.targetUri), range: range(l.range ?? l.targetSelectionRange) }));
        },
      }),
    );
  }
}
