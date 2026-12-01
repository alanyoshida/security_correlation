# Design

## Context

O que já existe e serve de base:

- **O agente de teste** (`portal/api/agent.py`). O laço `run_agent` chama a API Messages com ferramentas `strict` e tem limites de 15 rodadas, 3 minutos e esforço `medium`. A transcrição é guardada em `state.results` com `kind: "agent"`. O trabalho roda como tarefa em segundo plano (`start_job`), e o cliente de teste `FakeClient` (em `tests/test_portal_agent.py`) reproduz respostas roteirizadas.
- **As ferramentas** (`context/toolbox.py`). `TOOL_SPECS` descreve quatro ferramentas, e `Toolbox.run(name, args)` as executa, sempre somente leitura, com os limites de `LIMITS`. A proposta e a pasta da ontologia são fixadas na criação. O servidor MCP (`incident/`) expõe exatamente essas quatro, e um teste confere a lista.
- **As propostas de edição** (`discovery/edit.py`). `create_edit` aceita `patterns/<ID>.yaml` (novo ou existente), valida a pasta editada com `cogl.checks.validate_folder`, roda o lint e calcula os defeitos do grafo. O resultado é uma proposta `edt-` pendente, com a versão de partida e o autor. Teste, casos, bloqueio por caso falhando e aprovação já funcionam para ela.
- **O editor** (`EditorScreen.tsx` e `POST /api/edits`). O autor sai do token, e salvar exige o papel testador.
- **Os padrões de triagem.** `TRIAGEM-IP` é o único hoje. O ID segue `cogl.checks.PATTERN_ID`.

## Goals / Non-Goals

**Goals:**
- Um único laço de agente para os três usos, com os mesmos limites, a mesma transcrição e a mesma auditoria.
- Saídas estruturadas e conferidas pelo servidor: os IDs citados, a conferência do rascunho e as lacunas de dados. O que o modelo afirma nunca é a fonte final.
- Nenhum caminho novo de escrita: o rascunho vira proposta pelo `POST /api/edits` que já existe.

**Non-Goals:**
- Expor `describe_ontology` e `check_pattern` no servidor MCP.
- Conversa de várias mensagens com o agente: cada execução é um pedido e uma entrega.
- Gerar padrões de triagem para outros tipos de observável. Isso pode ser feito com o próprio assistente depois.

## Decisions

### D1. O rascunho usa a proposta de edição, não um tipo `pat-`
A espécie `edit` já aceita um padrão novo, valida, guarda a versão de partida, recusa a aprovação quando essa versão está desatualizada e passa pelo bloqueio por caso falhando.

- **Alternativa descartada:** criar um tipo `pat-` com ciclo próprio. Isso duplicaria a validação, o teste e a aprovação, e criaria um segundo jeito de mudar um padrão.
- **O que muda:** só a evidência, que ganha `drafted_by`.

### D2. O agente nunca grava; a origem é conferida pelo servidor
O rascunho fica guardado nos resultados (`kind: "pattern_draft"`). O `POST /api/edits` recebe só `drafted_by: <id da execução>`.

O servidor busca a execução e copia para a evidência o modelo, o ID e as lacunas. Um ID que não existe, ou que não é de `pattern_draft`, é recusado com 422. Assim o cliente não consegue forjar a origem, e o autor continua sendo quem salvou.

### D3. A entrega é uma ferramenta final com esquema estrito
A triagem termina com `report_triage` e o assistente com `submit_pattern`, as duas com `strict: true` e esquema JSON fechado.

- **Fim do laço:** quando o modelo chama a ferramenta final, o laço para e guarda a entrada dela como entrega.
- **Sem entrega:** se o modelo termina com `end_turn` sem chamar a ferramenta, a execução fica `incomplete`, e o texto livre é guardado.
- **Alternativa descartada:** pedir markdown com seções e fazer o parse. É frágil e não dá para conferir.

Esquemas:

- `report_triage`:
  ```
  {context: string,
   hypotheses: [{technique, label, confidence: low|medium|high, evidence_ids: [string], next_pattern: string|null, reasoning}],
   gaps: [{kind: data|model, description, hop: string|null}]}
  ```
- `submit_pattern`:
  ```
  {technique, yaml, rationale, gaps: [...]}
  ```

