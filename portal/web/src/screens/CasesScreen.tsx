// Casos: run with and without a proposal, side by side per hop and per fact group, and record a judgment (spec ontology-tests).
import { useEffect, useState } from "react";
import { api, errorText, waitJob } from "../api";
import { Failure, TrialPicker } from "../components/TrialPicker";
import { useCan } from "../session";

const VERDICTS: Record<string, [string, string]> = { passed: ["passou", "good"], failed: ["falhou", "bad"], failed_with_proposal: ["falhou com a proposta", "bad"] };

function Ids({ ids, cls }: { ids: string[]; cls?: string }) {
  return <div className="ids">{ids.length ? ids.map((i) => <span key={i} className={cls}>{i}</span>) : <span className="muted">vazio</span>}</div>;
}

function Comparison({ run }: { run: any }) {
  const withProposal = run.passed_with !== null && run.passed_with !== undefined;
  const groups = (part: "hops" | "facts") => {
    const rows = run.detail[part];
    const order = part === "hops" ? run.detail.hop_order : Object.keys(rows);
    return order.filter((g: string) => rows[g]).map((g: string) => [g, rows[g]] as [string, any]);
  };
  return (
    <div className="table-wrap"><table data-testid="comparison"><thead><tr><th>Salto / fatos</th><th>Esperado</th><th>Sem a proposta</th>{withProposal && <><th>Com a proposta</th><th>Diferença</th></>}</tr></thead><tbody>
      {(["hops", "facts"] as const).flatMap((part) => groups(part).map(([g, r]: [string, any]) => (
        <tr key={part + g}>
          <td><code>{g}</code>{(r.missing_with?.length || r.missing_without?.length) ? <span className="badge bad">falta ID</span> : null}</td>
          <td><Ids ids={r.expected} /></td>
          <td><Ids ids={r.without} /></td>
          {withProposal && <><td><Ids ids={r.with} /></td>
            <td><Ids ids={r.entered.map((x: string) => "+ " + x)} cls="in" /><Ids ids={r.left} cls="out" />{r.extra_with?.length ? <div className="small muted">a mais com a proposta: {r.extra_with.length}</div> : null}</td></>}
        </tr>)))}
    </tbody></table>
    <p className="small muted">Consultas sem a proposta: {run.detail.queries.without.graph} no grafo, {run.detail.queries.without.elasticsearch} no Elasticsearch
      {run.detail.queries.with && <> · com a proposta: {run.detail.queries.with.graph} e {run.detail.queries.with.elasticsearch}</>}.</p></div>
  );
}

export function CasesScreen() {
  const canRun = useCan("tester");
  const [proposal, setProposal] = useState("");
  const [cases, setCases] = useState<any[] | null>(null);
  const [run, setRun] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [verdict, setVerdict] = useState({ verdict: "makes_sense", comment: "" });
  const [judged, setJudged] = useState<string | null>(null);
  const load = () => api("/api/cases", { query: { proposal } }).then((r) => setCases(r.cases)).catch((e) => setError(errorText(e)));
  useEffect(() => { void load(); setRun(null); }, [proposal]);

  async function runOne(id: string) {
    setBusy(id); setError(null); setJudged(null);
    try { setRun(await api(`/api/cases/${id}/run`, { body: { proposal: proposal || null } })); await load(); }
    catch (e) { setError(errorText(e)); } finally { setBusy(null); }
  }
  async function runAll() {
    setBusy("all"); setError(null);
    try { const r = await api("/api/cases/run-all", { body: { proposal: proposal || null } }); const j = await waitJob(r.job_id);
      if (j.state !== "ok") setError(j.error ?? j.state); await load(); }
    catch (e) { setError(errorText(e)); } finally { setBusy(null); }
  }
  async function judge() {
    setError(null);
    try { await api(`/api/proposals/${proposal}/judgments`, { body: { ...verdict, case: run?.case } }); setJudged("Julgamento gravado na proposta."); }
    catch (e) { setError(errorText(e)); }
  }

  return (
    <>
      <section className="panel">
        <div className="row"><TrialPicker value={proposal} onChange={setProposal} label="Comparar com a proposta" />
          {canRun && <button disabled={!!busy || !cases?.length} onClick={() => void runAll()}>Rodar todos{busy === "all" ? "…" : ""}</button>}</div>
        <Failure error={error} />
        {cases === null && !error && <p className="muted">Carregando os casos…</p>}
        {cases?.length === 0 && <p className="muted">Nenhum caso ainda. Salve um a partir da tela Travessia.</p>}
        <div className="table-wrap"><table data-testid="cases"><thead><tr><th>Caso</th><th>Investigação</th><th>Último resultado{proposal ? " com a proposta" : ""}</th><th></th></tr></thead><tbody>
          {(cases ?? []).map((c) => { const v = c.last_run ? VERDICTS[c.last_run.summary] ?? [c.last_run.summary, ""] : null; return (
            <tr key={c.id}><td><strong>{c.title}</strong><div className="small muted"><code>{c.id}</code> · {c.created_by}</div></td>
              <td className="small">{c.pattern} · {c.observable} · {c.at} · {c.network ?? c.scope ?? ""}</td>
              <td>{v ? <><span className={`badge ${v[1]}`}>{v[0]}</span>{!c.last_run.current && <span className="badge warn">versão antiga</span>}</> : <span className="muted">não rodado</span>}</td>
              <td>{canRun && <button disabled={!!busy} onClick={() => void runOne(c.id)}>{busy === c.id ? "Rodando…" : "Rodar"}</button>}</td></tr>); })}
        </tbody></table></div>
      </section>
      {run && (
        <section className="panel">
          <div className="row"><h2>Comparação · {run.case}</h2><span className={`badge ${VERDICTS[run.summary]?.[1] ?? ""}`}>{VERDICTS[run.summary]?.[0] ?? run.summary}</span></div>
          <Comparison run={run} />
          {proposal && canRun && (
            <div className="row">
              <select value={verdict.verdict} onChange={(e) => setVerdict({ ...verdict, verdict: e.target.value })}><option value="makes_sense">faz sentido</option><option value="does_not_make_sense">não faz sentido</option></select>
              <input style={{ flex: 1 }} placeholder="Comentário" value={verdict.comment} onChange={(e) => setVerdict({ ...verdict, comment: e.target.value })} />
              <button className="primary" onClick={() => void judge()}>Registrar julgamento</button>
              {judged && <span className="ok small">{judged}</span>}
            </div>)}
        </section>
      )}
    </>
  );
}
