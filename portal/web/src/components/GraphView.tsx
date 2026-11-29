// Graph component shared by the neighbourhood, the traversal and the Cypher result (design P9).
// Final edges are solid; edges under trial are dashed and coloured; highlighted nodes are the current hop.
import cytoscape, { type Core, type ElementDefinition } from "cytoscape";
import { useEffect, useRef } from "react";

export type GNode = { id: string; type?: string | null; name?: string | null; props?: Record<string, unknown> };
export type GEdge = { id?: string; from: string; to: string; relationship: string; in_trial?: boolean; [k: string]: unknown };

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

  useEffect(() => {
    const fg = css("--fg"), muted = css("--muted"), trial = css("--trial"), accent = css("--accent");
    cy.current = cytoscape({
      container: box.current!,
      wheelSensitivity: 0.3,
      maxZoom: 1.6,
      minZoom: 0.2,
      style: [
        { selector: "node", style: { label: "data(label)", "font-size": 10, color: fg, "text-valign": "bottom",
          "text-margin-y": 4, "background-color": "data(color)", width: 22, height: 22, "text-wrap": "ellipsis",
          "text-max-width": "140px" } },
        { selector: "node.hl", style: { "border-width": 4, "border-color": accent, width: 30, height: 30 } },
        { selector: "edge", style: { width: 1.5, "line-color": muted, "target-arrow-color": muted,
          "target-arrow-shape": "triangle", "curve-style": "bezier", label: "data(label)", "font-size": 8,
          color: muted, "text-rotation": "autorotate" } },
        { selector: "edge.trial", style: { "line-style": "dashed", "line-color": trial, "target-arrow-color": trial,
          color: trial, width: 2.5 } },
      ],
    });
    cy.current.on("tap", "node", (e) => handlers.current.onNode?.(e.target.data("raw")));
    cy.current.on("tap", "edge", (e) => handlers.current.onEdge?.(e.target.data("raw")));
    return () => cy.current?.destroy();
  }, []);

  useEffect(() => {
    const c = cy.current!;
    const ids = new Set(props.nodes.map((n) => n.id));
    const elements: ElementDefinition[] = [
      ...props.nodes.map((n) => ({ group: "nodes" as const, data: { id: n.id, label: n.name || n.id, raw: n,
        color: TYPE_COLORS[n.type ?? ""] ?? "#64748b" }, classes: props.highlight?.includes(n.id) ? "hl" : "" })),
      ...props.edges.filter((e) => ids.has(e.from) && ids.has(e.to)).map((e, i) => ({ group: "edges" as const,
        data: { id: e.id ?? `${e.from}|${e.relationship}|${e.to}|${i}`, source: e.from, target: e.to,
          label: e.relationship, raw: e }, classes: e.in_trial ? "trial" : "" })),
    ];
    c.elements().remove();
    c.add(elements);
    c.layout({ name: props.layout ?? "cose", animate: false, padding: 20, nodeDimensionsIncludeLabels: true } as any).run();
  }, [props.nodes, props.edges, props.highlight, props.layout]);

  return <div ref={box} className="graph" style={props.height ? { height: props.height } : undefined} />;
}

export function EdgeDetails({ edge }: { edge: GEdge | null }) {
  if (!edge) return <p className="muted small">Clique numa aresta para ver a fonte, a vigência, a regra e a proposta.</p>;
  const rows: [string, unknown][] = [["relação", edge.relationship], ["de", edge.from], ["para", edge.to],
    ["fonte", edge.source], ["desde", edge.since], ["até", edge.until ?? "em vigor"], ["regra", edge.rule],
    ["proposta", edge.proposal], ["estado", edge.in_trial ? "em teste" : "definitiva"], ["nível de origem", edge.origin_level]];
  return (
    <dl className="kv small">
      {rows.filter(([, v]) => v !== undefined && v !== null).map(([k, v]) => [<dt key={k}>{k}</dt>, <dd key={k + "v"}>{String(v)}</dd>])}
    </dl>
  );
}
