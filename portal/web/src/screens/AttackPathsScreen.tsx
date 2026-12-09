// Caminhos de ataque: from the internet to the crown jewels, ordered by priority (openspec/changes/attack-paths).
import { useEffect, useMemo, useState } from "react";
import { api, errorText } from "../api";
import { GraphView, type GEdge, type GNode } from "../components/GraphView";
import { Failure, TrialPicker } from "../components/TrialPicker";
import { Shown } from "../components/Shown";
import { handOff } from "../handoff";
import { useCan } from "../session";

type Step = { node: { id: string; type: string; name?: string; kind?: string }; edge: null | Record<string, any> };
type Finding = { id: string; title?: string; severity?: string; public_exploit: boolean; target: string };
export type AttackPath = {
  id: string; priority: number; potential: boolean; exposure: string; exploitability: string; access: string;
  factors: { exposure: number; exploitability: number; impact: number; access: number; lateral?: number };
  crown_jewel: { id: string; name: string; in_trial: boolean; impact: Record<string, string> };
  exploitable_by: Finding[]; steps: Step[];
  lateral?: boolean; lateral_exploitability?: string | null; lateral_exploitable_by?: Finding[];
};
type Jewel = { id: string; name: string; reason: string; owner?: string; impact: Record<string, string>; targets: string[];
  missing: Record<string, string>[]; in_trial: boolean };
type Result = { paths: AttackPath[]; total: number; omitted: number; crown_jewels: Jewel[] };

const FACTOR_NAMES: Record<string, string> = { exposure: "exposição", exploitability: "explorabilidade", impact: "impacto", access: "acesso",
  lateral: "salto lateral" };
const LEVEL: Record<string, string> = { high: "alto", medium: "médio", low: "baixo" };
const IMPACT: Record<string, string> = { confidentiality: "confidencialidade", integrity: "integridade", availability: "disponibilidade" };

export function chain(p: AttackPath) {
  return p.steps.map((s) => s.node.name ?? s.node.id).join(" → ");
}

export function PathDetail({ path }: { path: AttackPath }) {
  const nodes: GNode[] = path.steps.map((s) => ({ id: s.node.id, type: s.node.type, name: s.node.name }));
  const edges: GEdge[] = path.steps.slice(1).map((s, i) => ({ from: path.steps[i].node.id, to: s.node.id,
    relationship: s.edge?.relationship ?? "", in_trial: s.edge?.load_state === "in_trial" }));
  return (
    <div data-testid="path-detail">
      <p className="small">
        Prioridade <strong>{path.priority}</strong> ={" "}
        {Object.entries(path.factors).map(([k, v]) => `${FACTOR_NAMES[k]} ${v}`).join(" × ")} × 100
        {path.potential && <> · <span className="badge warn">potencial: nenhum achado explorável conhecido</span></>}
        {path.lateral && <> · <span className="badge accent">lateral</span> o atacante pula do recurso exposto para outro com que ele conversou na rede</>}
      </p>
      <ol className="small">
        {path.steps.map((s, i) => (
          <li key={s.node.id + i}>
            <strong>{s.node.name ?? s.node.id}</strong> <span className="muted">({s.node.type}{s.node.kind ? `, ${s.node.kind}` : ""})</span>
            {s.edge && <span className="muted"> · por <code>{s.edge.relationship}</code>
              {s.edge.port && ` porta ${s.edge.port}/${s.edge.protocol ?? ""}`}
              {s.edge.relationship === "CONNECTS_TO" && s.edge.flows != null && ` · ${s.edge.flows} fluxo(s), ${s.edge.bytes ?? 0} bytes`}
              {s.edge.relationship === "CONNECTS_TO" && ` · visto de ${s.edge.since} a ${s.edge.until ?? "agora"}`}
              {s.edge.opened_by && ` aberta por ${s.edge.opened_by}`}
              {s.edge.level && ` · acesso ${s.edge.level}`}
              {s.edge.source && ` · fonte ${s.edge.source}`}</span>}
          </li>))}
      </ol>
      {path.exploitable_by.length > 0 && (
        <>
          <h4>Por que é explorável</h4>
          <ul className="small">{path.exploitable_by.map((f) => (
            <li key={f.id}><code>{f.id}</code> · {f.severity}{f.public_exploit && <span className="badge bad">exploit público</span>} · {f.title} <span className="muted">({f.target})</span></li>))}</ul>
        </>
      )}
      {path.lateral && (
        <>
          <h4>Segundo recurso (salto lateral)</h4>
          {path.lateral_exploitable_by?.length
            ? <ul className="small">{path.lateral_exploitable_by.map((f) => (
                <li key={f.id}><code>{f.id}</code> · {f.severity}{f.public_exploit && <span className="badge bad">exploit público</span>} · {f.title} <span className="muted">({f.target})</span></li>))}</ul>
            : <p className="small muted">Nenhum achado explorável conhecido no segundo recurso, na imagem ou no código dele: o salto pesa {path.factors.lateral}.</p>}
        </>
      )}
      <GraphView nodes={nodes} edges={edges} layout="breadthfirst" height={320} />
    </div>
  );
}

type Signal = { kind: string; evidence: Record<string, any> };
type Candidate = { id: string; name: string; type: string; scope?: string; signals: Signal[]; draft: string };
type Suggestions = { total: number; shown: number; candidates: Candidate[] };
const SIGNAL: Record<string, (e: Record<string, any>) => string> = {
  classification: (e) => `classificação ${e.data_classification}`,
  business_risk: (e) => `risco da unidade: ${(e.risks ?? []).map((r: any) => `${r.title} (${r.severity})`).join("; ")}`,
  writers: (e) => `${e.identities.length} identidades com escrita`,
  observed_use: (e) => `${e.identities} identidade(s) acessaram e ${e.denied} tentativa(s) negada(s) em ${e.window_days} dias`,
  name: (e) => `nome com ${e.words.join(", ")}`,
};

