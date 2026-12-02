// Propostas: list in impact order, detail with diff, evidence, tests and judgments, and the actions by role (spec proposal-review).
import { useEffect, useState } from "react";
import { api, errorText, waitJob, type Job } from "../api";
import { Failure } from "../components/TrialPicker";
import { useCan } from "../session";
import { ComputedNote, type ComputedStatus } from "../components/Computed";

const KINDS: Record<string, string> = { mapping: "mapeamento", rule: "regra", new_relationship: "relação nova", edit: "edição" };

function JobLine({ job }: { job: Job | null }) {
  if (!job) return null;
  if (job.state === "running") return <div className="notice">Trabalho {job.action} em andamento…</div>;
  if (job.state === "ok") return <div className="ok">{job.action}: ok{job.result?.commit ? ` · commit ${String(job.result.commit).slice(0, 10)}` : ""}{job.result?.reload_needed ? ` · recarregar: ${job.result.reload_needed.command}` : ""}</div>;
  return <div className="error">{job.action}: {job.refused ? "recusado" : job.state} — {job.error}</div>;
}

function Detail({ id, onChange }: { id: string; onChange: () => void }) {
  const canTest = useCan("tester");
  const canApprove = useCan("approver");
  const [d, setD] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const [job, setJob] = useState<Job | null>(null);
  const [name, setName] = useState("");
  const [justification, setJustification] = useState("");
  const [reason, setReason] = useState("");
  const load = () => api(`/api/proposals/${id}`).then(setD).catch((e) => setError(errorText(e)));
  useEffect(() => { setD(null); setJob(null); setError(null); void load(); }, [id]);

  async function act(path: string, body?: unknown) {
    setError(null);
    try {
      const r = await api(`/api/proposals/${id}/${path}`, { body: body ?? {} });
      if (r.job_id) { const j = await waitJob(r.job_id, setJob); setJob(j); }
      else setJob({ id: "", action: path, target: id, state: "ok", result: r });
      await load(); onChange();
    } catch (e) { setError(errorText(e)); }
  }

  if (!d) return <div className="panel"><Failure error={error} />{!error && <p className="muted">Carregando…</p>}</div>;
  const p = d.proposal, a = d.actions, g = d.gate;
  const needsName = a.needs_relationship_name && !name.trim();
  return (
    <div className="panel" data-testid="proposal-detail">
      <div className="row"><h2>{p.id}</h2><span className="badge">{KINDS[p.kind] ?? p.kind}</span><span className="badge">{p.state}</span>
        {p.trial?.active && <span className="badge trial">em teste</span>}</div>
      <p>{p.summary}</p>
      {d.errors.length > 0 && <div className="error">Erro do validador:{"\n"}{d.errors.join("\n")}</div>}
      {d.dependencies.length > 0 && <div className="small">Depende de: {d.dependencies.map((x: any) => <span key={x.id} className={x.state === "approved" ? "badge good" : "badge warn"}>{x.id} ({x.state})</span>)}</div>}
      <details open><summary><strong>Diff</strong></summary>
        {p.kind === "edit" ? <pre>{p.evidence.text_diff}</pre> : <pre>{JSON.stringify(p.diff, null, 2)}</pre>}</details>
      <details><summary><strong>Evidência e impacto</strong></summary><pre>{JSON.stringify({ evidence: p.kind === "edit" ? { ...p.evidence, text_diff: undefined } : p.evidence, impact: p.impact }, null, 2)}</pre></details>
      <h3>Testes</h3>
      {g && <p className="small">Versão vigente <code>{g.version.slice(0, 10)}</code>: {g.cases.length} caso(s){g.missing.length ? <>, <span className="badge warn">faltam rodar {g.missing.length}</span></> : ""}{g.failed.length ? <>, <span className="badge bad">falhando: {g.failed.join(", ")}</span></> : ""}</p>}
      {d.tests.map((t: any) => <div key={t.case} className="small"><code>{t.case}</code> <span className={t.passed ? "badge good" : "badge bad"}>{t.summary}</span>{!t.current && <span className="badge warn">versão antiga</span>}</div>)}
      <h3>Julgamentos</h3>
      {d.judgments.length === 0 && <p className="small muted">Nenhum ainda.</p>}
      {d.judgments.map((j: any, i: number) => <div key={i} className="small"><span className={j.verdict === "makes_sense" ? "badge good" : "badge bad"}>{j.verdict === "makes_sense" ? "faz sentido" : "não faz sentido"}</span> {j.comment} <span className="muted">— {j.by}, {j.at}</span></div>)}
      <JobLine job={job} />
      <Failure error={error} />
      {(canTest || canApprove) && (
        <div className="panel">
          <h3>Ações</h3>
          {a.needs_relationship_name && <label>Nome final da relação<input value={name} placeholder="USES_IDENTITY" onChange={(e) => setName(e.target.value.toUpperCase())} data-testid="relationship-name" /></label>}
          {canTest && <div className="row">
            <button disabled={!a.trial} onClick={() => void act("trial", a.needs_relationship_name && name ? { relationship_name: name } : {})}>Pôr em teste</button>
            <button disabled={!a.discard_trial} onClick={() => void act("discard-trial")}>Descartar teste</button>
          </div>}
          {canApprove && <>
            <label>Justificativa (obrigatória se algum caso falhar)<textarea rows={2} value={justification} onChange={(e) => setJustification(e.target.value)} data-testid="justification" /></label>
            <div className="row">
              <button className="primary" disabled={!a.approve || needsName} title={needsName ? "informe o nome final da relação" : a.blocked_by.length ? `depende de ${a.blocked_by.join(", ")}` : ""}
                onClick={() => void act("approve", { relationship_name: name || null, justification: justification || null })} data-testid="approve">Aprovar</button>
              {a.blocked_by.length > 0 ? <span className="small muted">Aprove antes: {a.blocked_by.join(", ")}.</span>
                : needsName && <span className="small muted">Informe o nome final da relação para aprovar.</span>}
            </div>
            <label>Motivo da rejeição<input value={reason} onChange={(e) => setReason(e.target.value)} data-testid="reason" /></label>
            <button className="danger" disabled={!a.reject || !reason.trim()} onClick={() => void act("reject", { reason })}>Rejeitar</button>
          </>}
        </div>
      )}
    </div>
  );
}

