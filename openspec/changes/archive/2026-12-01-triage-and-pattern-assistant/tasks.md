# Tasks

## 1. Laço de agente compartilhado

- [x] 1.1 Generalizar `run_agent` em `portal/api/agent.py` para receber `system`, `tools` e a ferramenta final (`finish`). Devolver `delivery` e marcar `incomplete` quando o modelo termina sem a ferramenta final. O agente de caso chama com os parâmetros de hoje.
- [x] 1.2 Testes com `FakeClient` em `tests/test_portal_agent.py`:
  - a ferramenta final encerra o laço e guarda a entrega;
  - `end_turn` sem entrega fica `incomplete`;
  - uma ferramenta fora da lista da execução continua recusada;
  - os testes atuais do agente de caso continuam passando.

## 2. Ferramentas novas no Toolbox

- [x] 2.1 Criar `MCP_TOOLS` em `context/toolbox.py` com as quatro ferramentas de hoje e fazer `incident/server.py` listar só elas. `tests/test_incident_mcp.py::test_four_tools_and_no_proposal_argument` deve continuar passando.
- [x] 2.2 Implementar `describe_ontology` a partir do modelo carregado da pasta em uso: tipos com chave e atributos, relações com origem, destino e se são de fato, e os padrões de ID. Resposta limitada a `LIMITS["response_bytes"]`.
- [x] 2.3 Implementar `check_pattern(yaml, sample)` conforme o design (D9):
  - limite de 50.000 caracteres;
  - ID conferido por `checks.valid_pattern_id` antes de tocar no disco;
  - validação e lint numa cópia temporária, filtrados para o arquivo do rascunho;
  - `status` igual a `new` ou `changes_existing`;
  - recusa de ensaio acima de 40 saltos ou com `max_depth` acima de 6;
  - ensaio com contagens por salto e por grupo e até 5 IDs de amostra;
  - cópia apagada ao final.
- [x] 2.4 Testes integrados nos dados sintéticos:
  - uma cópia do `TRIAGEM-IP` com outro ID passa e alcança o mesmo que o original;
  - a relação `TALKS_TO` dá erro sem ensaio;
  - o ID `../ontology` é recusado;
  - `max_depth: 9` não é ensaiado;
  - `ontology/`, `proposals/` e os bancos ficam iguais antes e depois (mesma técnica do `state()` de `test_nothing_is_written`).

## 3. Assistente de triagem (API)

- [x] 3.1 Escolher o padrão de triagem pelo tipo do observável (prefixo `TRIAGEM-` e `start_type`). Recusar com 422, antes de chamar o modelo, quando não houver nenhum.
- [x] 3.2 Escrever o prompt de sistema da triagem e o esquema estrito de `report_triage`.
- [x] 3.3 Fazer as conferências depois da entrega:
  - IDs citados contra as respostas das ferramentas (`unverified_ids`, `unverified_count`, `no_evidence`);
  - `next_pattern` contra a lista de padrões;
  - lacunas de dados calculadas pelas travessias do padrão de triagem, unidas às do modelo sem repetir o salto.
- [x] 3.4 Criar `POST /api/agent/triage` (testador, job em segundo plano, auditoria, resultado guardado com `kind: "triage"`), `GET /api/agent/runs` e `GET /api/agent/runs/{id}` (leitor).
- [x] 3.5 Testes com `FakeClient`:
  - relatório com um ID inventado marcado como não comprovado;
  - `next_pattern` inexistente anulado;
  - salto vazio vira lacuna de dados;
  - tipo sem padrão de triagem recusado sem chamar o cliente;
  - agente desligado sem chave;
  - nada muda nos bancos e nas pastas.

## 4. Assistente de padrões (API)

- [x] 4.1 Escrever o prompt de sistema do assistente e o esquema estrito de `submit_pattern`. Quando houver triagem de origem, montar a pergunta com o relatório dela e usar o alerta dela como exemplo padrão.
- [x] 4.2 Criar `POST /api/agent/pattern` (testador, job, auditoria, resultado com `kind: "pattern_draft"`):
  - `server_check`: a conferência refeita sobre o texto entregue;
  - `last_checked_draft`: o último texto conferido sem erro, quando a execução para por limite.
- [x] 4.3 Testes com `FakeClient`:
  - entrega sem conferência prévia recebe o `server_check` real;
  - entrega com erro não fica liberada para o editor;
  - limite de rodadas guarda o `last_checked_draft`;
  - triagem de origem inexistente dá 404.

## 5. Origem do rascunho na proposta de edição

- [x] 5.1 Fazer `discovery/edit.create_edit` aceitar uma evidência extra opcional (`drafted_by`) e manter a forma da proposta válida na gramática.
- [x] 5.2 Fazer `POST /api/edits` aceitar `drafted_by`:
  - buscar a execução nos resultados;
  - recusar com 422 quando ela não existe ou não é `pattern_draft`;
  - copiar para a evidência o modelo, o ID da execução e as lacunas;
  - registrar a origem na auditoria.
- [x] 5.3 Testes em `tests/test_portal_edits.py`:
  - salvar com uma origem válida grava a evidência com o testador como autor;
  - uma origem inexistente é recusada e nada é criado;
  - salvar sem origem continua igual.

## 6. Tela de triagem e de padrões

- [x] 6.1 Criar a tela "Triagem" com duas abas e a entrada no menu.
  - **Triagem:**
    - formulário do alerta;
    - contexto com `Markdown.tsx`;
    - hipóteses com confiança, IDs (os não comprovados marcados) e o raciocínio;
    - lacunas por tipo;
    - os botões "Rodar na travessia", "Pedir padrão" e "Salvar como caso".
  - **Padrão:**
    - pedido, triagem de origem e exemplo;
    - rascunho em bloco de código;
    - conferência do servidor (erros, avisos, alcance por salto);
    - lacunas;
    - o botão "Abrir no editor", só sem erros.
  - O aviso de que os dados vão para a API da Anthropic aparece nas duas abas.
- [x] 6.2 Fazer "Abrir no editor" levar ao `EditorScreen` com `patterns/<ID>.yaml` preenchido (novo ou sobre o existente, com a diferença) e `drafted_by` no estado, e fazer o salvar enviar `drafted_by`. Leitor vê sem botão de salvar.
- [x] 6.3 Fazer "Rodar na travessia" abrir a tela de travessia com o padrão e o alerta preenchidos, e "Salvar como caso" abrir o fluxo de casos que já existe, com os campos preenchidos.
- [x] 6.4 Rodar `tsc --noEmit` e acrescentar a `tests/test_portal_ui.py` os testes da tela com respostas roteirizadas: relatório, rascunho com erro (sem botão do editor) e rascunho válido aberto no editor.

## 7. Documentação e verificação

- [x] 7.1 Acrescentar ao `docs/roteiro-investigacao.md` um passo "Triagem com o agente e rascunho de padrão", depois do passo 5 (triagem manual), dizendo o que conferir na tela e que nenhum teste automático chama a API real.
- [x] 7.2 Rodar a suíte do projeto, a da COGL e `python -m cogl.refdocs --check`. Registrar os números.
- [x] 7.3 Verificação manual com a chave da API, nos dados sintéticos:
  - uma triagem do IP do cenário;
  - um rascunho de padrão a partir de uma hipótese sem padrão;
  - salvar como proposta `edt-` e conferir a evidência de origem.
