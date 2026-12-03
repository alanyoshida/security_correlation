// Cypher: free read-only queries, as a table and as a graph (design P4).
import { Shown } from "../components/Shown";
import { useState } from "react";
import { api, errorText } from "../api";
import { GraphView } from "../components/GraphView";
import { Failure } from "../components/TrialPicker";

type Result = { columns: string[]; rows: unknown[][]; row_count: number; truncated: boolean; total?: number; total_at_least?: number; max_rows: number; elapsed_ms: number; timeout_s: number; graph: { nodes: any[]; edges: any[] }; warning: string };

function cell(v: unknown): string {
  if (v && typeof v === "object" && "node" in (v as any)) return `(${(v as any).labels?.join(":")} ${(v as any).props?.name ?? (v as any).node})`;
  if (v && typeof v === "object" && "relationship" in (v as any)) return `[:${(v as any).relationship}]`;
  return typeof v === "object" ? JSON.stringify(v) : String(v);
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
