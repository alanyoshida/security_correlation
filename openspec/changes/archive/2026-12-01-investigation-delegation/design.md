# Design

## Context

- **O agente de investigação** (`portal/api/investigate.py`) roda `agent.run_agent` com as ferramentas do `Toolbox`, mais `ask_user` (pausa) e `answer` (entrega). Ele guarda os valores devolvidos pelas ferramentas em `seen`, que serve para conferir as citações e para o `show_graph`. As respostas de `show_graph`, `ask_user` e `answer` ficam fora de `seen` (`UNSEEN`).
- **A triagem e o assistente de padrões** (`portal/api/assistants.py`) rodam o mesmo laço, cada um dentro do próprio endpoint, com a conferência e o registro em `state.results`.
- **Os limites** do laço são 15 rodadas e 180 s por execução (`agent.MAX_ROUNDS`, `agent.MAX_SECONDS`).

## Goals / Non-Goals

**Goals:**
- Reaproveitar a triagem e o assistente de padrões exatamente como os endpoints os rodam, com a mesma conferência e o mesmo registro.
- Um especialista novo em consultas, pequeno: o mesmo laço, com as ferramentas de consulta.
- Delegação rastreável: o que cada especialista fez aparece na resposta.

**Non-Goals:**
- Especialistas em paralelo. Uma delegação roda de cada vez, na ordem em que o modelo pede.
- Mais de um nível de delegação.

## Decisions

### D1. Os especialistas como funções, chamadas pelos endpoints e pelas delegações
O corpo de `run_triage` e de `run_pattern` sai do endpoint para `triage_work(...)` e `pattern_work(...)`, que recebem o `Toolbox`, o cliente, o modelo e os limites, e devolvem o resultado já conferido e guardado. Os endpoints passam a chamar essas funções, sem mudar o comportamento.

**Alternativa descartada:** chamar os endpoints por HTTP de dentro do agente. Exigiria um token e duplicaria a auditoria.

### D2. As ferramentas de delegação
São ferramentas do agente de investigação, fora do `Toolbox` e do servidor MCP, executadas por `investigate.py`:

| Ferramenta | Entrada | O que faz |
|---|---|---|
| `delegate_triage` | `type`, `value`, `network`, `scope` e `description` | O horário é o da sessão. Escolhe o padrão de triagem pelo tipo (como o endpoint) e roda `triage_work`. |
| `delegate_pattern` | `request`, mais `type`, `value`, `network` e `scope` (opcionais) do alerta de exemplo | Roda `pattern_work`. |
| `delegate_query` | `question` | Roda o especialista em consultas (D3). |

Cada uma devolve ao agente:
- um resumo estruturado: o relatório conferido da triagem, o rascunho com `server_check` e `run` no caso do padrão, o resultado das consultas;
- o estado (`complete` ou `incomplete`) e o motivo;
- o tempo e os tokens.

O registro completo, com as chamadas de ferramenta do especialista, vai para a mensagem, em `delegations`.

### D3. O especialista em consultas
- **O laço:** `run_agent` com as ferramentas `describe_ontology`, `run_cypher`, `search_facts_query`, `list_patterns` e `resolve_observable`, e com a entrega `query_result`, que tem esquema estrito: `summary` (markdown), `queries` (uma lista de `{tool, query}` das consultas que respondem) e `notes` (o que ficou de fora e por quê).
- **O prompt:** mandar ler a ontologia antes de escrever consultas, devolver os nós e as arestas no Cypher, corrigir uma consulta que dá erro, dizer os totais quando o resultado é cortado e nunca escrever.
- **O que o servidor acrescenta:** as consultas rodadas, com os totais, tiradas das chamadas como no agente principal (`queries_of`), e não do que o modelo afirma.

### D4. Os IDs vistos e o que não conta
- **O que conta:** o especialista recebe o mesmo `seen` da sessão, com o mesmo invólucro que soma as respostas das ferramentas. O que ele encontra pelas ferramentas passa a contar para o agente principal.
- **O que não conta:** as respostas das ferramentas de delegação ficam em `UNSEEN`. O relatório e o texto do especialista foram escritos por um modelo, então nunca servem de evidência.

### D5. Orçamento
- **A mensagem:** `INVESTIGATION_MAX_SECONDS = 360`, passado a `run_agent` do agente principal.
- **Cada delegação:** `max_rounds = 10` e `max_seconds = min(150, o tempo que resta à mensagem)`. Uma delegação começada com menos de 20 s de sobra é recusada com o motivo, e o agente responde com o que tem.
- **A sessão:** o uso de tokens dos especialistas soma ao da mensagem, e por isso ao teto da sessão. O laço principal não vê esse uso, então `investigate.py` soma o de cada delegação ao da mensagem.

### D6. Rascunho de padrão pela conversa
`pattern_work` guarda a execução como `pattern_draft`, como o endpoint. A resposta de `delegate_pattern` traz `run` e `ready_for_editor`. Na tela, a delegação mostra "Abrir no editor", que usa o mesmo caminho da tela Triagem (`handOff("draft", ...)`, com `drafted_by`).

### D7. Tela
A resposta ganha a seção "Delegações". Cada uma aparece num bloco recolhível com:
- o especialista, o pedido, o estado, o tempo e os tokens;
- o resultado resumido: o contexto e as hipóteses da triagem, o rascunho com a conferência, ou o resumo da consulta;
- as consultas com "N de M";
- as chamadas de ferramenta.

## Risks / Trade-offs

- **[Custo e tempo maiores]** → O orçamento total por mensagem (D5), o teto da sessão e o uso mostrado por delegação. O prompt manda delegar só quando a tarefa pede o especialista.
- **[O especialista e o agente fazem o mesmo trabalho duas vezes]** → O prompt diz quando delegar: a triagem de um alerta, a criação de um padrão, uma consulta que não sai em duas tentativas.
- **[O texto de um especialista usado como fato]** → D4: só as respostas das ferramentas contam.

## Migration Plan

Nada a migrar. Os endpoints de triagem e de padrões mantêm o contrato (D1), e os testes atuais deles conferem isso.
