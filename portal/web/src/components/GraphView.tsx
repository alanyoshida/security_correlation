// Graph component shared by the neighbourhood, the traversal and the Cypher result (design P9).
// Final edges are solid; edges under trial are dashed and coloured; highlighted nodes are the current hop.
import cytoscape, { type Core, type ElementDefinition } from "cytoscape";
import { useEffect, useRef, useState } from "react";

export type GNode = { id: string; type?: string | null; name?: string | null; props?: Record<string, unknown>;
  fact?: boolean; severity?: string | null; state?: string | null };
export type GEdge = { id?: string; from: string; to: string; relationship: string; in_trial?: boolean; fact?: boolean;
  observed?: boolean; unused?: boolean; count?: number; permission?: "permitted" | "not_permitted"; [k: string]: unknown };

// Observed accesses (spec observed-access) and the entity types that can have them.
export const ACCESS_TYPES = new Set(["Bucket", "Database", "DataStore", "HumanIdentity", "WorkloadIdentity", "Identity"]);
const OPERATION_NAMES: Record<string, string> = { read: "leituras", write: "escritas", delete: "exclusões", list: "listagens" };
// Line width by band of the access count: 1–9, 10–99, 100 and more.
const observedWidth = (n = 0) => (n >= 100 ? 6 : n >= 10 ? 4 : 2);

// Facts (findings, incidents, risks) live in Elasticsearch: diamonds coloured by severity, dashed edges.
const SEVERITY_COLORS: Record<string, string> = { critical: "#b91c1c", high: "#ea580c", medium: "#ca8a04", low: "#65a30d" };
const FACT_COLOR = "#7c2d12";

const MIN_ZOOM = 0.05, MAX_ZOOM = 3;
// Fitting a small graph would blow it up to MAX_ZOOM; the automatic fit stops here (the person can still zoom in).
const FIT_ZOOM = 1.2;

function fit(c: Core) {
  c.fit(undefined, 20);
  if (c.zoom() > FIT_ZOOM) { c.zoom(FIT_ZOOM); c.center(); }
}
// The zoom bar is logarithmic: each step of the bar multiplies the zoom by the same factor.
const toBar = (z: number) => Math.round(100 * Math.log(z / MIN_ZOOM) / Math.log(MAX_ZOOM / MIN_ZOOM));
const fromBar = (v: number) => MIN_ZOOM * Math.pow(MAX_ZOOM / MIN_ZOOM, v / 100);
// How each layout spreads the nodes: breadthfirst (the traversal, one level per hop) kept compact; cose with
// long edges and strong repulsion, so that a node with many neighbours leaves room for the edge labels.
const LAYOUTS = {
  cose: { name: "cose", idealEdgeLength: () => 110, nodeRepulsion: () => 60000, numIter: 2000 },
  breadthfirst: { name: "breadthfirst", directed: true, spacingFactor: 0.85, avoidOverlap: true },
};

const TYPE_COLORS: Record<string, string> = {
  Workload: "#0f766e", VirtualMachine: "#0f766e", Function: "#0f766e", Cluster: "#155e75", Image: "#6d28d9",
  Repository: "#7c3aed", NetworkAddress: "#64748b", Scope: "#b45309", BusinessUnit: "#be123c", Owner: "#be185d",
  WorkloadIdentity: "#1d4ed8", HumanIdentity: "#1d4ed8", Credential: "#1e40af", Database: "#047857", Bucket: "#047857",
};

function css(name: string) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || "#888";
}

