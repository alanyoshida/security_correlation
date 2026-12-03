// Ontologia: types and hierarchy, relationships, patterns, version history and the defects of the graph.
import { Shown } from "../components/Shown";
import { useEffect, useState } from "react";
import { api, errorText } from "../api";
import { Failure } from "../components/TrialPicker";
import { ComputedNote } from "../components/Computed";

type T = { name: string; parent: string | null; abstract: boolean; mixin: boolean; storage: string | null; description: string | null; children: string[]; attributes: Record<string, any> };

function Tree({ name, types, depth = 0 }: { name: string; types: Map<string, T>; depth?: number }) {
  const t = types.get(name)!;
  return (
    <div style={{ marginLeft: depth * 14 }}>
      <span><strong>{t.name}</strong>{t.abstract && <span className="badge small"> abstrato</span>}{" "}
        <span className="muted small">{t.storage} {t.description ? `· ${t.description}` : ""}</span></span>
      {t.children.map((c) => <Tree key={c} name={c} types={types} depth={depth + 1} />)}
    </div>
  );
}

export function OntologyScreen() {
  const [o, setO] = useState<any>(null);
  const [history, setHistory] = useState<any>(null);
  const [defects, setDefects] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const loadDefects = () => api("/api/ontology/defects").then(setDefects).catch((e) => setError(errorText(e)));
  useEffect(() => {
    Promise.all([api("/api/ontology"), api("/api/ontology/history"), api("/api/ontology/defects")])
      .then(([a, b, c]) => { setO(a); setHistory(b); setDefects(c); }).catch((e) => setError(errorText(e)));
  }, []);
  // While the defects are first being computed (or recomputed), ask again every few seconds.
  useEffect(() => {
    if (!defects?.computed?.running) return;
    const t = window.setTimeout(() => void loadDefects(), 3000);
    return () => window.clearTimeout(t);
  }, [defects]);
  if (error) return <Failure error={error} />;
  if (!o) return <p className="muted">Carregando a ontologia…</p>;
  const types = new Map<string, T>(o.types.map((t: T) => [t.name, t]));
  return (
    <>
      <div className="cols2">
        <section className="panel"><h2>Tipos · versão {o.version}</h2>{o.roots.map((r: string) => <Tree key={r} name={r} types={types} />)}</section>
        <section className="panel">
          <h2>Histórico de versões</h2>
          <div className="table-wrap" data-testid="history"><table><thead><tr><th>Versão</th><th>Proposta</th><th>Aprovado por</th><th>Quando</th><th>Commit</th></tr></thead><tbody>
            {history.versions.length === 0 && <tr><td colSpan={5} className="muted">Nenhuma versão aprovada pelo portal ainda.</td></tr>}
            {history.versions.map((v: any) => <tr key={v.version + v.proposal}><td>{v.version}</td><td>{v.proposal}<div className="small muted">{v.summary}</div></td><td>{v.approved_by}</td><td className="small">{v.at}</td><td><code>{v.commit?.slice(0, 10)}</code></td></tr>)}
          </tbody></table></div>
          <h2>Defeitos do grafo</h2>
          <ComputedNote status={defects.computed} onDone={() => void loadDefects()} />
          {!defects.computed.pending && <p className="small">{defects.nodes} nós e {defects.edges} arestas conferidos: {defects.defects.length === 0 ? <span className="badge good">nenhum defeito</span> : Object.entries(defects.summary).map(([k, n]) => <span key={k} className="badge bad">{k}: {String(n)} </span>)}</p>}
          {defects.defects.length > 50 && <p><Shown shown={50} total={defects.defects.length} noun="defeitos" hint="a contagem por classe acima é completa" /></p>}
          {defects.defects.slice(0, 50).map((d: any, i: number) => <div key={i} className="small"><code>{d.class}</code> {d.element}: {d.message}</div>)}
        </section>
      </div>
      <section className="panel"><h2>Relações</h2>
        <div className="table-wrap"><table><thead><tr><th>Nome</th><th>De</th><th>Para</th><th>Onde</th><th>Descrição</th></tr></thead><tbody>
          {o.relationships.map((r: any) => <tr key={r.name}><td><code>{r.name}</code>{r.proposal && <div className="small muted">{r.proposal}</div>}</td><td>{r.from.join(", ")}</td><td>{r.to.join(", ")}</td><td>{r.storage}</td><td className="small">{r.description}</td></tr>)}
        </tbody></table></div>
      </section>
      <section className="panel"><h2>Padrões de investigação</h2>
        {o.patterns.map((p: any) => (
          <details key={p.technique}><summary><strong>{p.technique}</strong> · {p.name} <span className="muted small">{p.scenario}</span></summary>
            <ol className="small">{p.hops.map((h: any) => <li key={h.id}><code>{h.id}</code>: {h.from} —{h.relationship}→ {h.to} <span className="muted">{h.question}</span></li>)}</ol>
          </details>))}
      </section>
    </>
  );
}
