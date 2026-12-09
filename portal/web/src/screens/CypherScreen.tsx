// Cypher: free read-only queries, as a table and as a graph (design P4), with an assistant that writes
// the query from a question in natural language (openspec/changes/cypher-assistant). The assistant
// never runs anything: its query goes to the editor, and only the Run button runs it.
import { Shown } from "../components/Shown";
import { useEffect, useState } from "react";
import { api, errorText } from "../api";
import { GraphView } from "../components/GraphView";
import { Markdown } from "../components/Markdown";
import { Failure } from "../components/TrialPicker";

type Result = { columns: string[]; rows: unknown[][]; row_count: number; truncated: boolean; total?: number; total_at_least?: number; max_rows: number; elapsed_ms: number; timeout_s: number; graph: { nodes: any[]; edges: any[] }; warning: string };

type Assist = {
  status: "delivered" | "outside_graph" | "unchecked" | "incomplete";
  query: string | null; checked: boolean; explanation: string; assumptions: string[];
  types: string[]; relationships: string[]; limit: number | null;
  outside: { indices: string[]; reason: string } | null;
  problems: string[]; stop: string; model: string; seconds: number;
};

const STOPS: Record<string, string> = {
  time_limit: "o tempo do assistente acabou",
  round_limit: "o assistente passou do limite de rodadas",
  delivery_limit: "a consulta não passou na conferência depois das tentativas",
};

function cell(v: unknown): string {
  if (v && typeof v === "object" && "node" in (v as any)) return `(${(v as any).labels?.join(":")} ${(v as any).props?.name ?? (v as any).node})`;
  if (v && typeof v === "object" && "relationship" in (v as any)) return `[:${(v as any).relationship}]`;
  return typeof v === "object" ? JSON.stringify(v) : String(v);
}

function Assistant({ query, lastError, onQuery }: { query: string; lastError: string | null; onQuery: (q: string) => void }) {
  const [status, setStatus] = useState<{ enabled: boolean; reason?: string } | null>(null);
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<Assist | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [undo, setUndo] = useState<string | null>(null);

  useEffect(() => { api("/api/agent/status").then(setStatus).catch(() => setStatus(null)); }, []);
  const off = status !== null && !status.enabled;

  async function ask(refine: boolean) {
    setBusy(true); setError(null);
    try {
      const body: any = { question };
      if (refine) body.previous = { query, error: lastError };
      const a = await api<Assist>("/api/cypher/assist", { body });
      setAnswer(a);
      if (a.query && a.status !== "outside_graph") { setUndo(query); onQuery(a.query); }
    } catch (err) { setError(errorText(err)); }
    finally { setBusy(false); }
  }

  return (
    <div className="assistant" data-testid="cypher-assistant">
      <label className="small muted" htmlFor="cypher-question">Pergunte em português e o assistente escreve a consulta. Ela vai para o editor e só roda quando você clicar em Executar.</label>
      <textarea id="cypher-question" rows={2} value={question} disabled={off || busy} maxLength={2000} data-testid="cypher-question"
        placeholder="Ex.: quais workloads rodam no cluster eks-pagamentos?" onChange={(e) => setQuestion(e.target.value)} />
      <div className="row">
        <button disabled={off || busy || !question.trim()} onClick={() => void ask(false)} data-testid="cypher-ask">{busy ? "Gerando…" : "Gerar consulta"}</button>
        <button disabled={off || busy || !question.trim() || !query.trim()} onClick={() => void ask(true)}
          title="Envia a pergunta, a consulta do editor e o erro da última execução (nunca as linhas do resultado)">Refinar</button>
        {undo !== null && <button onClick={() => { onQuery(undo); setUndo(null); }}>Desfazer</button>}
        <span className="small muted">A pergunta vai para a API da Anthropic: use só dados sintéticos.</span>
      </div>
      {off && <div className="notice small" data-testid="cypher-assistant-off">Assistente desligado: {status?.reason}. O editor e a execução continuam funcionando.</div>}
      <Failure error={error} />
      {answer && (
        <div className="assist-answer small" data-testid="cypher-answer">
          {answer.status === "outside_graph" && <div className="notice">Isto não está no grafo. {answer.outside?.reason} {answer.outside?.indices.length ? <>Índice: {answer.outside.indices.map((i) => <code key={i}>{i} </code>)}.</> : null} Busque pela tela <a href="#investigate">Investigar</a>.</div>}
          {answer.status === "unchecked" && <div className="notice" data-testid="cypher-unchecked">A consulta não passou na conferência contra a ontologia: {answer.problems.join("; ")}</div>}
          {answer.status === "incomplete" && <div className="notice">O assistente não terminou ({STOPS[answer.stop] ?? answer.stop}).{answer.query ? " O editor recebeu a última consulta conferida." : ""}</div>}
          {answer.explanation && <Markdown text={answer.explanation} />}
          {answer.status !== "outside_graph" && answer.outside && <p className="muted">Ficou de fora: {answer.outside.reason}</p>}
          {answer.assumptions.length > 0 && <><b>Suposições</b><ul>{answer.assumptions.map((s, i) => <li key={i}>{s}</li>)}</ul></>}
          <p className="muted">
            {answer.types.length > 0 && <>Tipos: {answer.types.map((t) => <code key={t}>{t} </code>)} </>}
            {answer.relationships.length > 0 && <>Relações: {answer.relationships.map((r) => <code key={r}>{r} </code>)} </>}
            {answer.limit !== null && <>· a consulta traz no máximo {answer.limit} linhas </>}
            · {answer.model}, {answer.seconds} s
          </p>
        </div>
      )}
    </div>
  );
}