export function GraphView(props: {
  nodes: GNode[]; edges: GEdge[]; highlight?: string[]; onNode?: (n: GNode) => void; onEdge?: (e: GEdge) => void;
  layout?: "cose" | "breadthfirst"; height?: number;
}) {
  const box = useRef<HTMLDivElement>(null);
  const cy = useRef<Core | null>(null);
  const handlers = useRef(props);
  handlers.current = props;
  const [bar, setBar] = useState(50);

  useEffect(() => {
    const fg = css("--fg"), muted = css("--muted"), trial = css("--trial"), accent = css("--accent");
    const bg = css("--bg"), line = css("--line"), bad = css("--bad");
    cy.current = cytoscape({
      container: box.current!,
      maxZoom: MAX_ZOOM,
      minZoom: MIN_ZOOM,
      style: [
        { selector: "node", style: { label: "data(label)", "font-size": 10, color: fg, "text-valign": "bottom",
          "text-margin-y": 4, "background-color": "data(color)", width: 22, height: 22, "text-wrap": "ellipsis",
          "text-max-width": "140px" } },
        { selector: "node.hl", style: { "border-width": 4, "border-color": accent, width: 30, height: 30 } },
        { selector: "node.fact", style: { shape: "diamond", width: 20, height: 20 } },
        { selector: "edge", style: { width: 1.5, "line-color": muted, "target-arrow-color": muted,
          "target-arrow-shape": "triangle", "curve-style": "bezier", label: "data(label)", "font-size": 9,
          color: fg, "text-rotation": "autorotate",
          // The label sits on a patch of the graph background, so the lines that cross it do not hide it;
          // below a legible size on screen it is not drawn at all.
          "text-background-color": bg, "text-background-opacity": 0.9, "text-background-padding": "2px",
          "text-background-shape": "roundrectangle", "text-border-color": line, "text-border-width": 1,
          "text-border-opacity": 1, "min-zoomed-font-size": 7 } },
        { selector: "edge.fact", style: { "line-style": "dashed", width: 1.2 } },
        { selector: "edge.trial", style: { "line-style": "dashed", "line-color": trial, "target-arrow-color": trial,
          color: trial, width: 2.5 } },
        // Observed in the log, not stored in the graph: dotted, in the accent colour, thicker with more accesses.
        { selector: "edge.observed", style: { "line-style": "dotted", "line-color": accent, "target-arrow-color": accent,
          color: accent, width: "data(width)" } },
        { selector: "edge.not-permitted", style: { "line-color": bad, "target-arrow-color": bad, color: bad } },
        // A permission with no access in the window: the graph edge, long dashes and faded.
        { selector: "edge.unused", style: { "line-style": "dashed", "line-dash-pattern": [10, 6], opacity: 0.55, width: 2 } },
      ],
    });
    if (import.meta.env.DEV) ((window as any).__cyGraphs ??= []).push(cy.current); // for the UI tests only
    cy.current.on("tap", "node", (e) => handlers.current.onNode?.(e.target.data("raw")));
    cy.current.on("tap", "edge", (e) => handlers.current.onEdge?.(e.target.data("raw")));
    cy.current.on("zoom", () => setBar(toBar(cy.current!.zoom())));
    return () => cy.current?.destroy();
  }, []);

  useEffect(() => {
    const c = cy.current!;
    const ids = new Set(props.nodes.map((n) => n.id));
    const elements: ElementDefinition[] = [
      ...props.nodes.map((n) => ({ group: "nodes" as const, data: { id: n.id, label: n.fact ? n.id : n.name || n.id, raw: n,
        color: n.fact ? SEVERITY_COLORS[n.severity ?? ""] ?? FACT_COLOR : TYPE_COLORS[n.type ?? ""] ?? "#64748b" },
        classes: [props.highlight?.includes(n.id) ? "hl" : "", n.fact ? "fact" : ""].join(" ").trim() })),
      ...props.edges.filter((e) => ids.has(e.from) && ids.has(e.to)).map((e, i) => ({ group: "edges" as const,
        data: { id: e.id ?? `${e.from}|${e.relationship}|${e.to}|${i}`, source: e.from, target: e.to,
          label: e.observed ? `${e.relationship} ×${e.count ?? 0}` : e.relationship, width: observedWidth(e.count), raw: e },
        classes: [e.in_trial ? "trial" : "", e.fact ? "fact" : "", e.observed ? "observed" : "",
          e.observed && e.permission === "not_permitted" ? "not-permitted" : "", e.unused ? "unused" : ""].join(" ").trim() })),
    ];
    c.elements().remove();
    c.add(elements);
    c.layout({ ...LAYOUTS[props.layout ?? "cose"], animate: false, fit: false, nodeDimensionsIncludeLabels: true } as any).run();
    fit(c);
    setBar(toBar(c.zoom()));
  }, [props.nodes, props.edges, props.highlight, props.layout]);

  // Zoom around the centre of the view (the buttons and the bar), so the graph does not slide away.
  function zoomTo(level: number) {
    const c = cy.current;
    if (!c) return;
    const z = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, level));
    c.zoom({ level: z, renderedPosition: { x: c.width() / 2, y: c.height() / 2 } });
  }

  return (
    <div className="graph-wrap">
      <div ref={box} className="graph" style={props.height ? { height: props.height } : undefined} />
      <div className="zoom" data-testid="graph-zoom">
        <button type="button" title="Diminuir o zoom" aria-label="Diminuir o zoom" onClick={() => zoomTo((cy.current?.zoom() ?? 1) / 1.4)} data-testid="zoom-out">−</button>
        <input type="range" min={0} max={100} value={bar} aria-label="Nível de zoom" onChange={(e) => zoomTo(fromBar(Number(e.target.value)))} data-testid="zoom-bar" />
        <button type="button" title="Aumentar o zoom" aria-label="Aumentar o zoom" onClick={() => zoomTo((cy.current?.zoom() ?? 1) * 1.4)} data-testid="zoom-in">+</button>
        <button type="button" title="Mostrar o grafo inteiro" onClick={() => cy.current && fit(cy.current)} data-testid="zoom-fit">Ajustar</button>
      </div>
    </div>
  );
}