// Data stores that look like crown jewels and nobody declared (openspec/specs/crown-jewel-suggestions).
function JewelSuggestions({ at }: { at: string }) {
  const canPropose = useCan("tester");
  const [result, setResult] = useState<Suggestions | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    api<Suggestions>("/api/crown-jewels/suggestions", { query: { at: at || null, limit: 5 } })
      .then(setResult).catch((e) => setError(errorText(e)));
  }, [at]);
  return (
    <div data-testid="jewel-suggestions">
      <h3>Sugestões de potes de ouro</h3>
      <p className="small muted">Bancos e buckets que nenhum pote designa, com os sinais que apontam para eles. Nada muda sem uma proposta revisada.</p>
      <Failure error={error} />
      {result && <Shown shown={result.shown} total={result.total} noun="sugestão(ões)" />}
      {result?.candidates.map((c) => (
        <div key={c.id} className="small" data-testid="jewel-suggestion">
          <strong>{c.name}</strong> <span className="muted">({c.type}{c.scope ? `, ${c.scope}` : ""})</span>
          <ul>{c.signals.map((s) => <li key={s.kind}>{(SIGNAL[s.kind] ?? (() => s.kind))(s.evidence)}</li>)}</ul>
          {canPropose && <button onClick={() => handOff("suggestion", { resource: c.id, name: c.name, draft: c.draft }, "editor")}
            data-testid="propose-jewel">Propor</button>}
        </div>))}
    </div>
  );
}

export function AttackPathsScreen() {
  const [at, setAt] = useState("2026-11-20T03:12:00Z");
  const [proposal, setProposal] = useState("");
  const [jewel, setJewel] = useState("");
  const [result, setResult] = useState<Result | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function load() {
    setError(null); setBusy(true);
    try {
      const r = await api<Result>("/api/attack-paths", { query: { at: at || null, proposal: proposal || null, crown_jewel: jewel || null } });
      setResult(r); setSelected(r.paths[0]?.id ?? null);
    } catch (e) { setError(errorText(e)); setResult(null); }
    finally { setBusy(false); }
  }
  useEffect(() => { void load(); }, []);

  const path = useMemo(() => result?.paths.find((p) => p.id === selected) ?? null, [result, selected]);
  return (
    <div className="split">
      <section className="panel">
        <form className="form" onSubmit={(e) => { e.preventDefault(); void load(); }}>
          <label>Horário (UTC)<input value={at} onChange={(e) => setAt(e.target.value)} /></label>
          <label>Pote de ouro<select value={jewel} onChange={(e) => setJewel(e.target.value)} data-testid="jewel-filter">
            <option value="">todos</option>
            {result?.crown_jewels.map((j) => <option key={j.id} value={j.id}>{j.name}</option>)}</select></label>
          <TrialPicker value={proposal} onChange={setProposal} />
          <button className="primary" type="submit" disabled={busy} data-testid="load-paths">Buscar caminhos</button>
        </form>
        <Failure error={error} />
        {result && (
          <>
            <p className="small muted">
              {result.total} caminho(s){result.omitted > 0 && `, mostrando os ${result.paths.length} de prioridade mais alta (${result.omitted} de fora)`}.
              A prioridade ordena os caminhos; não é uma medida de risco.
            </p>
            <table data-testid="paths">
              <thead><tr><th>Prioridade</th><th>Caminho</th><th>Pote de ouro</th><th>Explorável por</th></tr></thead>
              <tbody>
                {result.paths.map((p) => (
                  <tr key={p.id} className={p.id === selected ? "clickable selected" : "clickable"} onClick={() => setSelected(p.id)}>
                    <td><span className={p.potential ? "badge" : p.priority >= 60 ? "badge bad" : "badge warn"}>{p.priority}</span></td>
                    <td className="small">{p.lateral && <><span className="badge accent" data-testid="lateral-badge">lateral</span>{" "}</>}{chain(p)}</td>
                    <td>{p.crown_jewel.name}{p.crown_jewel.in_trial && <span className="badge accent">em teste</span>}</td>
                    <td className="small">{p.exploitable_by.length ? p.exploitable_by.map((f) => f.id).join(", ") : p.potential ? "nenhum (potencial)" : "acesso direto"}</td>
                  </tr>))}
              </tbody>
            </table>
            {!result.paths.length && <div className="notice">Nenhum caminho da internet até um pote de ouro neste horário.</div>}
            {path && <PathDetail path={path} />}
          </>
        )}
      </section>
      <aside className="panel">
        <h3>Potes de ouro</h3>
        <p className="small muted">Declarados em <code>crown_jewels.yaml</code>; mudam por proposta de edição, no Editor.</p>
        {result?.crown_jewels.map((j) => (
          <div key={j.id} className="small" data-testid="jewel">
            <strong>{j.name}</strong>{j.in_trial && <span className="badge accent">em teste</span>}
            <div>{j.reason}</div>
            <div className="muted">impacto: {Object.entries(j.impact).map(([k, v]) => `${IMPACT[k] ?? k} ${LEVEL[v] ?? v}`).join(", ")}{j.owner ? ` · dono ${j.owner}` : ""}</div>
            <div className="ids">{j.targets.map((t) => <span key={t}>{t}</span>)}</div>
            {j.missing.length > 0 && <div className="error">Não encontrado no grafo: {j.missing.map((m) => m.id ?? `${m.name} em ${m.scope}`).join(", ")}</div>}
          </div>))}
        <JewelSuggestions at={result ? at : ""} />
      </aside>
    </div>
  );
}
