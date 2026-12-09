// What each screen is for and the concepts it uses, shown above the screen. The purpose is always
// visible; the concepts open on demand, so the screen keeps its space for the work.
import { useState } from "react";

type Concept = { term: string; text: string };
type Intro = { purpose: string; concepts: Concept[] };

const CONCEPTS = {
  entity: { term: "Entidade", text: "Uma coisa do ambiente com identidade própria, que aparece como nó no grafo: um workload, uma conta, uma role, uma imagem, um IP dentro de uma rede. Cada uma tem um tipo declarado na ontologia." },
  edge: { term: "Relação (aresta)", text: "Uma ligação entre duas entidades, como USES_IDENTITY ou LOCATED_IN. Toda aresta diz de qual fonte veio e quando valia (since e until): o mesmo IP pode ser de um recurso às 03:00 e de outro às 10:00." },
  facts: { term: "Fatos", text: "O que se observou sobre as entidades: achados de vulnerabilidade, riscos, incidentes e fluxos de rede. Ficam no Elasticsearch, não no grafo, e apontam para a entidade a que se referem." },
  ontology: { term: "Ontologia", text: "O vocabulário do grafo, escrito na linguagem COGL: os tipos de entidade, as relações permitidas entre eles e os padrões de investigação. Muda só por proposta aprovada." },
  pattern: { term: "Padrão de investigação", text: "Uma receita de perguntas: de que tipo de entidade começar e que saltos dar no grafo, cada um com a pergunta que responde, além dos fatos a buscar. Os padrões T… seguem técnicas do MITRE ATT&CK; os TRIAGEM-… servem quando o tipo de ataque ainda não é conhecido." },
  hop: { term: "Salto", text: "Um passo do padrão: sair das entidades de um passo anterior por uma relação e chegar a outras. O salto responde a uma pergunta, como \"qual identidade este recurso usa?\"." },
  observable: { term: "Observável", text: "O valor que veio no alerta: um IP, o nome de um recurso, uma chave de acesso, o digest de uma imagem. O portal o resolve para a entidade certa naquele horário; se houver mais de uma, pede a rede ou o escopo." },
  proposal: { term: "Proposta", text: "Uma mudança sugerida na ontologia ou num adaptador: um campo novo mapeado, uma relação nova, uma edição feita no Editor. Fica pendente até um aprovador decidir. Antes disso, pode ser posta em teste." },
  trial: { term: "Em teste", text: "Os dados que uma proposta criaria são gravados marcados como em teste. Só aparecem quando alguém escolhe a proposta numa tela; sem escolher, nada muda para ninguém. Descartar o teste apaga esses dados." },
  case: { term: "Caso", text: "Uma investigação salva com o resultado esperado: o observável, o horário, o padrão e os IDs que cada salto e cada grupo de fatos deve trazer. Serve de teste da ontologia: rodar o caso com e sem uma proposta mostra o que ela muda." },
  triage: { term: "Triagem", text: "A primeira olhada num alerta quando ainda não se sabe o tipo de ataque. Usa o padrão de triagem do tipo do observável e termina com hipóteses de técnica, cada uma com a evidência e o próximo padrão a rodar." },
  agent: { term: "Agente", text: "Um modelo de linguagem (Claude) que usa as mesmas ferramentas somente leitura do portal. O portal confere o que ele cita: um ID que nenhuma ferramenta devolveu aparece como \"não comprovado\". As respostas das ferramentas vão para a API da Anthropic." },
  crownJewel: { term: "Pote de ouro", text: "O que a organização mais precisa proteger, como o banco de dados de cartões. É declarado em crown_jewels.yaml, com o motivo e o impacto, e muda por proposta." },
  attackPath: { term: "Caminho de ataque", text: "Uma cadeia da internet até um pote de ouro: a exposição, o recurso exposto, a identidade dele e o que ela alcança, com um salto lateral opcional. É explorável quando há achado crítico ou com exploit público no caminho; sem isso, é só potencial." },
  priority: { term: "Prioridade", text: "Uma nota de 0 a 100 que multiplica exposição, explorabilidade, impacto, nível de acesso e salto lateral. Ordena os caminhos; não é uma medida de risco." },
  defects: { term: "Defeitos do grafo", text: "Nós e arestas que não seguem a ontologia, como uma aresta entre tipos que a relação não permite. São calculados em segundo plano depois de cada mudança dos dados." },
  discovery: { term: "Descoberta", text: "Um processo que perfila as fontes de dados e sugere propostas: campos que identificam entidades e relações que os dados mostram. Roda sozinho depois de cada carga e nunca aprova nada." },
  cypher: { term: "Cypher", text: "A linguagem de consulta do Neo4j. Aqui só roda consulta de leitura; uma escrita é recusada." },
  plan: { term: "Plano do agente", text: "Antes de consultar, o agente declara os tipos e as relações da pergunta e onde cada um vive (grafo ou fatos). O portal confere o plano contra a ontologia e recusa nomes que não existem, com a sugestão do certo." },
} satisfies Record<string, Concept>;

