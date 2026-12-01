# Tasks

## 1. Ontologia

- [x] 1.1 Acrescentar a `ontology/ontology.yaml`:
  - os tipos `Internet` e `EntryPoint` (abaixo de `Network`, com `kind` no enum `EntryPointKind`) e `CrownJewel`;
  - as relações `EXPOSES` (de `Internet` para `[EntryPoint, Compute, DataStore]`, com `port`, `protocol`, `rule`), `ROUTES_TO` (de `EntryPoint` para `Compute`) e `DESIGNATES` (de `CrownJewel` para `Resource`).
  Depois, regerar a referência e rodar `ontology/validate.py`.
- [x] 1.2 Criar a gramática `crown_jewels.schema.yaml` e registrá-la no projeto. Escrever `ontology/crown_jewels.yaml` com "Dados de cartão".
- [x] 1.3 Escrever o padrão `ontology/patterns/CAMINHO-ATAQUE.yaml` (D4) e conferir que ele passa no validador.

## 2. Dados sintéticos e carga

- [x] 2.1 No `synthetic/generate.py`:
  - o nó `internet`;
  - o `lb-api-checkout` com `EXPOSES` e `ROUTES_TO`;
  - as exposições diretas do bastion e do `comprovantes-pagamentos`;
  - a armadilha do `lb-api-checkout-dev`, encerrada antes do alerta;
  - a resposta esperada das exposições e dos caminhos no `scenario.json`.
- [x] 2.2 No `context/load.py`, ler `crown_jewels.yaml`:
  - resolver os alvos por ID ou por nome e escopo;
  - criar os nós `CrownJewel` e as arestas `DESIGNATES` (`source: declaration`);
  - levar os alvos não resolvidos ao resumo como defeito.
- [x] 2.3 Testes integrados:
  - um só nó `internet`;
  - a exposição do load balancer com porta, protocolo, regra e fonte;
  - a exposição encerrada fora do horário do alerta;
  - as duas arestas `DESIGNATES`;
  - um alvo inexistente aparece no resumo sem parar a carga.

## 3. Caminhos de ataque

- [x] 3.1 Criar `context/attack_paths.py`:
  - a travessia de `CAMINHO-ATAQUE` a partir de `internet`;
  - a remontagem das cadeias;
  - os destinos tirados das declarações da pasta da ontologia em uso;
  - a explorabilidade pelos achados;
  - a nota com os pesos de `context/attack_paths.yaml`;
  - o limite de 200 caminhos, com o total.
- [x] 3.2 Testes unitários da nota (os quatro fatores, os pesos do arquivo, a ordem) e da remontagem, com uma travessia montada à mão.
- [x] 3.3 Testes integrados nos sintéticos:
  - o caminho até `db-pagamentos` com nota 80 e ACH-SYNT-00001 citado;
  - o bucket exposto com nota 60;
  - os caminhos do bastion como potenciais (nota 11);
  - nenhum caminho pelo `api-checkout` de desenvolvimento;
  - uma edição em teste que declara `logs-centralizados` como pote de ouro faz aparecer caminhos novos só com a proposta.

## 4. Edição de `crown_jewels.yaml`

- [x] 4.1 Em `discovery/edit.py`:
  - aceitar `crown_jewels.yaml` em `EDITABLE`;
  - validar o arquivo com a gramática em `create_edit` e em `approve_edit`;
  - fazer o `reload_hint` pedir a recarga das declarações.
- [x] 4.2 Listar `crown_jewels.yaml` em `/api/editor/files` como editável para o testador.
- [x] 4.3 Conferir se o servidor de linguagem da COGL valida `crown_jewels.yaml` pela gramática registrada. Se não validar, garantir o erro ao salvar e registrar a limitação no design.
- [x] 4.4 Testes em `tests/test_portal_edits.py`:
  - salvar uma declaração válida cria `edt-`;
  - uma declaração sem motivo é recusada sem criar proposta;
  - aprovar uma edição de `crown_jewels.yaml` grava o arquivo e devolve o aviso de recarga.

## 5. Portal

- [x] 5.1 Criar `GET /api/attack-paths` (papel leitor), com `at`, `proposal`, `crown_jewel` e `limit`. A resposta traz os caminhos, o total, os omitidos, os potes de ouro com os alvos não resolvidos e os pesos.
- [x] 5.2 Criar a tela "Caminhos de ataque":
  - a lista ordenada, com a nota, os fatores, os passos com a fonte de cada aresta e os achados exploráveis;
  - o caminho selecionado no `GraphView`;
  - os filtros;
  - a lista de potes de ouro.
- [x] 5.3 Testes da API (filtro por pote de ouro, limite e omitidos, papel leitor) e da tela em `tests/test_portal_ui.py`.

## 6. Triagem

- [x] 6.1 Criar a ferramenta `attack_paths(entity_ids, at)` no `Toolbox`, fora de `TOOL_SPECS`, e oferecê-la só ao agente de triagem.
- [x] 6.2 Fazer o relatório da triagem trazer, calculados pelo servidor, os caminhos que passam pelas entidades das travessias de triagem (no máximo 10, com o total). A tela da triagem mostra esses caminhos com o link para a tela de caminhos.
- [x] 6.3 Testes:
  - com `FakeClient`, o relatório traz o caminho até `db-pagamentos`;
  - a lista de ferramentas do MCP continua com as quatro.

## 7. Documentação e verificação

- [x] 7.1 Acrescentar ao `docs/roteiro-investigacao.md` o conceito de exposição e de pote de ouro e um passo "Caminhos de ataque", com o que conferir.
- [x] 7.2 Rodar a suíte do projeto, a da COGL, `refdocs --check` e `tsc`. Registrar os números.

## Próximas mudanças (depois desta)

O que ficou fora do escopo desta mudança está no [roadmap](../../../../docs/roadmap.md):
- exposição a partir de fontes reais (R7);
- movimento lateral pela rede (R8);
- sugestão de potes de ouro (R11);
- caminhos no servidor MCP (R12);
- cálculo em segundo plano (R5).
