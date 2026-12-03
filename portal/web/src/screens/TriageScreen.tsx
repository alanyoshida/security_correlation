// Triagem: the triage assistant on an alert that is not a saved case, and the pattern assistant
// that drafts a pattern for a person to save (openspec/changes/triage-and-pattern-assistant).
import { useEffect, useState } from "react";
import { api, errorText, waitJob, type Job } from "../api";
import { Markdown } from "../components/Markdown";
import { Shown } from "../components/Shown";
import { Failure } from "../components/TrialPicker";
import { handOff } from "../handoff";
import { useCan } from "../session";

type Gap = { kind: "data" | "model"; description: string; hop?: string | null; source?: "server" | "agent" };
type Hypothesis = { technique: string | null; label: string; confidence: string; evidence_ids: string[]; unverified_ids: string[];
  no_evidence: boolean; next_pattern: string | null; next_pattern_missing?: string; reasoning: string };
type Call = { round: number; name: string; input: any; is_error: boolean };
type RunBase = { run: string; status: "complete" | "incomplete"; stop: string; model: string; rounds: number; seconds: number;
  usage: { input_tokens: number; output_tokens: number }; answer: string | null; tool_calls: Call[]; at?: string; person?: string };
type Alert = { type: string; value: string; at: string | null; network: string | null; scope: string | null };
type CompactPath = { priority: number; potential: boolean; lateral?: boolean; crown_jewel: string; factors: Record<string, number>;
  steps: { id: string; name?: string; type: string; via?: string; port?: string }[]; exploitable_by: { id: string; public_exploit: boolean }[] };
type TriageRun = RunBase & { alert: Alert; description: string; pattern: string;
  report: { context: string; hypotheses: Hypothesis[]; gaps: Gap[]; unverified_count: number;
    attack_paths?: { total: number; omitted: number; paths: CompactPath[]; unavailable?: boolean } } | null };
type Check = { technique: string | null; status: string | null; errors: string[]; warnings: string[];
  trial: null | { skipped?: string; candidates?: number; hops?: { hop: string; reached: number; sample_ids: string[] }[];
    facts?: { group: string; total: number; sample_ids: string[] }[] } };
type PatternRun = RunBase & { request: string; triage_run: string | null; sample: Alert | null; server_check: Check | null;
  draft: { technique: string; yaml: string; rationale: string; gaps: Gap[] } | null; ready_for_editor: boolean; last_checked_draft: string | null };
type Listed = { run: string; at: string; summary: string; alert?: Alert; pattern?: string; request?: string; technique?: string };

const CONFIDENCE: Record<string, string> = { low: "baixa", medium: "média", high: "alta" };
const EMPTY_ALERT = { type: "NetworkAddress", value: "10.20.3.17", at: "2026-11-20T03:12:00Z", network: "vpc-pagamentos-prod", scope: "" };

type TriageType = { pattern: string; name?: string; start_type: string; types: string[];
  example?: { value: string; network: string; scope: string } | null };

/** The observable types the triage accepts, grouped by triage pattern (more-triage-patterns). */
function TypeSelect({ value, onChange }: { value: string; onChange: (type: string, example?: TriageType["example"]) => void }) {
  const [patterns, setPatterns] = useState<TriageType[] | null>(null);
  useEffect(() => { api<{ patterns: TriageType[] }>("/api/agent/triage/types").then((r) => setPatterns(r.patterns)).catch(() => setPatterns([])); }, []);
  if (!patterns) return <label>Tipo<input value={value} readOnly /></label>;
  return (
    <label>Tipo<select value={value} data-testid="triage-type" onChange={(e) => {
      const p = patterns.find((x) => x.types.includes(e.target.value));
      onChange(e.target.value, p?.example);
    }}>
      {patterns.map((p) => (
        <optgroup key={p.pattern} label={`${p.pattern}${p.name ? ` · ${p.name}` : ""}`}>
          {p.types.map((t) => <option key={t} value={t}>{t}</option>)}
        </optgroup>))}
    </select></label>
  );
}

function nullable(a: typeof EMPTY_ALERT): Alert {
  return { type: a.type, value: a.value, at: a.at || null, network: a.network || null, scope: a.scope || null };
}