export function CypherScreen() {
  const [query, setQuery] = useState("MATCH (a:Workload)-[r:RUNS_ON]->(c:Cluster) RETURN a, r, c LIMIT 25");
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function run() {
    setBusy(true); setError(null);
    try { setResult(await api<Result>("/api/cypher", { body: { query } })); }
    catch (err) { setError(errorText(err)); setResult(null); }
    finally { setBusy(false); }
  }

  return (
    <section className="panel">
      <div className="notice small">A consulta livre mostra o grafo cru, inclusive as arestas em teste (<code>load_state: in_trial</code>). Só leitura: escrita é recusada, cada consulta tem limite de 10 s e de 1.000 linhas, e fica registrada na auditoria.</div>
      <Assistant query={query} lastError={error} onQuery={setQuery} />
      <textarea className="code" rows={5} value={query} onChange={(e) => setQuery(e.target.value)} data-testid="cypher-query"
        onKeyDown={(e) => { if ((e.ctrlKey || e.metaKey) && e.key === "Enter") void run(); }} />
      <div className="row"><button className="primary" disabled={busy} onClick={() => void run()} data-testid="run-cypher">Executar (Ctrl+Enter)</button>
        {result && <span className="small muted">{result.elapsed_ms} ms · </span>}
        {result && <Shown shown={Math.min(200, result.row_count)} total={result.total ?? null} atLeast={result.total_at_least ?? null} noun="linhas"
          hint={result.row_count > 200 ? `a tabela mostra 200; o servidor devolveu ${result.row_count}` : undefined} />}</div>
      <Failure error={error} />
      {result && (
        <div className="cols2">
          <div className="table-wrap"><table><thead><tr>{result.columns.map((c) => <th key={c}>{c}</th>)}</tr></thead>
            <tbody>{result.rows.slice(0, 200).map((r, i) => <tr key={i}>{r.map((v, j) => <td key={j} className="small">{cell(v)}</td>)}</tr>)}</tbody></table></div>
          <GraphView nodes={result.graph.nodes} edges={result.graph.edges} height={420} />
        </div>
      )}
    </section>
  );
}
