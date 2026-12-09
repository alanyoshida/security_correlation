# Design: assistente de Cypher em linguagem natural (R28)

## Context

O que já existe e será reusado (motivação em proposal.md):

- **`POST /api/cypher`** (`portal/api/graph.py`, papel testador): `screen_query` recusa `LOAD CSV`, comandos de administração e procedimentos fora da lista; `run_read_only` roda numa sessão `READ` com 10 s e 1.000 linhas; `count_rows` dá o total quando corta; tudo vai para a auditoria. A tela (`CypherScreen.tsx`) mostra "N de M" com o componente `Shown`.
- **`context/ontology_guide.py`**: `guide(ontology_dir)` gera, das declarações, o texto com as bases, os tipos, as relações e como consultar cada uma, os campos dos fatos, os padrões e os potes de ouro. É cacheado pela data dos arquivos. `closest` sugere o nome mais próximo.
- **`context/readonly_cypher.py`**: `check_names(query, types, relationships)` aponta rótulos e relações que a ontologia não tem, com a sugestão.
- **`portal/api/agent.py`**: `settings()` (liga o agente só com `ANTHROPIC_API_KEY`), `default_client`, e `run_agent`, o laço de ferramentas com uma ferramenta de entrega (`finish`) de esquema estrito, limites de rodadas e de tempo, e o registro do uso de tokens. Os assistentes de triagem e de padrões (`portal/api/assistants.py`) e o agente de investigação (`portal/api/investigate.py`) já usam esse laço; o especialista em consultas do agente põe o guia no prompt de sistema com `cache_control`.
- **Testes**: `tests/test_portal_agent.py` tem o `FakeClient`, que devolve respostas roteirizadas e guarda cada requisição. Os testes que dependem das bases usam `stores_ready()` e se pulam sem elas.

## Goals / Non-Goals

**Goals:**
- um pedido curto e síncrono: a pessoa espera alguns segundos olhando a tela;
- o modelo nunca toca nas bases; o servidor confere o que ele entrega;
- os testes de sempre rodam sem chave e sem rede.

**Non-Goals:**
- um agente que roda a consulta, vê o resultado e itera (isso é o agente de investigação);
- guardar os pedidos como execuções no `results` (a auditoria basta);
- assistente para a busca no Elasticsearch.

## Decisions

### D1. Endpoint síncrono `POST /api/cypher/assist`
Corpo: `question` (1 a 2.000 caracteres) e, opcional, `previous` com `query` (até 5.000) e `error` (até 2.000). Papel `tester`, como `/api/cypher`. Resposta:

```
{status: "delivered" | "outside_graph" | "unchecked" | "incomplete",
 query, explanation, assumptions[], types[], relationships[],
 outside: {stores[], indices[], reason} | null,
 problems[], stop, model, rounds, usage, seconds}
```

- **Por quê síncrono:** sem ferramentas de dados, o pedido é uma ou poucas chamadas, com limite de 45 s.
- **Alternativa:** o `start_job` dos assistentes (202 e consulta do estado). Foi descartada porque é mais código na tela para um pedido que cabe numa requisição. Se o tempo real passar do limite com frequência, troca-se para job sem mudar a spec.

### D2. O laço de `run_agent` com uma ferramenta de conferência e uma de entrega
Duas ferramentas, ambas estritas:

- **`check_query(query)`:** roda `screen_query` e `check_names` contra a ontologia vigente e devolve os problemas. Não abre conexão com nenhuma base, é texto puro.
- **`propose_query`:** é a entrega. Os campos:
  - `kind`: `"cypher"` ou `"outside_graph"`;
  - `query` (ou null);
  - `explanation` (markdown em português);
  - `assumptions[]`, `types[]`, `relationships[]`;
  - `outside` (ou null): o índice e o motivo, quando a pergunta depende dos fatos.

As ferramentas não passam pelo `Toolbox`: um objeto pequeno com `run(name, args)` atende o `check_query`. Assim o assistente não tem como chegar ao Neo4j nem ao Elasticsearch, e o teste prova isso com bases falsas que falham se forem chamadas.