function RunFooter({ run }: { run: RunBase }) {
  return (
    <>
      <p className="small muted">{run.status === "complete" ? "completa" : "incompleta"} ({run.stop}) · {run.rounds} rodada(s) · {run.seconds} s · {run.usage.input_tokens} tokens de entrada, {run.usage.output_tokens} de saída · {run.model}{run.person ? ` · ${run.person}` : ""}</p>
      {run.answer && <details><summary className="small">Texto livre do agente</summary><Markdown text={run.answer} /></details>}
      <details><summary className="small">Chamadas de ferramenta ({run.tool_calls.length})</summary>
        {run.tool_calls.map((c, i) => <div key={i} className="small"><code>{c.round}. {c.name}</code>{c.is_error && <span className="badge bad">erro</span>} <span className="muted">{JSON.stringify(c.input).slice(0, 300)}</span></div>)}
      </details>
    </>
  );
}

function Gaps({ gaps }: { gaps: Gap[] }) {
  if (!gaps.length) return <p className="small muted">Nenhuma lacuna.</p>;
  return (
    <ul data-testid="gaps">
      {gaps.map((g, i) => (
        <li key={i}>
          <span className={g.kind === "data" ? "badge warn" : "badge accent"}>{g.kind === "data" ? "falta de dados" : "falta de modelo"}</span>{" "}
          {g.hop && <code>{g.hop}</code>} {g.description}{" "}
          <span className="small muted">({g.source === "server" ? "calculada pelo portal" : "apontada pelo agente"})</span>
        </li>))}
    </ul>
  );
}

function useAgentStatus() {
  const [status, setStatus] = useState<any>(null);
  useEffect(() => { api("/api/agent/status").then(setStatus).catch(() => setStatus(null)); }, []);
  return status;
}

function useRuns(kind: string, refresh: number) {
  const [runs, setRuns] = useState<Listed[] & { total?: number }>([]);
  useEffect(() => { api<{ runs: Listed[]; total: number }>("/api/agent/runs", { query: { kind } })
    .then((r) => setRuns(Object.assign(r.runs, { total: r.total }))).catch(() => setRuns([])); }, [kind, refresh]);
  return runs;
}

