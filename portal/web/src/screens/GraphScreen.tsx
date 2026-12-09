// Grafo: search an entity, expand its neighbourhood, choose a proposal under trial (spec graph-visualization).
import { useMemo, useState } from "react";
import { api, errorText } from "../api";
import { ACCESS_TYPES, EdgeDetails, GraphView, type GEdge, type GNode } from "../components/GraphView";
import { Shown } from "../components/Shown";
import { Failure, TrialPicker } from "../components/TrialPicker";

export type Observed = { node: GNode; side: "target" | "actor"; window: { start: string; end: string; size: string; at_given: boolean } | null;
  total_pairs: number; shown: number; limit: number; total_accesses: number; without_actor: number;
  summary: { permitted: number; not_permitted: number; unused: number }; nodes: GNode[]; edges: GEdge[]; unused: GEdge[];
  denied: Denied };
// Denied calls (AccessDenied and others): attempts, not accesses. Listed apart, never drawn as an edge
// (openspec/changes/cloudtrail-denied-calls).
export type Denied = { total: number; total_pairs: number; shown: number;
  pairs: { from: string; to: string; count: number; first: string | null; last: string | null; errors: Record<string, number> }[] };
export const WINDOWS: [string, string][] = [["PT1H", "1 hora"], ["P1D", "1 dia"], ["P7D", "7 dias"], ["P30D", "30 dias"]];
const edgeKey = (x: GEdge) => `${x.from}|${x.relationship}|${x.to}|${x.since ?? ""}`;

type Neighbors = { node: GNode; total: number; shown: number; limit: number; by_relationship: Record<string, number>; nodes: GNode[]; edges: GEdge[] };

