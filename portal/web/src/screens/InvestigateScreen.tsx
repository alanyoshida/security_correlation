// Investigar: a conversation with the investigation agent, with checked answers and explorable graphs
// (openspec/changes/investigation-agent).
import { useEffect, useRef, useState } from "react";
import { api, errorText, waitJob, type Job } from "../api";
import { ExplorableGraph } from "../components/ExplorableGraph";
import type { GEdge, GNode } from "../components/GraphView";
import { Markdown } from "../components/Markdown";
import { Shown } from "../components/Shown";
import { Failure, TrialPicker } from "../components/TrialPicker";
import { handOff } from "../handoff";
import { useCan } from "../session";

type Graph = { title: string; nodes: GNode[]; edges: GEdge[]; refused: string[]; not_found: string[]; omitted: number };
type Query = { tool: string; input: Record<string, any>; error?: string | null; returned?: number; total?: number;
  total_at_least?: number; omitted?: number; truncated?: boolean };
type Delegation = { specialist: "triage" | "pattern" | "query"; input: Record<string, any>; status: string; stop: string;
  run?: string | null; seconds: number; rounds: number; usage: { input_tokens: number; output_tokens: number };
  queries: Query[]; tool_calls: { round: number; name: string; input: any; is_error: boolean }[];
  report?: { context: string; hypotheses: { technique: string | null; label: string; confidence: string }[];
    attack_paths?: { total: number } } | null; pattern?: string;
  draft?: { technique: string; yaml: string; rationale: string } | null; server_check?: { technique: string | null; status: string | null; errors: string[] } | null;
  ready_for_editor?: boolean; summary?: string | null; notes?: string | null };
const SPECIALIST: Record<string, string> = { triage: "Triagem", pattern: "Padrão", query: "Consultas" };

function DelegationView({ d }: { d: Delegation }) {
  const ask = d.specialist === "triage" ? `${d.input.type} ${d.input.value}` : d.specialist === "pattern" ? d.input.request : d.input.question;
  return (
    <details className="panel" data-testid="delegation">
      <summary>
        <strong>{SPECIALIST[d.specialist]}</strong> · {ask}{" "}
        <span className={d.status === "complete" ? "badge good" : "badge warn"}>{d.status === "complete" ? "entregue" : `incompleta (${d.stop})`}</span>
        <span className="small muted"> · {d.rounds} rodada(s) · {d.seconds} s · {d.usage.input_tokens} tokens de entrada</span>
      </summary>
      {d.report && (
        <>
          <Markdown text={d.report.context} />
          <ul className="small">{d.report.hypotheses.map((h, i) => <li key={i}><strong>{h.technique ?? "sem técnica"}</strong> {h.label} · confiança {h.confidence}</li>)}</ul>
          {d.report.attack_paths && <p className="small">Caminhos de ataque pelo alerta: {d.report.attack_paths.total}</p>}
        </>
      )}
      {d.draft && (
        <>
          <p>Rascunho <code>{d.draft.technique}</code>{" "}
            {d.server_check?.errors.length ? <span className="badge bad">{d.server_check.errors.length} erro(s)</span> : <span className="badge good">sem erros</span>}</p>
          <Markdown text={d.draft.rationale} />
          {d.ready_for_editor && d.run && d.server_check?.technique && (
            <button onClick={() => handOff("draft", { run: d.run!, technique: d.server_check!.technique!, path: `patterns/${d.server_check!.technique}.yaml`,
              text: d.draft!.yaml, status: d.server_check!.status }, "editor")} data-testid="delegation-open-editor">Abrir no editor</button>)}
        </>
      )}
      {d.summary && <Markdown text={d.summary} />}
      {d.notes && <p className="small muted">{d.notes}</p>}
      {d.queries.map((q, i) => <QueryLine key={i} q={q} />)}
      <div className="small muted">{d.tool_calls.map((c, i) => <div key={i}><code>{c.round}. {c.name}</code>{c.is_error && <span className="badge bad">erro</span>}</div>)}</div>
    </details>
  );
}

type Turn = { text?: string | null; reply?: string | null; asked?: { question: string } | null; person: string; at: string;
  status: "answered" | "waiting" | "incomplete"; stop: string; agent_text?: string | null;
  answer: null | { markdown: string; cited_ids: string[]; unverified_ids: string[];
    unanswered: { question: string; gap: string; suggestion: string }[] };
  ask: null | { question: string; options: string[] }; graphs: Graph[]; queries: Query[]; delegations?: Delegation[];
  plans?: Plan[]; usage: { input_tokens: number; output_tokens: number }; seconds: number; rounds: number };
type Plan = { types: string[]; relationships: string[]; stores: string[]; approach: string; reason: string };
type Session = { id: string; title: string; person: string; at?: string | null; proposal?: string | null; state: string;
  usage?: { input_tokens?: number }; turns?: Turn[]; pending?: { question: string; options: string[] } | null };
type Listed = { id: string; title: string; person: string; state: string; updated: string };

const APPROACH: Record<string, string> = { pattern: "padrão", traversal: "travessia", cypher: "Cypher",
  search: "busca nos fatos", delegate: "delegação", combination: "combinação" };