function Triage({ status, onAskPattern }: { status: any; onAskPattern: (run: string, request: string) => void }) {
  const canRun = useCan("tester");
  const [alert, setAlert] = useState(EMPTY_ALERT);
  const [description, setDescription] = useState("Conexão de saída para um destino desconhecido.");
  const [job, setJob] = useState<Job | null>(null);
  const [run, setRun] = useState<TriageRun | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [refresh, setRefresh] = useState(0);
  const [casePattern, setCasePattern] = useState("");
  const runs = useRuns("triage", refresh);

  async function start() {
    setError(null); setRun(null); setJob(null);
    try {
      const r = await api("/api/agent/triage", { body: { ...nullable(alert), description } });
      const j = await waitJob(r.job_id, setJob);
      if (j.state === "ok") { setRun(j.result); setRefresh((n) => n + 1); } else setError(j.error ?? "a triagem falhou");
    } catch (e) { setError(errorText(e)); }
  }

  async function open(id: string) {
    setError(null);
    if (!id) return;
    try { setRun(await api(`/api/agent/runs/${id}`)); } catch (e) { setError(errorText(e)); }
  }

  function toTraversal(technique: string, note?: string) {
    if (!run) return;
    const a = run.alert;
    handOff("traversal", { technique, value: a.value, at: a.at ?? "", network: a.network ?? "", scope: a.scope ?? "", note }, "traversal");
  }

  const off = status && !status.enabled;
  const report = run?.report;
  return (
    <>
      <section className="panel">
        {canRun && (
          <form className="form" onSubmit={(e) => { e.preventDefault(); void start(); }}>
            <TypeSelect value={alert.type} onChange={(type, example) =>
              setAlert({ ...alert, type, ...(example ? { value: example.value, network: example.network, scope: example.scope } : {}) })} />
            <label>Observável<input value={alert.value} onChange={(e) => setAlert({ ...alert, value: e.target.value })} data-testid="triage-value" /></label>
            <label>Horário (UTC)<input value={alert.at} onChange={(e) => setAlert({ ...alert, at: e.target.value })} /></label>
            <label>Rede<input value={alert.network} onChange={(e) => setAlert({ ...alert, network: e.target.value })} data-testid="triage-network" /></label>
            <label>Escopo<input value={alert.scope} onChange={(e) => setAlert({ ...alert, scope: e.target.value })} /></label>
            <label style={{ gridColumn: "1 / -1" }}>Descrição do alerta<textarea rows={3} maxLength={2000} value={description} onChange={(e) => setDescription(e.target.value)} /></label>
            <button className="primary" type="submit" disabled={!!off || !alert.value || job?.state === "running"} data-testid="run-triage">Rodar a triagem</button>
          </form>
        )}
        <div className="row">
          <label>Triagens anteriores<select onChange={(e) => void open(e.target.value)} defaultValue="" data-testid="triage-runs">
            <option value="">escolha…</option>
            {runs.map((r) => <option key={r.run} value={r.run}>{r.at?.slice(0, 16)} · {r.alert?.value} · {r.summary}</option>)}
          </select></label>
          {runs.length > 0 && <Shown shown={runs.length} total={runs.total} noun="triagens" hint="as mais recentes" />}
        </div>
        <Failure error={error} />
        {job?.state === "running" && <div className="notice">O agente está fazendo a triagem…</div>}
      </section>
      {run && (
        <section className="panel" data-testid="triage-report">
          <h3>Triagem {run.run} · {run.alert.value} · padrão {run.pattern}</h3>
          {!report && <div className="notice">Execução incompleta ({run.stop}): o agente não entregou o relatório.</div>}
          {report && (
            <>
              <Markdown text={report.context} />
              <h4>Hipóteses {report.unverified_count > 0 && <span className="badge bad">{report.unverified_count} citação(ões) não comprovada(s)</span>}</h4>
              <p className="small muted">São sugestões do agente. Cada ID foi conferido contra as respostas das ferramentas desta execução.</p>
              <table className="table">
                <thead><tr><th>Técnica</th><th>Confiança</th><th>Evidência</th><th>Raciocínio</th><th>Próximo passo</th></tr></thead>
                <tbody>
                  {report.hypotheses.map((h, i) => (
                    <tr key={i} data-testid="hypothesis">
                      <td><strong>{h.technique ?? "sem técnica"}</strong><br /><span className="small">{h.label}</span></td>
                      <td>{CONFIDENCE[h.confidence] ?? h.confidence}</td>
                      <td>
                        {h.no_evidence && <span className="badge bad">sem evidência</span>}{" "}
                        {h.evidence_ids.map((id) => h.unverified_ids.includes(id)
                          ? <span key={id} className="badge bad" title="nenhuma ferramenta devolveu este ID">{id} · não comprovado</span>
                          : <span key={id} className="badge good">{id}</span>)}
                      </td>
                      <td className="small">{h.reasoning}</td>
                      <td>
                        {h.next_pattern
                          ? <button onClick={() => toTraversal(h.next_pattern!)} data-testid="run-next-pattern">Rodar {h.next_pattern} na travessia</button>
                          : <>
                              {h.next_pattern_missing && <div className="small muted">{h.next_pattern_missing} não existe</div>}
                              <button onClick={() => onAskPattern(run.run, `Padrão para a hipótese ${h.technique ?? h.label}: ${h.label}. ${h.reasoning}`)} data-testid="ask-pattern">Pedir padrão</button>
                            </>}
                      </td>
                    </tr>))}
                </tbody>
              </table>
              <h4>Lacunas</h4>
              <Gaps gaps={report.gaps} />
              {report.attack_paths && (
                <div data-testid="triage-paths">
                  <h4>Caminhos de ataque pela entidade do alerta</h4>
                  {report.attack_paths.total === 0
                    ? <p className="small muted">Nenhum caminho da internet até um pote de ouro passa pelo recurso ou pela identidade do alerta.</p>
                    : <ul className="small">{report.attack_paths.paths.map((p, i) => (
                        <li key={i}>
                          <span className={p.potential ? "badge" : "badge bad"}>{p.priority}</span>{" "}
                          {p.lateral && <><span className="badge accent" data-testid="lateral-badge">lateral</span>{" "}</>}
                          {p.steps.map((s) => s.name ?? s.id).join(" → ")} · <strong>{p.crown_jewel}</strong>
                          {p.exploitable_by.length > 0 && <span className="muted"> · explorável por {p.exploitable_by.map((f) => f.id).join(", ")}</span>}
                          {p.potential && <span className="muted"> · potencial</span>}
                        </li>))}</ul>}
                  {report.attack_paths.omitted > 0 && <p className="small muted">{report.attack_paths.omitted} caminho(s) de fora.</p>}
                  <a href="#attack-paths">Ver na tela de caminhos de ataque</a>
                </div>
              )}
            </>
          )}
          {canRun && (
            <div className="row">
              <label>Salvar como caso, com o padrão<select value={casePattern} onChange={(e) => setCasePattern(e.target.value)}>
                <option value="">escolha…</option>
                {[run.pattern, ...(report?.hypotheses.map((h) => h.next_pattern).filter((p): p is string => !!p) ?? [])]
                  .filter((p, i, all) => all.indexOf(p) === i).map((p) => <option key={p}>{p}</option>)}
              </select></label>
              <button disabled={!casePattern} onClick={() => toTraversal(casePattern, "Confira a travessia e use \"Salvar como caso\" abaixo dela.")}>Abrir para salvar como caso</button>
            </div>
          )}
          <RunFooter run={run} />
        </section>
      )}
    </>
  );
}

