// Travessia: runs a pattern hop by hop, with the ambiguous candidates and "save as case" (spec graph-visualization).
import { useEffect, useMemo, useState } from "react";
import { api, errorText } from "../api";
import { EdgeDetails, GraphView, type GEdge, type GNode } from "../components/GraphView";
import { Failure, TrialPicker } from "../components/TrialPicker";
import { take, type TraversalHandoff } from "../handoff";
import { Shown } from "../components/Shown";
import { useCan } from "../session";

export type Hop = { id: string; question?: string; relationship: string; from: string; to: string; queries: number; nodes: GNode[]; edges: GEdge[] };
export type Traversal = { candidates: any[]; candidates_total: number; fact_totals: Record<string, number>; ambiguous: boolean; found: boolean; hops: Hop[]; facts: Record<string, any[]>; queries: { graph: number; elasticsearch: number }; observable: string };

const DEFAULT = { technique: "T1071", value: "10.20.3.17", at: "2026-11-20T03:12:00Z", network: "vpc-pagamentos-prod", scope: "" };

export function TraversalScreen() {
  const canSave = useCan("tester");
  const [form, setForm] = useState(DEFAULT);
  const [proposal, setProposal] = useState("");
  const [patterns, setPatterns] = useState<{ technique: string; start_type: string; name?: string }[]>(
    [{ technique: "T1071", start_type: "NetworkAddress" }]);
  const [suggestions, setSuggestions] = useState<GNode[]>([]);
  const [suggestionTotal, setSuggestionTotal] = useState(0);
  const [openGroups, setOpenGroups] = useState<Set<string>>(new Set());
  const [result, setResult] = useState<Traversal | null>(null);
  const [step, setStep] = useState(0);
  const [edge, setEdge] = useState<GEdge | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState({ title: "Cenário do IP", question: "Qual o plano de remediação para este alerta?" });
  const [removed, setRemoved] = useState<Set<string>>(new Set());
  const [saved, setSaved] = useState<string | null>(null);

  const [note, setNote] = useState<string | null>(null);

  useEffect(() => { api("/api/ontology").then((o) => setPatterns(o.patterns)).catch(() => {}); }, []);
  const startType = patterns.find((p) => p.technique === form.technique)?.start_type ?? "NetworkAddress";
  const byAddress = startType === "NetworkAddress";
  // Any other start type: suggestions by ID or name, of that type, as the person types.
  useEffect(() => {
    if (byAddress || form.value.trim().length < 2) { setSuggestions([]); return; }
    const timer = setTimeout(() => {
      api<{ entities: GNode[]; total: number }>("/api/entities", { query: { q: form.value.trim(), type: startType, limit: 15 } })
        .then((r) => { setSuggestions(r.entities); setSuggestionTotal(r.total); }).catch(() => setSuggestions([]));
    }, 250);
    return () => clearTimeout(timer);
  }, [form.value, startType, byAddress]);
  // Opened from the triage screen: the alert and the chosen pattern come filled in, and the traversal runs.
  useEffect(() => {
    const from = take<TraversalHandoff>("traversal");
    if (!from) return;
    setNote(from.note ?? `Aberto a partir da triagem, com o padrão ${from.technique}.`);
    void run({ technique: from.technique, value: from.value, at: from.at, network: from.network, scope: from.scope });
  }, []);

  async function run(over: Partial<typeof DEFAULT> = {}) {
    const body = { ...form, ...over };
    setForm(body); setError(null); setSaved(null); setRemoved(new Set());
    try {
      const startsAtAddress = (patterns.find((p) => p.technique === body.technique)?.start_type ?? "NetworkAddress") === "NetworkAddress";
      const r = await api<Traversal>("/api/traversal", { body: { technique: body.technique, value: body.value.trim(), at: body.at || null,
        network: startsAtAddress ? body.network || null : null, scope: body.scope || null, proposal: proposal || null } });
      setResult(r); setStep(0);
    } catch (err) { setError(errorText(err)); setResult(null); }
  }

  const view = useMemo(() => {
    if (!result?.hops.length) return { nodes: [] as GNode[], edges: [] as GEdge[], current: [] as string[] };
    const start = result.candidates[0];
    const nodes = new Map<string, GNode>();
    if (start?.address) nodes.set(start.address, { id: start.address, type: "NetworkAddress", name: result.observable });
    else if (start) nodes.set(start.id, { id: start.id, type: start.type, name: start.name });
    const edges: GEdge[] = [];
    result.hops.slice(0, step + 1).forEach((h) => { h.nodes.forEach((n) => nodes.set(n.id, n)); edges.push(...h.edges.map((e) => ({ ...e, relationship: h.relationship }))); });
    return { nodes: [...nodes.values()], edges, current: result.hops[step].nodes.map((n) => n.id) };
  }, [result, step]);

  async function saveCase() {
    setError(null);
    try {
      const r = await api("/api/cases", { body: { ...saving, technique: form.technique, value: form.value, at: form.at || null,
        network: form.network || null, scope: form.scope || null, remove: [...removed] } });
      setSaved(`Caso ${r.case.id} salvo no commit ${String(r.commit).slice(0, 10)}.`);
    } catch (err) { setError(errorText(err)); }
  }

  const hop = result?.hops[step];
  return (
    <div className="split">
      <section className="panel">
        <form className="form" onSubmit={(e) => { e.preventDefault(); void run(); }}>
          <label>Padrão<select value={form.technique} onChange={(e) => setForm({ ...form, technique: e.target.value })} data-testid="traversal-pattern">
            {patterns.map((p) => <option key={p.technique} value={p.technique}>{p.technique} · começa em {p.start_type}</option>)}</select></label>
          <label>{byAddress ? "IP" : `${startType}: ID ou nome`}
            <input value={form.value} list="traversal-suggestions" placeholder={byAddress ? "10.20.3.17" : "ex.: api-checkout"}
              onChange={(e) => setForm({ ...form, value: e.target.value })} data-testid="traversal-value" />
            <datalist id="traversal-suggestions">{suggestions.map((n) => <option key={n.id} value={n.id}>{n.name} · {n.type}</option>)}</datalist>
            {suggestions.length > 0 && <Shown shown={suggestions.length} total={suggestionTotal} noun="sugestões" hint="digite mais para refinar" />}</label>
          <label>Horário (UTC)<input value={form.at} onChange={(e) => setForm({ ...form, at: e.target.value })} /></label>
          {byAddress && <label>Rede<input value={form.network} onChange={(e) => setForm({ ...form, network: e.target.value })} data-testid="traversal-network" /></label>}
          <label>Escopo<input value={form.scope} onChange={(e) => setForm({ ...form, scope: e.target.value })} /></label>
          <TrialPicker value={proposal} onChange={setProposal} />
          <button className="primary" type="submit" data-testid="run-traversal">Executar</button>
        </form>
        {note && <div className="notice small" data-testid="handoff-note">{note}</div>}
        <Failure error={error} />
        {result && !result.found && <div className="notice">Nenhuma entidade encontrada para {result.observable}.</div>}
        {result?.ambiguous && (
          <div className="notice">
            <p>O observável é ambíguo: escolha o candidato antes de percorrer. <Shown shown={result.candidates.length} total={result.candidates_total} noun="candidatos" hint="informe a rede ou o escopo" /></p>
            {result.candidates.map((c) => (
              <div className="row" key={c.id}>
                <button onClick={() => void run(c.address ? { network: c.network } : { value: c.id })} data-testid="choose-candidate">Escolher</button>
                <span>{c.name} · {c.address ? `rede ${c.network} · ` : `${c.type} · `}escopo {c.scope ?? "?"}{c.address ? "" : <span className="muted"> · {c.id}</span>}</span>
              </div>))}
          </div>
        )}
        {hop && (
          <>
            <div className="hops" data-testid="hops">
              <button disabled={step === 0} onClick={() => setStep(step - 1)}>◀ voltar</button>
              {result!.hops.map((h, i) => (
                <button key={h.id} className={i === step ? "on" : ""} onClick={() => setStep(i)}>{i + 1}. {h.id} ({h.nodes.length})</button>))}
              <button disabled={step === result!.hops.length - 1} onClick={() => setStep(step + 1)}>avançar ▶</button>
            </div>
            <div className="small" data-testid="hop-detail">
              <strong>{hop.id}</strong>: {hop.question} · relação <code>{hop.relationship}</code> ({hop.from} → {hop.to}) ·
              {" "}{hop.nodes.length} nó(s) · {hop.queries} consulta(s)
              <div className="ids">{hop.nodes.map((n) => <span key={n.id}>{n.name ?? ""} — {n.id}</span>)}</div>
            </div>
            <GraphView nodes={view.nodes} edges={view.edges} highlight={view.current} onEdge={setEdge} layout="breadthfirst" />
          </>
        )}
      </section>
      <aside className="panel">
        <h3>Aresta</h3>
        <EdgeDetails edge={edge} />
        {result && result.hops.length > 0 && (
          <>
            <h3>Fatos</h3>
            {Object.entries(result.facts).map(([g, docs]) => (
              <div key={g} className="small" data-testid={`facts-${g}`}><strong>{g}</strong>{" "}
                <Shown shown={openGroups.has(g) ? docs.length : Math.min(8, docs.length)} total={result.fact_totals?.[g] ?? docs.length} />
                {docs.length > 8 && <button className="small" onClick={() => { const s = new Set(openGroups); s.has(g) ? s.delete(g) : s.add(g); setOpenGroups(s); }}>
                  {openGroups.has(g) ? "ver menos" : `ver os ${docs.length} devolvidos`}</button>}
                <div className="ids">{(openGroups.has(g) ? docs : docs.slice(0, 8)).map((d) => <span key={d.id}>{d.id} · {d.severity ?? ""} · {d.title}</span>)}</div></div>))}
            <p className="small muted">Consultas: {result.queries.graph} no grafo, {result.queries.elasticsearch} no Elasticsearch.</p>
            {canSave && (
              <div className="panel">
                <h3>Salvar como caso</h3>
                <label>Título<input value={saving.title} onChange={(e) => setSaving({ ...saving, title: e.target.value })} /></label>
                <label>Pergunta para o agente<textarea rows={2} value={saving.question} onChange={(e) => setSaving({ ...saving, question: e.target.value })} /></label>
                <details><summary className="small">Retirar nós do esperado ({removed.size})</summary>
                  {result.hops.flatMap((h) => h.nodes.map((n) => (
                    <label key={h.id + n.id} className="row small"><input type="checkbox" checked={removed.has(n.id)}
                      onChange={(e) => { const s = new Set(removed); e.target.checked ? s.add(n.id) : s.delete(n.id); setRemoved(s); }} />{h.id}: {n.name ?? n.id}</label>)))}
                </details>
                <button className="primary" onClick={() => void saveCase()} data-testid="save-case">Salvar caso</button>
                {saved && <div className="ok">{saved}</div>}
              </div>
            )}
          </>
        )}
      </aside>
    </div>
  );
}
