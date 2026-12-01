// Grafo: search an entity, expand its neighbourhood, choose a proposal under trial (spec graph-visualization).
import { useState } from "react";
import { api, errorText } from "../api";
import { EdgeDetails, GraphView, type GEdge, type GNode } from "../components/GraphView";
import { Shown } from "../components/Shown";
import { Failure, TrialPicker } from "../components/TrialPicker";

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

  async function search(e?: React.FormEvent) {
    e?.preventDefault();
    setError(null);
    try { const r = await api<{ entities: GNode[]; total: number }>("/api/entities", { query: { q } }); setFound(r.entities); setFoundTotal(r.total); }
    catch (err) { setError(errorText(err)); }
  }

  async function expand(id: string, reset = false, rel = relationship) {
    setError(null);
    try {
      const r = await api<Neighbors>("/api/entities/neighbors", { query: { id, proposal, relationship: rel } });
      setLast(r);
      setNode(r.node);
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
        <GraphView nodes={nodes} edges={edges} highlight={node ? [node.id] : []} onNode={(n) => void expand(n.id)} onEdge={setEdge} />
      </section>
      <aside className="panel">
        <h3>Aresta</h3>
        <EdgeDetails edge={edge} />
        <h3>Nó</h3>
        {node ? <dl className="kv small"><dt>tipo</dt><dd>{node.type}</dd><dt>id</dt><dd>{node.id}</dd>
          {Object.entries(node.props ?? {}).map(([k, v]) => [<dt key={k}>{k}</dt>, <dd key={k + "v"}>{String(v)}</dd>])}</dl>
          : <p className="muted small">Nenhum nó escolhido.</p>}
        <p className="small"><span className="badge">definitiva</span> linha cheia · <span className="badge trial">em teste</span> tracejada</p>
      </aside>
    </div>
  );
}
