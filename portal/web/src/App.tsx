import type React from "react";
import { lazy, Suspense, useEffect, useState } from "react";
import { currentUser, has, personOf, users, type Person, type Role } from "./auth";
import { GraphScreen } from "./screens/GraphScreen";
import { TraversalScreen } from "./screens/TraversalScreen";
import { CypherScreen } from "./screens/CypherScreen";
import { OntologyScreen } from "./screens/OntologyScreen";
import { ProposalsScreen } from "./screens/ProposalsScreen";
import { CasesScreen } from "./screens/CasesScreen";
import { AgentScreen } from "./screens/AgentScreen";
import { TriageScreen } from "./screens/TriageScreen";
import { AttackPathsScreen } from "./screens/AttackPathsScreen";
import { InvestigateScreen } from "./screens/InvestigateScreen";
import { Session } from "./session";
import { PageIntro } from "./components/PageIntro";

// Monaco is large: the editor loads only when its screen opens.
const EditorScreen = lazy(() => import("./screens/EditorScreen").then((m) => ({ default: m.EditorScreen })));

type Screen = { id: string; title: string; role: Role; render: () => React.ReactElement };

const SCREENS: Screen[] = [
  { id: "graph", title: "Grafo", role: "reader", render: () => <GraphScreen /> },
  { id: "traversal", title: "Travessia", role: "reader", render: () => <TraversalScreen /> },
  { id: "cypher", title: "Cypher", role: "tester", render: () => <CypherScreen /> },
  { id: "ontology", title: "Ontologia", role: "reader", render: () => <OntologyScreen /> },
  { id: "editor", title: "Editor", role: "reader", render: () => <Suspense fallback={<p className="muted">Carregando o editor…</p>}><EditorScreen /></Suspense> },
  { id: "proposals", title: "Propostas", role: "reader", render: () => <ProposalsScreen /> },
  { id: "cases", title: "Casos", role: "reader", render: () => <CasesScreen /> },
  { id: "agent", title: "Agente", role: "tester", render: () => <AgentScreen /> },
  { id: "triage", title: "Triagem", role: "reader", render: () => <TriageScreen /> },
  { id: "attack-paths", title: "Caminhos de ataque", role: "reader", render: () => <AttackPathsScreen /> },
  { id: "investigate", title: "Investigar", role: "reader", render: () => <InvestigateScreen /> },
];

function useHash() {
  const [hash, setHash] = useState(window.location.hash.slice(1));
  useEffect(() => {
    const on = () => setHash(window.location.hash.slice(1));
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  return hash;
}

const ROLE_NAMES: Record<Role, string> = { reader: "leitor", tester: "testador", approver: "aprovador" };

export function App() {
  const [person, setPerson] = useState<Person | null>(null);
  const [failure, setFailure] = useState<string | null>(null);
  const hash = useHash();

  useEffect(() => {
    currentUser()
      .then((user) => (user ? setPerson(personOf(user)) : users.signinRedirect()))
      .catch((e: Error) => setFailure(e.message));
  }, []);

  if (failure) return <main><div className="error">Falha no login: {failure}</div><button onClick={() => users.signinRedirect()}>Entrar de novo</button></main>;
  if (!person) return <main className="muted">Entrando…</main>;

  const visible = SCREENS.filter((s) => has(person, s.role));
  const screen = visible.find((s) => s.id === hash) ?? visible[0];
  return (
    <Session.Provider value={person}>
      <header className="top">
        <h1>Portal da ontologia</h1>
        <nav>
          {visible.map((s) => (
            <a key={s.id} href={`#${s.id}`} className={s === screen ? "on" : ""}>{s.title}</a>
          ))}
        </nav>
        <div className="who" data-testid="who">
          <span>{person.name}</span>
          {person.roles.length ? person.roles.map((r) => <span key={r} className="badge accent">{ROLE_NAMES[r]}</span>) : <span className="badge bad">sem papel</span>}
          <button onClick={() => users.signoutRedirect()}>Sair</button>
        </div>
      </header>
      <main>{person.role
        ? <><PageIntro key={screen.id} screen={screen.id} />{screen.render()}</>
        : <div className="error">Sua conta não tem nenhum papel do portal.</div>}</main>
    </Session.Provider>
  );
}
