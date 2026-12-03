// Agente: the LLM agent on a case, without and with a proposal, with the tool calls (design P7).
import { useEffect, useState } from "react";
import { api, errorText, waitJob, type Job } from "../api";
import { Markdown } from "../components/Markdown";
import { Failure, TrialPicker } from "../components/TrialPicker";

function Answer({ title, run }: { title: string; run: any }) {
  return (
    <div className="panel">
      <h3>{title}</h3>
      <p className="small muted">{run.stop} · {run.rounds} rodada(s) · {run.seconds} s · {run.usage.input_tokens} tokens de entrada, {run.usage.output_tokens} de saída</p>
      {run.answer ? <Markdown text={run.answer} /> : <p className="muted">(sem resposta)</p>}
      {run.answer && <details><summary className="small">Texto original (markdown)</summary><pre style={{ whiteSpace: "pre-wrap" }}>{run.answer}</pre></details>}
      <details><summary className="small">Chamadas de ferramenta ({run.tool_calls.length})</summary>
        {run.tool_calls.map((c: any, i: number) => <div key={i} className="small"><code>{c.round}. {c.name}</code>{c.is_error && <span className="badge bad">erro</span>} <span className="muted">{JSON.stringify(c.input)}</span></div>)}</details>
    </div>
  );
}

export function AgentScreen() {
  const [status, setStatus] = useState<any>(null);
  const [cases, setCases] = useState<any[]>([]);
  const [caseId, setCaseId] = useState("");
  const [proposal, setProposal] = useState("");
  const [job, setJob] = useState<Job | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    api("/api/agent/status").then(setStatus).catch((e) => setError(errorText(e)));
    api("/api/cases").then((r) => { setCases(r.cases); setCaseId(r.cases[0]?.id ?? ""); }).catch(() => {});
  }, []);

  async function run() {
    setError(null); setJob(null);
    try { const r = await api("/api/agent/run", { body: { case: caseId, proposal: proposal || null } }); setJob(await waitJob(r.job_id, setJob)); }
    catch (e) { setError(errorText(e)); }
  }

  const off = status && !status.enabled;
  return (
    <>
      <section className="panel">
        {status && <p className="small">Modelo <code>{status.model}</code> · até {status.max_rounds} rodadas e {status.max_seconds} s por execução · as respostas das ferramentas vão para a {status.sends_data_to}.</p>}
        {off && <div className="notice" data-testid="agent-off">Agente desligado: {status.reason}</div>}
        <div className="row">
          <label>Caso<select value={caseId} onChange={(e) => setCaseId(e.target.value)}>{cases.map((c) => <option key={c.id} value={c.id}>{c.title} ({c.id})</option>)}</select></label>
          <TrialPicker value={proposal} onChange={setProposal} label="Comparar com a proposta" />
          <button className="primary" disabled={!!off || !caseId || job?.state === "running"} onClick={() => void run()} data-testid="run-agent">Rodar o agente</button>
        </div>
        <Failure error={error} />
        {job?.state === "running" && <div className="notice">O agente está investigando…</div>}
        {job && job.state !== "running" && job.state !== "ok" && <div className="error">{job.error}</div>}
      </section>
      {job?.state === "ok" && (
        <div className="cols2">
          <Answer title="Sem a proposta" run={job.result.without} />
          {job.result.with ? <Answer title={`Com a proposta ${job.result.with.proposal}`} run={job.result.with} /> : <div className="panel muted">Escolha uma proposta para comparar.</div>}
        </div>
      )}
    </>
  );
}