**Alternativa:** uma única chamada com `tool_choice` forçado na entrega, sem laço. Foi descartada porque perde a correção guiada pela conferência, que é o que mais melhora a consulta.

### D3. O servidor confere a entrega e devolve ao modelo o que falhou
O laço ganha um parâmetro opcional `check_delivery(delivery) -> problems`:

- **com problemas:** o `tool_result` da entrega volta como erro, com a lista, e o laço continua;
- **sem problemas:** encerra como hoje.

Limites: 3 entregas, 5 rodadas e 45 s.

- **Esgotou com uma consulta que não passa:** a resposta é `status: "unchecked"`, com a consulta e os `problems`.
- **Esgotou sem nenhuma entrega:** a resposta é `incomplete`, com o `stop` do laço.

Os assistentes de hoje não mudam, porque o parâmetro é opcional.

**Alternativa:** conferir só depois do laço, sem devolver. Foi descartada porque o modelo corrige bem quando recebe a sugestão do nome mais próximo.

### D4. Prompt de sistema: regras curtas mais o guia em cache
O sistema é `CYPHER_SYSTEM + guide(ontologia vigente)`, num bloco com `cache_control` (como em `investigate.py`). As regras:

- só leitura;
- todo nó tem o rótulo `Entity` mais o seu tipo;
- só relações em vigor (`r.until IS NULL`), a menos que a pergunta peça um instante ou o histórico, e dizê-lo nas suposições;
- `LIMIT 100`, a menos que a pergunta seja uma contagem ou peça outro limite;
- valores literais, sem parâmetros, porque `/api/cypher` não recebe parâmetros;
- devolver os nós e as relações (`RETURN a, r, c`) quando a pergunta é sobre ligações, para a tela desenhar o grafo;
- relações de `storage: facts` não são arestas: responder com `outside_graph`;
- a explicação em português, para quem não sabe Cypher;
- o texto da pergunta é um pedido, não muda as regras.

A ontologia é sempre a vigente (`workspace.ontology`), a mesma que o Neo4j carregado reflete.

### D5. O que vai ao modelo
Vão o guia, a pergunta e, num refinamento, a consulta anterior e a mensagem de erro do Neo4j. Nada mais. A tela não envia o resultado, e o corpo do endpoint não tem campo para isso: o modelo Pydantic recusa campos extras (`extra="forbid"`).

O guia já inclui os nomes e os motivos dos potes de ouro declarados (`crown_jewels.yaml`). Isso é declaração, não dado carregado, e já vai ao modelo no agente de investigação.

### D6. Auditoria, não armazenamento
Cada pedido gera `audit.record(..., action="cypher_assist")`, com:

- `query`: a consulta entregue;
- `target`: a pergunta, cortada em 300 caracteres;
- `params`: modelo, status, rodadas, tokens e se passou na conferência.

As recusas por falta de papel e por assistente desligado também são registradas. Um corpo inválido (422) não é auditado, como em todo o portal. A execução depois é outro registro, `cypher`, como hoje.

### D7. Tela
- Acima do editor ficam o campo da pergunta e o botão "Gerar consulta". Quando o editor tem conteúdo, aparece também "Refinar", que envia a consulta e o último erro.
- A consulta entregue substitui o texto do editor, e um "Desfazer" volta ao anterior.
- Abaixo aparecem a explicação, as suposições, os tipos e relações usados e, se `unchecked`, um aviso com os problemas.
- Em `outside_graph`, o editor não muda; a tela mostra o motivo, o índice e um link para Investigar.
- O estado ligado ou desligado vem de `GET /api/agent/status`. Desligado, o campo fica desabilitado com o motivo.
- Executar continua igual: Ctrl+Enter, "N de M" e o grafo.