export function ProposalsScreen() {
  const [state, setState] = useState("pending");
  const [kind, setKind] = useState("");
  const [list, setList] = useState<any>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [discovery, setDiscovery] = useState<(ComputedStatus & { summary?: { pending: number; invalid: number } | null }) | null>(null);
  const load = () => api("/api/proposals", { query: { state, kind } }).then(setList).catch((e) => setError(errorText(e)));
  const loadDiscovery = () => api<{ computations: any[] }>("/api/computations")
    .then((r) => setDiscovery(r.computations.find((c) => c.name === "discovery") ?? null)).catch((e) => setError(errorText(e)));
  useEffect(() => { void load(); }, [state, kind]);
  useEffect(() => { void loadDiscovery(); }, []);
  return (
    <div className="split" style={{ gridTemplateColumns: "minmax(0, 1fr) minmax(320px, 1fr)" }}>
      <section className="panel">
        <div className="row">
          <label>Estado<select value={state} onChange={(e) => setState(e.target.value)}>
            {["pending", "approved", "rejected", "invalid"].map((s) => <option key={s} value={s}>{s} ({list?.counts?.[s] ?? "…"})</option>)}</select></label>
          <label>Espécie<select value={kind} onChange={(e) => setKind(e.target.value)}><option value="">todas</option>{Object.entries(KINDS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
        </div>
        {discovery && (
          <div data-testid="last-discovery">
            <strong className="small">Descoberta</strong>
            {discovery.summary && <span className="small"> · {discovery.summary.pending} pendente(s) e {discovery.summary.invalid} inválida(s) geradas na última rodada</span>}
            <ComputedNote status={discovery} onDone={() => { void loadDiscovery(); void load(); }} />
          </div>)}
        <Failure error={error} />
        <div className="table-wrap"><table data-testid="proposal-list"><thead><tr><th>ID</th><th>Espécie</th><th>Fonte</th><th>Tipos</th><th>Taxa / suporte</th><th>Achados que ganham BU</th></tr></thead><tbody>
          {list?.proposals.map((p: any) => (
            <tr key={p.id} className={`clickable ${p.id === selected ? "selected" : ""}`} onClick={() => setSelected(p.id)}>
              <td><code>{p.id}</code>{p.under_trial && <span className="badge trial">em teste</span>}<div className="small muted">{p.summary}</div></td>
              <td>{KINDS[p.kind] ?? p.kind}</td><td>{p.source}</td><td>{p.types.filter(Boolean).join(" → ")}</td>
              <td>{p.rate ?? p.support ?? "—"}</td><td>{p.impact?.findings_gaining_business_unit ?? "—"}</td>
            </tr>))}
        </tbody></table></div>
      </section>
      {selected ? <Detail id={selected} onChange={() => void load()} /> : <section className="panel muted">Escolha uma proposta.</section>}
    </div>
  );
}