const STORE: Record<string, string> = { graph: "grafo", facts: "fatos" };

function PlanView({ p }: { p: Plan }) {
  return (
    <div className="small" data-testid="plan">
      <span className="badge">{APPROACH[p.approach] ?? p.approach}</span>{" "}
      {p.stores.map((s) => STORE[s] ?? s).join(" e ")} · tipos: {p.types.join(", ") || "—"}
      {" "}· relações: {p.relationships.join(", ") || "—"}
      <div className="muted">{p.reason}</div>
    </div>
  );
}

const GAP: Record<string, string> = { data: "falta de dados", model: "falta de modelo", ambiguous: "ambíguo" };

function QueryLine({ q }: { q: Query }) {
  const text = q.tool === "run_cypher" ? q.input.query : JSON.stringify({ index: q.input.index, query: q.input.query, aggs: q.input.aggs, size: q.input.size }, null, 1);
  return (
    <div className="small" data-testid="query">
      <code>{q.tool === "run_cypher" ? "Cypher" : `Elasticsearch (${q.input.index})`}</code>{" "}
      {q.error ? <span className="badge bad">erro: {q.error.slice(0, 200)}</span>
        : <Shown shown={q.returned ?? 0} total={q.total ?? null} atLeast={q.total_at_least ?? null}
            noun={q.tool === "run_cypher" ? "linhas" : "documentos"} />}
      <pre style={{ whiteSpace: "pre-wrap" }}>{text}</pre>
    </div>
  );
}

function TurnView({ turn, session, onAsk }: { turn: Turn; session: Session; onAsk: (n: GNode) => void }) {
  return (
    <div className="panel" data-testid="turn">
      <p className="small muted">{turn.person} · {turn.at?.slice(0, 16)}</p>
      {turn.reply ? <p><span className="muted">Resposta a "{turn.asked?.question}":</span> <strong>{turn.reply}</strong></p>
        : <p><strong>{turn.text}</strong></p>}
      {turn.status === "incomplete" && <div className="notice">Execução incompleta ({turn.stop}): o agente não entregou a resposta.</div>}
      {turn.status === "incomplete" && turn.agent_text && <Markdown text={turn.agent_text} />}
      {turn.status === "waiting" && turn.ask && <div className="notice">O agente perguntou: <strong>{turn.ask.question}</strong></div>}
      {turn.answer && (
        <div data-testid="answer">
          <Markdown text={turn.answer.markdown} />
          {turn.answer.cited_ids.length > 0 && (
            <p className="small">Evidência: {turn.answer.cited_ids.map((id) => turn.answer!.unverified_ids.includes(id)
              ? <span key={id} className="badge bad" title="nenhuma ferramenta devolveu este ID">{id} · não comprovado</span>
              : <span key={id} className="badge good">{id}</span>)}</p>)}
          {turn.answer.unanswered.length > 0 && (
            <div className="small"><strong>O que não foi respondido</strong>
              <ul>{turn.answer.unanswered.map((u, i) => <li key={i}><span className="badge warn">{GAP[u.gap] ?? u.gap}</span> {u.question} <span className="muted">· {u.suggestion}</span></li>)}</ul></div>)}
        </div>
      )}
      {(turn.delegations ?? []).length > 0 && (
        <div data-testid="delegations"><h4>Delegações</h4>{turn.delegations!.map((d, i) => <DelegationView key={i} d={d} />)}</div>)}
      {turn.graphs.map((g, i) => (
        <ExplorableGraph key={i} title={g.title} nodes={g.nodes} edges={g.edges} at={session.at} proposal={session.proposal} onAsk={onAsk}
          notes={(g.omitted > 0 || g.refused.length > 0) && <p className="small">
            {g.omitted > 0 && <Shown shown={g.nodes.length} total={g.nodes.length + g.omitted} noun="nós" />}
            {g.refused.length > 0 && <span className="badge bad">recusados (não vieram das ferramentas): {g.refused.join(", ")}</span>}</p>} />))}
      {(turn.plans ?? []).length > 0 && (
        <details><summary className="small">Plano do agente ({turn.plans!.length})</summary>
          {turn.plans!.map((p, i) => <PlanView key={i} p={p} />)}</details>)}
      {turn.queries.length > 0 && (
        <details><summary className="small">Consultas rodadas ({turn.queries.length})</summary>
          {turn.queries.map((q, i) => <QueryLine key={i} q={q} />)}</details>)}
      <p className="small muted">{turn.rounds} rodada(s) · {turn.seconds} s · {turn.usage.input_tokens} tokens de entrada, {turn.usage.output_tokens} de saída</p>
    </div>
  );
}