### D4. Laço genérico
`run_agent(question, toolbox, client, *, system, tools, finish=None, ...)`:

- devolve o mesmo dicionário de hoje, mais `delivery` (a entrada da ferramenta final, ou `None`);
- o agente de caso chama com `SYSTEM` e as três ferramentas, sem `finish`, e se comporta como hoje;
- uma ferramenta que não está na lista da execução continua sendo recusada como `unknown tool`.

### D5. Conferência de IDs
O servidor percorre o JSON de cada resposta de ferramenta da execução e junta todos os valores de `id`, `address`, `traversal_id` e os IDs dos fatos (`context.id`). Cada `evidence_ids` de cada hipótese é comparado com esse conjunto.

- **No relatório:** cada hipótese ganha `unverified_ids`, e a execução ganha `unverified_count`.
- **Hipótese sem nenhum ID conferido:** recebe `no_evidence: true`.
- **Alternativa descartada:** pedir ao modelo para se conferir. Não é verificável.

### D6. `next_pattern` validado
Depois da entrega, o servidor confere cada `next_pattern` contra `list_patterns`. Um padrão inexistente vira `null` com `next_pattern_missing: <valor>`. A tela mostra o botão "Rodar na travessia" só para padrões que existem, e "Pedir padrão" para os outros.

### D7. Padrão de triagem por tipo
O padrão de triagem é escolhido no servidor: o padrão cujo ID começa com `TRIAGEM-` e cujo `start_type` é o tipo do observável. Se não houver nenhum, a recusa (422) acontece antes de chamar o modelo. Se houver mais de um, vale o primeiro em ordem alfabética, e o fato fica registrado.

A pergunta enviada ao modelo diz qual padrão usar. O prompt de sistema manda começar por ele e só depois percorrer outros.

### D8. Lacunas de dados calculadas pelo servidor
Depois da execução, o servidor olha as travessias do padrão de triagem feitas na sessão (`Toolbox` guarda as travessias por `traversal_id`). Cada salto com zero entidades vira uma lacuna `data` determinística, e ela é unida às lacunas que o modelo apontou, sem repetir o mesmo salto.

As lacunas `model` vêm só do modelo e aparecem como "apontada pelo agente".

### D9. `describe_ontology` e `check_pattern` no `Toolbox`, fora do MCP
As duas ficam em `AUTHOR_SPECS` e entram no `Toolbox.run`. `TOOL_SPECS`, que o servidor MCP lista e confere, continua com as quatro de hoje (`MCP_TOOLS`), e o teste da lista continua igual. O agente de cada uso recebe a sua lista:

| Uso | Ferramentas |
|---|---|
| caso | `resolve_observable`, `traverse`, `search_facts` |
| triagem | as quatro de investigação e `report_triage` |
| padrão | as quatro de investigação, `describe_ontology`, `check_pattern` e `submit_pattern` |

`describe_ontology` usa o modelo carregado de `validate.load_model(ontology_dir)` e devolve:

- os tipos, com chave e atributos;
- as relações, com origem, destino e se são de fato;
- os padrões de ID.

A resposta é limitada a `LIMITS["response_bytes"]`.

`check_pattern(yaml, sample)` funciona assim:

1. **Tamanho:** recusa texto acima de 50.000 caracteres.
2. **Leitura:** `yaml.safe_load` e leitura do `technique`. O ID precisa passar em `checks.valid_pattern_id`, senão o erro volta sem tocar no disco.
3. **Validação:** roda `checks.validate_pattern(model, rascunho, "<ID>.yaml")` sobre o modelo carregado. É a mesma função que `validate_folder` aplica a cada padrão (forma e significado), então não é preciso copiar a pasta. O lint da COGL só olha o `ontology.yaml`; para o rascunho, os avisos são os do próprio `check_pattern`: salto sem `question` e padrão sem `name`.
4. **`status`:** `new` ou `changes_existing`, conforme o arquivo existia.
5. **Ensaio**, sem erro e com exemplo:
   - resolve o observável com `resolve_observable`;
   - roda `investigation.traverse` com o rascunho já lido (a função recebe o padrão como dicionário);
   - roda `search_facts_with_totals` com `limit=5`;
   - devolve as contagens por salto e por grupo e até 5 IDs de cada.