export function GraphScreen() {
  const [q, setQ] = useState("api-checkout");
  const [found, setFound] = useState<GNode[]>([]);
  const [foundTotal, setFoundTotal] = useState(0);
  const [proposal, setProposal] = useState("");
  const [relationship, setRelationship] = useState("");
  const [nodes, setNodes] = useState<GNode[]>([]);
  const [edges, setEdges] = useState<GEdge[]>([]);
  const [last, setLast] = useState<Neighbors | null>(null);
  const [edge, setEdge] = useState<GEdge | null>(null);
  const [node, setNode] = useState<GNode | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [observed, setObserved] = useState<Observed | null>(null);
  const [obsAt, setObsAt] = useState("");
  const [obsWindow, setObsWindow] = useState("P1D");

  // The observed accesses only live on the screen: they are drawn over the neighbourhood, the unused
  // permissions replace their ACCESSES edge, and searching another entity drops them.
  const shownNodes = useMemo(() => {
    const byId = new Map(nodes.map((n) => [n.id, n]));
    observed?.nodes.forEach((n) => { if (!byId.has(n.id)) byId.set(n.id, n); });
    return [...byId.values()];
  }, [nodes, observed]);
  const shownEdges = useMemo(() => {
    const byKey = new Map(edges.map((x) => [edgeKey(x), x]));
    observed?.unused.forEach((x) => byKey.set(edgeKey(x), { ...byKey.get(edgeKey(x)), ...x }));
    observed?.edges.forEach((x) => byKey.set(edgeKey(x), x));
    return [...byKey.values()];
  }, [edges, observed]);

  async function observe() {
    if (!node) return;
    setError(null);
    try { setObserved(await api<Observed>("/api/entities/observed-access", { query: { id: node.id, window: obsWindow, at: obsAt.trim() || null, proposal: proposal || null } })); }
    catch (err) { setError(errorText(err)); }
  }

  async function search(e?: React.FormEvent) {
    e?.preventDefault();
    setError(null);
    setObserved(null);
    try { const r = await api<{ entities: GNode[]; total: number }>("/api/entities", { query: { q } }); setFound(r.entities); setFoundTotal(r.total); }
    catch (err) { setError(errorText(err)); }
  }

  async function expand(id: string, reset = false, rel = relationship) {
    setError(null);
    try {
      const r = await api<Neighbors>("/api/entities/neighbors", { query: { id, proposal, relationship: rel } });
      setLast(r);
      setNode(r.node);
      if (reset && observed && observed.node.id !== id) setObserved(null);
      const merge = <T,>(old: T[], add: T[], key: (x: T) => string) => {
        const seen = new Map((reset ? [] : old).map((x) => [key(x), x]));
        add.forEach((x) => seen.set(key(x), x));
        return [...seen.values()];
      };
      setNodes((old) => merge(old, [r.node, ...r.nodes], (n) => n.id));
      setEdges((old) => merge(old, r.edges, (x) => `${x.from}|${x.relationship}|${x.to}|${x.since ?? ""}`));
    } catch (err) { setError(errorText(err)); }
  }

  return (
    <div className="split">
      <section className="panel">
        <form className="form" onSubmit={search}>
          <label>Entidade (ID ou nome)<input value={q} onChange={(e) => setQ(e.target.value)} data-testid="entity-query" /></label>
          <TrialPicker value={proposal} onChange={(v) => { setProposal(v); if (node) void expand(node.id, true); }} />
          <button className="primary" type="submit">Buscar</button>
        </form>
        <Failure error={error} />
        {found.length > 0 && <p><Shown shown={found.length} total={foundTotal} noun="entidades" hint="refine a busca" /></p>}
        {found.length > 0 && (
          <div className="table-wrap"><table><thead><tr><th>Tipo</th><th>Nome</th><th>ID</th></tr></thead><tbody>
            {found.map((n) => (
              <tr key={n.id} className="clickable" onClick={() => { setRelationship(""); void expand(n.id, true, ""); }}>
                <td>{n.type}</td><td>{n.name}</td><td className="small muted">{n.id}</td>
              </tr>))}
          </tbody></table></div>
        )}
        {last && (
          <div className="row small">
            <span>Mostrando {last.shown} de {last.total} vizinhos de <strong>{last.node.name ?? last.node.id}</strong></span>
            <label>Relação
              <select value={relationship} onChange={(e) => { setRelationship(e.target.value); void expand(last.node.id, true, e.target.value); }}>
                <option value="">todas</option>
                {Object.entries(last.by_relationship).map(([r, n]) => <option key={r} value={r}>{r} ({n})</option>)}
              </select>
            </label>
            <span className="muted">Clique num nó para expandir.</span>
          </div>
        )}
        {node && ACCESS_TYPES.has(node.type ?? "") && (
          <div className="observed-box small" data-testid="observed-access">
            <strong>Acessos observados</strong> <span className="muted">quem de fato acessou, pelo log; nada é gravado no grafo</span>
            <div className="row">
              <label>Fim da janela<input value={obsAt} onChange={(e) => setObsAt(e.target.value)} placeholder="vazio = último acesso" data-testid="observed-at" /></label>
              <label>Janela
                <select value={obsWindow} onChange={(e) => setObsWindow(e.target.value)} data-testid="observed-window">
                  {WINDOWS.map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                </select>
              </label>
              <button type="button" onClick={() => void observe()} data-testid="observed-run">Ver acessos observados</button>
              {observed && <button type="button" onClick={() => setObserved(null)} data-testid="observed-clear">Limpar</button>}
            </div>
            {observed && <ObservedLegend r={observed} />}
          </div>
        )}
        <GraphView nodes={shownNodes} edges={shownEdges} highlight={node ? [node.id] : []} onNode={(n) => void expand(n.id)} onEdge={setEdge} />
      </section>
      <aside className="panel">
        <h3>Aresta</h3>
        <EdgeDetails edge={edge} />
        <h3>Nó</h3>
        {node ? <dl className="kv small"><dt>tipo</dt><dd>{node.type}</dd><dt>id</dt><dd>{node.id}</dd>
          {Object.entries(node.props ?? {}).map(([k, v]) => [<dt key={k}>{k}</dt>, <dd key={k + "v"}>{String(v)}</dd>])}</dl>
          : <p className="muted small">Nenhum nó escolhido.</p>}
        <p className="small"><span className="badge">definitiva</span> linha cheia · <span className="badge trial">em teste</span> tracejada</p>
        {observed && <p className="small"><span className="badge observed">observada</span> pontilhada, do log ·{" "}
          <span className="badge not-permitted">sem permissão</span> · <span className="badge unused">permissão sem uso</span> traço longo</p>}
      </aside>
    </div>
  );
}

function DeniedList({ d, names }: { d: Denied; names: Map<string, string> }) {
  if (!d || d.total === 0) return null;
  const name = (id: string) => names.get(id) ?? id.split("/").pop() ?? id;
  return (
    <div data-testid="observed-denied">
      <p><span className="badge not-permitted">{d.total} {d.total === 1 ? "tentativa negada" : "tentativas negadas"}</span>{" "}
        <Shown shown={d.shown} total={d.total_pairs} noun="pares" hint="encurte a janela" /> · tentativas, não acessos: não entram no grafo</p>
      <ul className="small">
        {d.pairs.map((p) => (
          <li key={`${p.from}|${p.to}`}>{name(p.from)} → {name(p.to)}: {p.count}×{" "}
            {Object.entries(p.errors).map(([e, n]) => `${e} (${n})`).join(", ")} · {p.first} a {p.last}</li>
        ))}
      </ul>
    </div>
  );
}

export function ObservedLegend({ r }: { r: Observed }) {
  const names = new Map(r.nodes.map((n) => [n.id, n.name ?? n.id]));
  names.set(r.node.id, r.node.name ?? r.node.id);
  if (!r.window) return (
    <div data-testid="observed-legend">
      <p>Nenhum acesso registrado para {r.node.name ?? r.node.id}.</p>
      <DeniedList d={r.denied} names={names} />
    </div>
  );
  const unusedNames = r.unused.map((u) => names.get(r.side === "target" ? u.from : u.to) ?? u.from);
  return (
    <div data-testid="observed-legend">
      <p>Janela de {r.window.start} a {r.window.end}{r.window.at_given ? "" : " (fim no último acesso)"} ·{" "}
        <Shown shown={r.shown} total={r.total_pairs} noun="pares" hint="encurte a janela" /> · {r.total_accesses} acessos</p>
      <p>
        <span className="badge observed">{r.summary.permitted} com permissão</span>{" "}
        <span className="badge not-permitted">{r.summary.not_permitted} sem permissão no grafo</span>{" "}
        <span className="badge unused">{r.summary.unused} permissões sem uso</span>
        {r.without_actor > 0 && <> · {r.without_actor} {r.without_actor === 1 ? "acesso sem ator" : "acessos sem ator"} (identidade fora do grafo)</>}
      </p>
      {unusedNames.length > 0 && <p className="muted">Sem uso na janela: {unusedNames.join(", ")}</p>}
      <DeniedList d={r.denied} names={names} />
    </div>
  );
}