function PatternDraft({ status, origin }: { status: any; origin: { run: string; request: string } | null }) {
  const canRun = useCan("tester");
  const [request, setRequest] = useState("");
  const [triageRun, setTriageRun] = useState("");
  const [useSample, setUseSample] = useState(false);
  const [sample, setSample] = useState(EMPTY_ALERT);
  const [job, setJob] = useState<Job | null>(null);
  const [run, setRun] = useState<PatternRun | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [refresh, setRefresh] = useState(0);
  const triages = useRuns("triage", 0);
  const drafts = useRuns("pattern_draft", refresh);

  useEffect(() => { if (origin) { setTriageRun(origin.run); setRequest(origin.request); } }, [origin]);

  async function start() {
    setError(null); setRun(null); setJob(null);
    try {
      const r = await api("/api/agent/pattern", { body: { request, triage_run: triageRun || null, sample: useSample ? nullable(sample) : null } });
      const j = await waitJob(r.job_id, setJob);
      if (j.state === "ok") { setRun(j.result); setRefresh((n) => n + 1); } else setError(j.error ?? "o assistente falhou");
    } catch (e) { setError(errorText(e)); }
  }

  async function open(id: string) {
    setError(null);
    if (!id) return;
    try { setRun(await api(`/api/agent/runs/${id}`)); } catch (e) { setError(errorText(e)); }
  }

  function toEditor() {
    if (!run?.draft || !run.server_check?.technique) return;
    const technique = run.server_check.technique;
    handOff("draft", { run: run.run, technique, path: `patterns/${technique}.yaml`, text: run.draft.yaml, status: run.server_check.status }, "editor");
  }

  const off = status && !status.enabled;
  const check = run?.server_check;
  return (
    <>
      <section className="panel">
        {canRun && (
          <form className="form" onSubmit={(e) => { e.preventDefault(); void start(); }}>
            <label style={{ gridColumn: "1 / -1" }}>Pedido<textarea rows={3} maxLength={4000} value={request} onChange={(e) => setRequest(e.target.value)} placeholder="Ex.: um padrão para exfiltração por bucket a partir de um IP" data-testid="pattern-request" /></label>
            <label>Triagem de origem<select value={triageRun} onChange={(e) => setTriageRun(e.target.value)}>
              <option value="">nenhuma</option>
              {triages.map((r) => <option key={r.run} value={r.run}>{r.run} · {r.alert?.value} · {r.summary}</option>)}
            </select></label>
            <label className="row"><input type="checkbox" checked={useSample} onChange={(e) => setUseSample(e.target.checked)} /> Outro alerta de exemplo para o ensaio</label>
            {useSample && <>
              <label>Tipo<input value={sample.type} onChange={(e) => setSample({ ...sample, type: e.target.value })} /></label>
              <label>Observável<input value={sample.value} onChange={(e) => setSample({ ...sample, value: e.target.value })} /></label>
              <label>Horário (UTC)<input value={sample.at} onChange={(e) => setSample({ ...sample, at: e.target.value })} /></label>
              <label>Rede<input value={sample.network} onChange={(e) => setSample({ ...sample, network: e.target.value })} /></label>
            </>}
            <button className="primary" type="submit" disabled={!!off || !request.trim() || job?.state === "running"} data-testid="run-pattern">Rascunhar o padrão</button>
          </form>
        )}
        <div className="row">
          <label>Rascunhos anteriores<select onChange={(e) => void open(e.target.value)} defaultValue="" data-testid="pattern-runs">
            <option value="">escolha…</option>
            {drafts.map((r) => <option key={r.run} value={r.run}>{r.at?.slice(0, 16)} · {r.technique ?? "sem rascunho"} · {r.summary}</option>)}
          </select></label>
          {drafts.length > 0 && <Shown shown={drafts.length} total={drafts.total} noun="rascunhos" hint="os mais recentes" />}
        </div>
        <Failure error={error} />
        {job?.state === "running" && <div className="notice">O agente está escrevendo e conferindo o padrão…</div>}
      </section>
      {run && (
        <section className="panel" data-testid="pattern-draft">
          <h3>Rascunho {run.run}{run.draft ? ` · ${run.draft.technique}` : ""}</h3>
          {!run.draft && <div className="notice">Execução incompleta ({run.stop}): o agente não entregou o rascunho.</div>}
          {!run.draft && run.last_checked_draft && (
            <details open><summary>Último texto que passou na conferência durante a execução</summary><pre>{run.last_checked_draft}</pre></details>)}
          {run.draft && check && (
            <>
              <h4>Conferência feita pelo portal</h4>
              <p>
                {check.errors.length ? <span className="badge bad" data-testid="check-errors">{check.errors.length} erro(s)</span> : <span className="badge good">sem erros</span>}{" "}
                {check.status && <span className="badge">{check.status === "new" ? "padrão novo" : "altera um padrão existente"}</span>}
              </p>
              {check.errors.length > 0 && <ul className="error">{check.errors.map((e, i) => <li key={i}>{e}</li>)}</ul>}
              {check.warnings.length > 0 && <ul className="small">{check.warnings.map((w, i) => <li key={i}>{w}</li>)}</ul>}
              {check.trial?.skipped && <p className="small muted">Sem ensaio: {check.trial.skipped}</p>}
              {check.trial?.hops && (
                <table className="table small">
                  <thead><tr><th>Salto</th><th>Alcançou</th><th>Amostra</th></tr></thead>
                  <tbody>{check.trial.hops.map((h) => <tr key={h.hop}><td><code>{h.hop}</code></td><td>{h.reached}</td><td>{h.sample_ids.join(", ")}</td></tr>)}
                    {check.trial.facts?.map((f) => <tr key={f.group}><td><code>{f.group}</code> (fatos)</td><td>{f.total}</td><td>{f.sample_ids.join(", ")}</td></tr>)}</tbody>
                </table>)}
              <h4>Justificativa</h4>
              <Markdown text={run.draft.rationale} />
              <h4>Lacunas</h4>
              <Gaps gaps={run.draft.gaps} />
              <details><summary>YAML do rascunho</summary><pre data-testid="draft-yaml">{run.draft.yaml}</pre></details>
              {run.ready_for_editor
                ? <button className="primary" onClick={toEditor} data-testid="open-in-editor">Abrir no editor</button>
                : <p className="small muted">O rascunho tem erros: não pode ser aberto no editor para salvar.</p>}
            </>
          )}
          <RunFooter run={run} />
        </section>
      )}
    </>
  );
}

export function TriageScreen() {
  const status = useAgentStatus();
  const [tab, setTab] = useState<"triage" | "pattern">("triage");
  const [origin, setOrigin] = useState<{ run: string; request: string } | null>(null);
  return (
    <>
      <section className="panel small">
        {status && <p>Modelo <code>{status.model}</code> · até {status.max_rounds} rodadas e {status.max_seconds} s por execução · as respostas das ferramentas vão para a {status.sends_data_to}.</p>}
        {status && !status.enabled && <div className="notice" data-testid="agent-off">Agente desligado: {status.reason}</div>}
        <div className="tabs">
          <button className={tab === "triage" ? "on" : ""} onClick={() => setTab("triage")} data-testid="tab-triage">Triagem</button>
          <button className={tab === "pattern" ? "on" : ""} onClick={() => setTab("pattern")} data-testid="tab-pattern">Padrão</button>
        </div>
      </section>
      <div style={{ display: tab === "triage" ? "block" : "none" }}>
        <Triage status={status} onAskPattern={(run, request) => { setOrigin({ run, request }); setTab("pattern"); }} />
      </div>
      <div style={{ display: tab === "pattern" ? "block" : "none" }}>
        <PatternDraft status={status} origin={origin} />
      </div>
    </>
  );
}