export const INTROS: Record<string, Intro> = {
  graph: {
    purpose: "Explorar o grafo a partir de uma entidade: busque pelo ID ou pelo nome e clique nos vizinhos para expandir. Bom para ver com os próprios olhos como as coisas se ligam.",
    concepts: [CONCEPTS.entity, CONCEPTS.edge, CONCEPTS.trial],
  },
  traversal: {
    purpose: "Rodar um padrão de investigação a partir do observável de um alerta, num horário, e ver salto a salto o que o grafo responde e quais fatos existem. Uma investigação útil pode ser salva como caso.",
    concepts: [CONCEPTS.pattern, CONCEPTS.hop, CONCEPTS.observable, CONCEPTS.facts, CONCEPTS.case],
  },
  cypher: {
    purpose: "Fazer perguntas livres ao grafo quando nenhum padrão serve, com o resultado em tabela e em grafo. Quem não sabe Cypher pode escrever a pergunta em português e revisar a consulta que o assistente escreve antes de executá-la.",
    concepts: [CONCEPTS.cypher, CONCEPTS.entity, CONCEPTS.edge],
  },
  ontology: {
    purpose: "Ver a ontologia em vigor: os tipos, as relações, os padrões de investigação e o histórico de versões, e conferir se o grafo carregado segue essas regras.",
    concepts: [CONCEPTS.ontology, CONCEPTS.pattern, CONCEPTS.defects],
  },
  editor: {
    purpose: "Editar a ontologia, os padrões e os potes de ouro na linguagem COGL, com sugestões e erros enquanto você digita. Salvar não muda nada em vigor: cria uma proposta de edição.",
    concepts: [CONCEPTS.ontology, CONCEPTS.pattern, CONCEPTS.proposal, CONCEPTS.trial],
  },
  proposals: {
    purpose: "Revisar as mudanças sugeridas para a ontologia: ler a evidência, pôr em teste, registrar um julgamento e, para quem aprova, aprovar ou rejeitar.",
    concepts: [CONCEPTS.proposal, CONCEPTS.trial, CONCEPTS.discovery, CONCEPTS.case],
  },
  cases: {
    purpose: "Rodar as investigações salvas e ver se ainda trazem o resultado esperado, sem e com uma proposta lado a lado. É assim que se mede o efeito de uma proposta antes de aprová-la.",
    concepts: [CONCEPTS.case, CONCEPTS.proposal, CONCEPTS.trial],
  },
  agent: {
    purpose: "Fazer a pergunta de um caso a um agente de IA, sem e com uma proposta, e comparar as respostas e as ferramentas que ele chamou.",
    concepts: [CONCEPTS.agent, CONCEPTS.case, CONCEPTS.proposal],
  },
  triage: {
    purpose: "Pedir a um agente a primeira análise de um alerta cujo tipo de ataque ainda não se conhece, e rascunhar um padrão novo quando falta um.",
    concepts: [CONCEPTS.triage, CONCEPTS.observable, CONCEPTS.pattern, CONCEPTS.agent, CONCEPTS.attackPath],
  },
  "attack-paths": {
    purpose: "Ver por onde alguém na internet chegaria ao que a organização mais precisa proteger, em ordem de prioridade, e por que cada caminho é explorável.",
    concepts: [CONCEPTS.crownJewel, CONCEPTS.attackPath, CONCEPTS.priority],
  },
  investigate: {
    purpose: "Conversar com o agente de investigação: perguntar qualquer coisa sobre os dados e receber uma resposta com a evidência conferida e o grafo do que ele encontrou.",
    concepts: [CONCEPTS.agent, CONCEPTS.plan, CONCEPTS.entity, CONCEPTS.facts],
  },
};

export function PageIntro({ screen }: { screen: string }) {
  const intro = INTROS[screen];
  const [open, setOpen] = useState(false);
  if (!intro) return null;
  return (
    <section className="intro" data-testid="page-intro">
      <p>{intro.purpose}</p>
      <details open={open} onToggle={(e) => setOpen((e.target as HTMLDetailsElement).open)}>
        <summary>Conceitos desta tela</summary>
        <dl>
          {intro.concepts.map((c) => (
            <div key={c.term}><dt>{c.term}</dt><dd>{c.text}</dd></div>
          ))}
        </dl>
      </details>
    </section>
  );
}