6. **Nada é gravado:** nem em `ontology/`, nem em `proposals/`, nem nos bancos, nem num diretório temporário.

O alerta de exemplo é fixado pelo servidor na criação do `Toolbox`, como a proposta: o agente passa só o texto YAML.

### D10. O portal refaz a conferência do rascunho entregue
Depois de `submit_pattern`, o servidor chama `check_pattern` com o texto entregue e o mesmo exemplo. Guarda e devolve esse resultado como `server_check`. O botão "Abrir no editor" só aparece quando `server_check.errors` está vazio.

Quando a execução para por limite, o servidor guarda o último texto que passou numa conferência durante a execução, se houver, como `last_checked_draft`.

### D11. Endpoints e telas
Endpoints:

- `POST /api/agent/triage` (papel testador), com `{type, value, at, network, scope, description}`. Devolve 202 e um job. O resultado leva o relatório já conferido.
- `POST /api/agent/pattern` (papel testador), com `{request, triage_run, sample}`. Devolve 202 e um job.
- `GET /api/agent/runs?kind=triage|pattern_draft` e `GET /api/agent/runs/{id}` (papel leitor), sobre `state.results`.
- `POST /api/edits` ganha `drafted_by: str | None`.

Tela nova "Triagem", com duas abas:

- **Triagem:** formulário do alerta, relatório com `Markdown.tsx` para o contexto, tabela de hipóteses com IDs marcados e lacunas, e os botões "Rodar na travessia", "Pedir padrão" e "Salvar como caso".
- **Padrão:** pedido, triagem de origem, exemplo, rascunho, conferência do servidor e "Abrir no editor".

"Abrir no editor" leva ao `EditorScreen` com o arquivo `patterns/<ID>.yaml` preenchido e `drafted_by` guardado no estado da tela. Salvar envia `drafted_by`.

### D12. Prompts em inglês, respostas no idioma do pedido
Os prompts de sistema seguem o padrão do projeto: código e dados em inglês, e a resposta no idioma da pergunta. Os dois prompts repetem as regras do agente de caso:

- citar só IDs devolvidos pelas ferramentas;
- dizer quando um passo não achou nada;
- parar e pedir a rede ou o escopo quando o observável é ambíguo.

## Risks / Trade-offs

- **[Instruções escondidas nos dados das fontes]** Um texto num achado pode tentar mandar o agente fazer algo. → Nenhuma ferramenta escreve, a entrega é conferida pelo servidor, o rascunho só vira proposta pela mão de uma pessoa, e o markdown passa pelo DOMPurify.
- **[Hipótese plausível sem base]** → A conferência de IDs (D5) e a marcação "sem evidência". As hipóteses são sugestões, e a tela diz isso.
- **[Ensaio caro]** Um rascunho com `max_depth` alto ou muitos saltos pesa no grafo. A gramática da COGL não limita `max_depth`. → O `check_pattern` não ensaia um rascunho com mais de 40 saltos ou com `max_depth` acima de 6, e devolve um erro de ensaio dizendo o motivo. Também valem os limites do `Toolbox` (`nodes_per_hop`, `response_bytes`) e o tempo total da execução. O ensaio só roda sem erros de validação.
- **[Custo]** Cada execução pode chegar a 15 rodadas. → Os limites atuais, o uso de tokens mostrado em cada execução e só o papel testador pode rodar.
- **[Dados saem da máquina]** → O mesmo aviso do agente de teste, e só dados sintéticos até o aval da segurança.
- **[A lista do MCP muda sem querer]** → `MCP_TOOLS` explícita e o teste atual da lista.
- **[Cópia temporária da ontologia a cada conferência]** → A pasta é pequena (KB). Se pesar, dá para guardar uma cópia por versão da ontologia.

## Migration Plan

Nada a migrar: os endpoints e a ferramenta são novos. O `POST /api/edits` ganha um campo opcional, e o agente de caso mantém o comportamento. Para voltar atrás, basta remover a tela e os endpoints, e as propostas `edt-` criadas continuam válidas.

## Open Questions

- Se vale expor a triagem no servidor MCP depois. Não muda esta mudança.