function ObservedDetails({ edge }: { edge: GEdge }) {
  const ops = Object.entries((edge.operations ?? {}) as Record<string, number>).map(([k, v]) => `${v} ${OPERATION_NAMES[k] ?? k}`).join(", ");
  const permission = edge.permission === "permitted" ? `com permissão (ACCESSES, nível ${edge.level ?? "?"})` : "sem permissão no grafo";
  const rows: [string, unknown][] = [["relação", edge.relationship], ["de", edge.from], ["para", edge.to],
    ["origem", "log (índice data_access), não está no grafo"], ["fontes", ((edge.sources ?? []) as string[]).join(", ")],
    ["acessos", edge.count], ["primeiro", edge.first], ["último", edge.last], ["operações", ops], ["permissão", permission]];
  return (
    <dl className="kv small" data-testid="observed-details">
      {rows.map(([k, v]) => [<dt key={k}>{k}</dt>, <dd key={k + "v"}>{String(v ?? "")}</dd>])}
    </dl>
  );
}

export function EdgeDetails({ edge }: { edge: GEdge | null }) {
  if (!edge) return <p className="muted small">Clique numa aresta para ver a fonte, a vigência, a regra e a proposta.</p>;
  if (edge.observed) return <ObservedDetails edge={edge} />;
  const rows: [string, unknown][] = [["relação", edge.relationship], ["de", edge.from], ["para", edge.to],
    ["fonte", edge.source], ["desde", edge.since], ["até", edge.until ?? "em vigor"], ["regra", edge.rule],
    ["proposta", edge.proposal], ["estado", edge.in_trial ? "em teste" : "definitiva"], ["nível de origem", edge.origin_level],
    ["nível", edge.level], ["uso na janela", edge.unused ? "nenhum acesso observado (permissão sem uso)" : undefined]];
  return (
    <dl className="kv small">
      {rows.filter(([, v]) => v !== undefined && v !== null).map(([k, v]) => [<dt key={k}>{k}</dt>, <dd key={k + "v"}>{String(v)}</dd>])}
    </dl>
  );
}
