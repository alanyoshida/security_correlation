// Editor: the ontology and the patterns with the COGL language server; saving creates an edit proposal (spec ontology-editor).
import { monaco } from "../monaco";
import { useEffect, useRef, useState } from "react";
import { api, errorText } from "../api";
import { FilePicker } from "../components/FilePicker";
import { Failure } from "../components/TrialPicker";
import { take, type DraftHandoff, type SuggestionHandoff } from "../handoff";
import { CoglClient, ROOT } from "../lsp";
import { useCan } from "../session";

type File = { path: string; text: string; editable: boolean; reason: string | null };

export function EditorScreen() {
  const canSave = useCan("tester");
  const box = useRef<HTMLDivElement>(null);
  const editor = useRef<monaco.editor.IStandaloneCodeEditor | null>(null);
  const client = useRef<CoglClient | null>(null);
  const originals = useRef(new Map<string, string>());
  const [files, setFiles] = useState<File[]>([]);
  const [current, setCurrent] = useState("ontology.yaml");
  const [status, setStatus] = useState("conectando ao servidor de linguagem…");
  const [problems, setProblems] = useState({ errors: 0, warnings: 0 });
  const [summary, setSummary] = useState("");
  const [saved, setSaved] = useState<{ id: string; commit: string; files: string[] } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [draft, setDraft] = useState<DraftHandoff | null>(null);
  const [suggestion, setSuggestion] = useState<SuggestionHandoff | null>(null);
  const [showDiff, setShowDiff] = useState(false);
  const [dirty, setDirty] = useState<Set<string>>(new Set());
  const diffBox = useRef<HTMLDivElement>(null);
  const dark = window.matchMedia("(prefers-color-scheme: dark)").matches;

  useEffect(() => {
    let alive = true;
    const c = new CoglClient();
    client.current = c;
    editor.current = monaco.editor.create(box.current!, { theme: dark ? "vs-dark" : "vs", automaticLayout: true,
      minimap: { enabled: false }, fontSize: 13, tabSize: 2, insertSpaces: true });
    if (import.meta.env.DEV) (window as any).__coglEditor = editor.current; // for the UI tests only
    const markers = monaco.editor.onDidChangeMarkers(() => {
      const all = monaco.editor.getModelMarkers({ owner: "cogl" });
      setProblems({ errors: all.filter((m) => m.severity === monaco.MarkerSeverity.Error).length,
        warnings: all.filter((m) => m.severity === monaco.MarkerSeverity.Warning).length });
    });
    c.onClose = (reason) => alive && setStatus(`servidor de linguagem desconectado: ${reason}`);
    (async () => {
      const r = await api<{ files: File[] }>("/api/editor/files");
      if (!alive) return;
      monaco.editor.getModels().forEach((m) => m.dispose());
      r.files.forEach((f) => {
        originals.current.set(f.path, f.text);
        monaco.editor.createModel(f.text, "yaml", monaco.Uri.parse(`${ROOT}/ontology/${f.path}`));
      });
      // A draft of the pattern assistant, opened from the triage screen: new file or over the existing one.
      const draft = take<DraftHandoff>("draft");
      let list = r.files;
      if (draft) {
        const uri = monaco.Uri.parse(`${ROOT}/ontology/${draft.path}`);
        const existing = monaco.editor.getModel(uri);
        if (existing) existing.setValue(draft.text);
        else {
          monaco.editor.createModel(draft.text, "yaml", uri);
          originals.current.set(draft.path, "");
          list = [...r.files, { path: draft.path, text: "", editable: true, reason: null }];
        }
        setDraft(draft);
        setSummary(`${draft.technique}: rascunho do assistente de padrões (${draft.run})`);
      }
      // A crown jewel suggestion, opened from the attack paths screen: the declaration drafted at the end of
      // crown_jewels.yaml, for the person to complete (reason, owner, impact).
      const suggested = take<SuggestionHandoff>("suggestion");
      let first = draft?.path ?? "ontology.yaml";
      if (suggested) {
        const uri = monaco.Uri.parse(`${ROOT}/ontology/crown_jewels.yaml`);
        const model = monaco.editor.getModel(uri);
        if (model) model.setValue(model.getValue().replace(/\n*$/, "\n") + suggested.draft);
        else {
          monaco.editor.createModel("crown_jewels:\n" + suggested.draft, "yaml", uri);
          originals.current.set("crown_jewels.yaml", "");
          list = [...list, { path: "crown_jewels.yaml", text: "", editable: true, reason: null }];
        }
        setSuggestion(suggested);
        setSummary(`Pote de ouro sugerido: ${suggested.name}`);
        first = "crown_jewels.yaml";
      }
      setFiles(list);
      // Files whose text differs from what was loaded, marked with a dot in the picker.
      const prefix = `${ROOT}/ontology/`;
      const recount = () => setDirty(new Set(monaco.editor.getModels()
        .map((m) => [m.uri.toString().replace(monaco.Uri.parse(prefix).toString(), ""), m.getValue()] as const)
        .filter(([path, text]) => originals.current.has(path) && originals.current.get(path) !== text)
        .map(([path]) => path)));
      monaco.editor.getModels().forEach((m) => m.onDidChangeContent(recount));
      recount();
      show(first, list);
      await c.connect();
      if (!alive) return;
      c.registerProviders();
      monaco.editor.getModels().forEach((m) => c.open(m));
      setStatus("servidor de linguagem conectado");
    })().catch((e) => alive && setStatus(`erro: ${errorText(e)}`));
    return () => { alive = false; markers.dispose(); c.close(); editor.current?.dispose(); monaco.editor.getModels().forEach((m) => m.dispose()); };
  }, []);

  function show(path: string, list = files) {
    const model = monaco.editor.getModel(monaco.Uri.parse(`${ROOT}/ontology/${path}`));
    const file = list.find((f) => f.path === path);
    if (!model || !editor.current) return;
    editor.current.setModel(model);
    editor.current.updateOptions({ readOnly: !(file?.editable && canSave) });
    setCurrent(path);
  }

  function changed(): Record<string, string> {
    const out: Record<string, string> = {};
    files.filter((f) => f.editable).forEach((f) => {
      const text = monaco.editor.getModel(monaco.Uri.parse(`${ROOT}/ontology/${f.path}`))?.getValue();
      if (text !== undefined && text !== originals.current.get(f.path)) out[f.path] = text;
    });
    return out;
  }

  async function save() {
    setError(null); setSaved(null);
    const edited = changed();
    if (!Object.keys(edited).length) { setError("Nada mudou."); return; }
    try { setSaved(await api("/api/edits", { body: { summary, files: edited, drafted_by: draft?.run ?? null,
      suggestion: suggestion?.resource ?? null } })); }
    catch (e) { setError(errorText(e)); }
  }

  // The difference between the pattern in force and the draft, in a diff editor made only when opened.
  useEffect(() => {
    if (!showDiff || !draft || !diffBox.current) return;
    const original = monaco.editor.createModel(originals.current.get(draft.path) ?? "", "yaml");
    const modified = monaco.editor.getModel(monaco.Uri.parse(`${ROOT}/ontology/${draft.path}`));
    const diff = monaco.editor.createDiffEditor(diffBox.current, { theme: dark ? "vs-dark" : "vs", readOnly: true,
      automaticLayout: true, minimap: { enabled: false }, fontSize: 12, renderSideBySide: true });
    if (modified) diff.setModel({ original, modified });
    return () => { diff.dispose(); original.dispose(); };
  }, [showDiff, draft]);

  const file = files.find((f) => f.path === current);
  return (
    <section className="panel">
      <div className="row small">
        <span className={status.includes("conectado") && !status.includes("des") ? "badge good" : "badge warn"} data-testid="lsp-status">{status}</span>
        <span className={problems.errors ? "badge bad" : "badge"}>{problems.errors} erro(s)</span>
        <span className="badge">{problems.warnings} aviso(s)</span>
        <a href="/api/docs/cogl/" target="_blank" rel="noreferrer">Documentação da COGL</a>
      </div>
      <FilePicker files={files} current={current} changed={dirty} onPick={(path) => show(path)} />
      {draft && (
        <div className="notice small" data-testid="draft-notice">
          Rascunho do assistente de padrões ({draft.run}) aberto em <code>{draft.path}</code>
          {draft.status === "changes_existing" ? ", sobre o padrão existente" : ", como padrão novo"}. Revise antes de salvar: ao salvar, você é o autor da proposta, e a evidência registra a origem do rascunho.
          {draft.status === "changes_existing" && <button onClick={() => setShowDiff(!showDiff)} data-testid="toggle-diff">{showDiff ? "Esconder a diferença" : "Ver a diferença"}</button>}
        </div>)}
      {suggestion && (
        <div className="notice small" data-testid="suggestion-notice">
          Sugestão de pote de ouro para <strong>{suggestion.name}</strong> esboçada no fim de <code>crown_jewels.yaml</code>.
          Complete o motivo, o dono e o impacto antes de salvar: ao salvar, você é o autor da proposta, e a evidência registra os sinais, calculados de novo no servidor.
        </div>)}
      {showDiff && <div ref={diffBox} className="editor" data-testid="draft-diff" />}
      {file && !file.editable && <div className="notice small">{file.reason ?? "Somente leitura para o seu papel."}</div>}
      {!canSave && <div className="notice small">Você pode ler e ver os erros. Salvar uma edição como proposta exige o papel testador.</div>}
      <div ref={box} className="editor" data-testid="editor" />
      {canSave && (
        <div className="row">
          <input style={{ flex: 1 }} placeholder="Resumo da edição (obrigatório)" value={summary} onChange={(e) => setSummary(e.target.value)} data-testid="edit-summary" />
          <button className="primary" disabled={!summary.trim()} onClick={() => void save()} data-testid="save-edit">Salvar como proposta</button>
        </div>
      )}
      <Failure error={error} />
      {saved && <div className="ok">Proposta <a href="#proposals">{saved.id}</a> criada ({saved.files.join(", ")}), commit {saved.commit.slice(0, 10)}. A ontologia vigente não mudou: a edição passa pelo teste e pela aprovação.</div>}
    </section>
  );
}