export function InvestigateScreen() {
  const canAsk = useCan("tester");
  const [status, setStatus] = useState<any>(null);
  const [list, setList] = useState<{ investigations: Listed[]; total: number } | null>(null);
  const [session, setSession] = useState<Session | null>(null);
  const [text, setText] = useState("");
  const [freeReply, setFreeReply] = useState("");
  const [newAt, setNewAt] = useState("2026-11-20T03:12:00Z");
  const [newProposal, setNewProposal] = useState("");
  const [job, setJob] = useState<Job | null>(null);
  const [error, setError] = useState<string | null>(null);
  const box = useRef<HTMLTextAreaElement>(null);

  const loadList = () => api("/api/investigations").then(setList).catch((e) => setError(errorText(e)));
  const open = (id: string) => api<Session>(`/api/investigations/${id}`).then(setSession).catch((e) => setError(errorText(e)));
  useEffect(() => { api("/api/agent/status").then(setStatus).catch(() => {}); void loadList(); }, []);

  async function create() {
    setError(null);
    try {
      const s = await api<Session>("/api/investigations", { body: { title: "", at: newAt || null, proposal: newProposal || null } });
      setSession(s); void loadList();
    } catch (e) { setError(errorText(e)); }
  }

  async function send(body: { text?: string; reply?: string }) {
    if (!session) return;
    setError(null); setJob(null);
    try {
      const r = await api(`/api/investigations/${session.id}/messages`, { body });
      const j = await waitJob(r.job_id, setJob);
      if (j.state !== "ok") setError(j.error ?? "a mensagem falhou");
      setText(""); setFreeReply("");
      await open(session.id); void loadList();
    } catch (e) { setError(errorText(e)); }
  }

  function askAbout(n: GNode) {
    setText(`Sobre ${n.type ?? "a entidade"} "${n.name ?? n.id}" (ID ${n.id}): `);
    box.current?.focus();
  }

  const off = status && !status.enabled;
  const running = job?.state === "running";
  const pending = session?.state === "waiting" ? session.pending : null;
  return (
    <div className="split">
      <section>
        {!session && <div className="panel muted">Escolha uma investigação ou abra uma nova.</div>}
        {session && (
          <>
            <div className="panel small">
              <strong>{session.title || "(sem título)"}</strong> · {session.id} · horário {session.at ?? "sem horário"} · proposta {session.proposal ?? "nenhuma"}
              {session.usage?.input_tokens ? ` · ${session.usage.input_tokens} tokens de entrada até aqui` : ""}
            </div>
            {(session.turns ?? []).map((t, i) => <TurnView key={i} turn={t} session={session} onAsk={askAbout} />)}
            {pending && canAsk && (
              <div className="panel" data-testid="ask-card">
                <p><strong>O agente pergunta:</strong> {pending.question}</p>
                <div className="row">{pending.options.map((o) => <button key={o} disabled={running} onClick={() => void send({ reply: o })} data-testid="ask-option">{o}</button>)}</div>
                <div className="row"><input style={{ flex: 1 }} placeholder="Ou responda livremente" value={freeReply} onChange={(e) => setFreeReply(e.target.value)} />
                  <button disabled={running || !freeReply.trim()} onClick={() => void send({ reply: freeReply })}>Responder</button></div>
              </div>
            )}
            {canAsk ? (
              <div className="panel">
                <textarea ref={box} rows={3} maxLength={4000} value={text} onChange={(e) => setText(e.target.value)}
                  placeholder="Pergunte sobre os dados: quais service accounts este recurso usa? quais vulnerabilidades críticas estão em recursos expostos?"
                  onKeyDown={(e) => { if ((e.ctrlKey || e.metaKey) && e.key === "Enter" && text.trim()) void send({ text }); }} data-testid="investigation-text" />
                <div className="row">
                  <button className="primary" disabled={!!off || running || !text.trim()} onClick={() => void send({ text })} data-testid="send-question">Perguntar (Ctrl+Enter)</button>
                  {running && <span className="notice small">O agente está investigando…</span>}
                </div>
              </div>
            ) : <div className="notice small">Você pode ler as investigações. Perguntar exige o papel testador.</div>}
          </>
        )}
        <Failure error={error} />
      </section>
      <aside className="panel">
        {status && <p className="small">Modelo <code>{status.model}</code> · até {status.max_rounds} rodadas e {status.max_seconds} s por mensagem · as respostas das ferramentas vão para a {status.sends_data_to}.</p>}
        {off && <div className="notice" data-testid="agent-off">Agente desligado: {status.reason}</div>}
        {canAsk && (
          <div className="form">
            <label>Horário (UTC)<input value={newAt} onChange={(e) => setNewAt(e.target.value)} /></label>
            <TrialPicker value={newProposal} onChange={setNewProposal} />
            <button onClick={() => void create()} data-testid="new-investigation">Nova investigação</button>
          </div>
        )}
        <h3>Investigações</h3>
        {list && <Shown shown={list.investigations.length} total={list.total} noun="investigações" />}
        {list?.investigations.map((s) => (
          <div key={s.id} className={session?.id === s.id ? "clickable selected small" : "clickable small"} onClick={() => void open(s.id)} data-testid="investigation-item">
            <strong>{s.title || s.id}</strong> <span className="muted">· {s.person} · {s.updated?.slice(0, 16)}{s.state === "waiting" ? " · aguardando resposta" : ""}</span>
          </div>))}
      </aside>
    </div>
  );
}
