// A graph the person can keep exploring: click a node to expand its neighbours, bring the facts of an
// entity, see the targets of a fact, or take the node back to the conversation. The expansion goes to the
// portal API directly (never to the agent), with the session's instant and proposal
// (openspec/changes/investigation-agent, spec result-graph).
import { useMemo, useState } from "react";
import { api, errorText } from "../api";
import { ACCESS_TYPES, EdgeDetails, GraphView, type GEdge, type GNode } from "./GraphView";
import { type Observed } from "../screens/GraphScreen";
import { Shown } from "./Shown";
import { Failure } from "./TrialPicker";

type Neighbors = { total: number; shown: number; by_relationship: Record<string, number>; nodes: GNode[]; edges: GEdge[] };
type FactSummary = { id: string; type?: string; title?: string; severity?: string; state?: string; target?: string };
type EntityFacts = { by_type: Record<string, { total: number; limit: number; facts: FactSummary[] }> };
const FACT_RELATIONSHIP: Record<string, string> = { Finding: "AFFECTS", Incident: "INVOLVES", Risk: "REFERS_TO", NetworkFlow: "FLOWS_FROM" };
const TYPE_NAMES: Record<string, string> = { Finding: "achados abertos", Incident: "incidentes", Risk: "riscos", NetworkFlow: "fluxos" };