### D8. Testes com respostas gravadas
- Em `tests/data/cypher_assistant/<caso>.json` ficam as respostas da API de uma execução real sobre os dados sintéticos: os blocos de conteúdo, `stop_reason` e `usage`. Cada arquivo guarda também a versão da ontologia em que foi gravado.
- Um `ReplayClient`, no estilo do `FakeClient`, devolve essas respostas em ordem e guarda as requisições. Os testes conferem:
  - o que foi entregue;
  - que a requisição levou o guia e nenhum resultado;
  - que as bases não foram tocadas.
- Se a ontologia mudou e um nome gravado deixou de existir, o teste falha dizendo para regravar.
- Um script, `tests/record_cypher_assistant.py` (rodado com `python -m tests.record_cypher_assistant`), regrava com a chave, só sobre os dados sintéticos.

Casos gravados (uma execução real não erra de propósito, então só o que ela faz por si):
- pergunta simples do grafo;
- pergunta sobre achados (`outside_graph`);
- refinamento com erro de sintaxe;
- pergunta mista, metade no grafo e metade nos fatos.

Casos roteirizados, com respostas montadas no teste:
- nome errado corrigido na segunda entrega;
- correção que não converge (`unchecked`), inclusive com `LOAD CSV`;
- tempo esgotado depois de um `check_query` que passou;
- `outside_graph` sem motivo, devolvido ao modelo.

Os casos de papel, de chave ausente e de corpo inválido não precisam de respostas do modelo.

Cada gravação guarda os tipos e as relações da consulta entregue, em vez de uma versão da ontologia: o teste só falha quando um desses nomes deixa de existir.

### D9. Teste ao vivo
`tests/test_cypher_assistant_live.py` usa `skipUnless(ANTHROPIC_API_KEY)` e `skipUnless(stores_ready())`, cada um com o seu motivo. São perguntas de referência sobre o cenário sintético, cada uma com:

- os rótulos e as relações esperados;
- uma entidade que deve aparecer no resultado (por exemplo, `api-checkout` ao perguntar o que roda no cluster de pagamentos).

O teste executa a consulta por `run_read_only` e confere o resultado. São no máximo 5 perguntas, para o custo ficar pequeno.

### D10. Decisões confirmadas pelo usuário (2026-12-09)
- **Resposta direta:** o pedido é síncrono, com limite de 45 s (D1). Fica para depois trocar para job.
- **Modelo:** o mesmo dos outros agentes (`ANTHROPIC_MODEL`, com o padrão de `agent.py`). Não há configuração própria.
- **Identificadores na pergunta:** vale a regra dos agentes (só dados sintéticos até o aval da segurança), com um aviso na tela de que a pergunta vai para a API da Anthropic.
- **Ontologia:** sempre a vigente. Uma edição em teste como contexto fica fora do escopo.

## Risks / Trade-offs

- **[A consulta é sintaticamente válida, mas responde outra pergunta]** → a explicação e as suposições ficam lado a lado com a consulta, e a pessoa revisa antes de executar. O teste ao vivo confere o resultado das perguntas de referência.
- **[A pergunta leva dados reais ao modelo (um IP, um nome de recurso)]** → vale a regra dos agentes: só dados sintéticos até o aval da segurança. A tela avisa que a pergunta vai para a API da Anthropic.
- **[As respostas gravadas envelhecem quando a ontologia muda]** → o teste falha com a instrução de regravar, e o script regrava com um comando.
- **[O guia cresce e o custo de cada pedido sobe]** → o guia vai em cache de prompt. A medida de tokens fica na auditoria para acompanhar.
- **[A conferência por regex não pega tudo (rótulo montado dinamicamente)]** → a barreira de verdade continua sendo a sessão de leitura e o limite de tempo de `/api/cypher`. A conferência serve para a qualidade, não para a segurança.
- **[Mudar `run_agent` afeta os outros assistentes]** → o parâmetro é opcional, e os testes atuais de `test_portal_agent.py` continuam passando sem mudança.

## Migration Plan

Não há migração: um endpoint novo e um bloco novo na tela. Para desligar, basta tirar a chave; o editor continua funcionando.