export function ExplorableGraph({ title, nodes, edges, at, proposal, onAsk, notes }: {
  title: string; nodes: GNode[]; edges: GEdge[]; at?: string | null; proposal?: string | null;
  onAsk?: (node: GNode) => void; notes?: React.ReactNode;
}) {
  const [extraNodes, setExtraNodes] = useState<GNode[]>([]);
  const [extraEdges, setExtraEdges] = useState<GEdge[]>([]);
  const [selected, setSelected] = useState<GNode | null>(null);
  const [edge, setEdge] = useState<GEdge | null>(null);
  const [relationship, setRelationship] = useState("");
  const [last, setLast] = useState<React.ReactNode>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  // Observed accesses: drawn over the graph; an unused permission replaces its ACCESSES edge.
  const [unused, setUnused] = useState<GEdge[]>([]);

  const all = useMemo(() => {
    const byId = new Map<string, GNode>();
    [...nodes, ...extraNodes].forEach((n) => byId.set(n.id, { ...byId.get(n.id), ...n }));
    const seen = new Set<string>();
    const marks = new Map(unused.map((u) => [`${u.from}|${u.relationship}|${u.to}`, u]));
    const es = [...edges, ...extraEdges, ...unused].map((e) => marks.has(`${e.from}|${e.relationship}|${e.to}`) ? { ...e, ...marks.get(`${e.from}|${e.relationship}|${e.to}`) } : e).filter((e) => {
      const key = `${e.from}|${e.relationship}|${e.to}`;
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    });
    return { nodes: [...byId.values()], edges: es };
  }, [nodes, edges, extraNodes, extraEdges, unused]);

  function add(ns: GNode[], es: GEdge[]) {
    setExtraNodes((cur) => [...cur, ...ns]);
    setExtraEdges((cur) => [...cur, ...es]);
  }

  async function run(work: () => Promise<void>) {
    setError(null); setBusy(true);
    try { await work(); } catch (e) { setError(errorText(e)); } finally { setBusy(false); }
  }

  const expand = (n: GNode, rel = relationship) => run(async () => {
    const r = await api<Neighbors>("/api/entities/neighbors", { query: { id: n.id, at: at ?? null, proposal: proposal ?? null, relationship: rel || null } });
    add(r.nodes, r.edges);
    setLast(<>
      Vizinhos de <strong>{n.name ?? n.id}</strong>: <Shown shown={r.shown} total={r.total} noun="arestas" hint="filtre por relação" />
      {r.total > r.shown && (
        <select value={rel} onChange={(e) => { setRelationship(e.target.value); void expand(n, e.target.value); }} data-testid="expand-relationship">
          <option value="">todas as relações</option>
          {Object.entries(r.by_relationship).map(([k, v]) => <option key={k} value={k}>{k} ({v})</option>)}
        </select>)}
    </>);
  });

  const facts = (n: GNode) => run(async () => {
    const r = await api<EntityFacts>("/api/entities/facts", { query: { id: n.id, proposal: proposal ?? null } });
    const ns: GNode[] = [], es: GEdge[] = [];
    Object.entries(r.by_type).forEach(([kind, group]) => group.facts.forEach((f) => {
      ns.push({ id: f.id, type: f.type ?? kind, name: f.title ?? f.id, fact: true, severity: f.severity ?? null, state: f.state ?? null });
      es.push({ from: f.id, to: n.id, relationship: FACT_RELATIONSHIP[kind], fact: true });
    }));
    add(ns, es);
    setLast(<>
      Fatos de <strong>{n.name ?? n.id}</strong>:{" "}
      {Object.entries(r.by_type).map(([kind, g]) => <span key={kind}> {TYPE_NAMES[kind] ?? kind} <Shown shown={g.facts.length} total={g.total} /></span>)}
    </>);
  });

  const observe = (n: GNode) => run(async () => {
    const r = await api<Observed>("/api/entities/observed-access", { query: { id: n.id, window: "P1D", at: at ?? null, proposal: proposal ?? null } });
    add(r.nodes, r.edges);
    setUnused((cur) => [...cur, ...r.unused]);
    setLast(r.window ? <>
      Acessos observados de <strong>{n.name ?? n.id}</strong> (1 dia até {r.window.end}): <Shown shown={r.shown} total={r.total_pairs} noun="pares" />
      {" "}· {r.summary.permitted} com permissão · {r.summary.not_permitted} sem permissão no grafo · {r.summary.unused} permissões sem uso
      {r.without_actor > 0 && <> · {r.without_actor} sem ator</>}
    </> : <>Nenhum acesso registrado para <strong>{n.name ?? n.id}</strong>.</>);
  });

  const targets = (n: GNode) => run(async () => {
    const r = await api<{ relationship: string; targets: GNode[] }>(`/api/facts/${encodeURIComponent(n.id)}`);
    add(r.targets, r.targets.map((t) => ({ from: n.id, to: t.id, relationship: r.relationship, fact: true })));
    setLast(<>Alvos de <strong>{n.id}</strong>: {r.targets.length}</>);
  });

  return (
    <div className="panel" data-testid="explorable-graph">
      <h4>{title}</h4>
      {notes}
      <p className="small muted">Clique num nó para expandir. A expansão consulta o portal direto, sem passar pelo agente.</p>
      <GraphView nodes={all.nodes} edges={all.edges} highlight={selected ? [selected.id] : []} layout="cose" height={380}
        onNode={(n) => { setSelected(n); setEdge(null); }} onEdge={(e) => { setEdge(e); setSelected(null); }} />
      {selected && (
        <div className="small" data-testid="node-menu">
          <strong>{selected.name ?? selected.id}</strong> <span className="muted">({selected.type}{selected.severity ? `, ${selected.severity}` : ""}{selected.state ? `, ${selected.state}` : ""}) · {selected.id}</span>
          <div className="row">
            {!selected.fact && <button disabled={busy} onClick={() => void expand(selected)} data-testid="expand-node">Expandir vizinhos</button>}
            {!selected.fact && <button disabled={busy} onClick={() => void facts(selected)} data-testid="node-facts">Ver fatos</button>}
            {!selected.fact && ACCESS_TYPES.has(selected.type ?? "") && <button disabled={busy} onClick={() => void observe(selected)} data-testid="node-observed">Ver acessos observados</button>}
            {selected.fact && <button disabled={busy} onClick={() => void targets(selected)} data-testid="fact-targets">Ver alvos</button>}
            {onAsk && <button onClick={() => onAsk(selected)} data-testid="ask-about-node">Perguntar sobre este nó</button>}
          </div>
        </div>
      )}
      {edge && <EdgeDetails edge={edge} />}
      {last && <p className="small" data-testid="expansion">{last}</p>}
      <Failure error={error} />
    </div>
  );
}
