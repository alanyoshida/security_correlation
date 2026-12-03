# Tasks

## 1. Marcas de mudança dos dados

- [x] 1.1 Criar `context/computations.py` com o índice `context-changes`, `mark(facts, kind, ...)` e a leitura da última marca, guardando o tipo, o horário, a versão e a pasta da ontologia e o detalhe.
- [x] 1.2 Chamar `mark` no fim de `context.load.load`, `reload_source` e `load_crown_jewels`, de `discovery.trial` (pôr em teste e descartar) e de `discovery.decision.approve`, só quando a operação deu certo.
- [x] 1.3 Testes:
  - a carga dos dados sintéticos deixa uma marca `load` com a versão em uso;
  - um teste de proposta deixa uma marca `trial` com o id;
  - uma operação que falha não deixa marca.

## 2. Cálculos e resultado guardado

- [x] 2.1 Em `context/computations.py`:
  - o índice `portal-computed`;
  - o registro dos cálculos, `defects` e `discovery`;
  - a execução que grava o resultado com a marca, a versão e a duração, e que num erro mantém o último sucesso.

  O `defects` reaproveita o que o endpoint faz hoje. O `discovery` roda sob `decision.lock`.
- [x] 2.2 Linha de comando `python -m context.computations [nome ...]`.
- [x] 2.3 Testes:
  - o resultado dos defeitos é igual ao do cálculo direto;
  - um erro mantém o último resultado bom;
  - a descoberta rodada duas vezes respeita uma proposta rejeitada e não reapresenta uma aprovada, numa cópia do workspace.

## 3. Vigia no portal

- [x] 3.1 O vigia em `portal/api/app.py`:
  - uma thread com intervalo `PORTAL_COMPUTE_INTERVAL` (30 s);
  - a conferência logo depois dos trabalhos do portal que mudam os dados;
  - um trabalho por cálculo de cada vez, pelo `Jobs`;
  - só para marcas da pasta de ontologia do portal;
  - desligado nos testes, que chamam a conferência direto.
- [x] 3.2 Testes do vigia, com armazenamentos em memória e cálculos falsos:
  - dispara quando a marca muda e não dispara sem mudança;
  - uma marca durante o cálculo deixa o resultado desatualizado e dispara outro;
  - uma marca de outra pasta de ontologia não dispara;
  - depois de reiniciar sem mudança, nada é recalculado.

## 4. Endpoints e telas

- [x] 4.1 `GET /api/ontology/defects` passa a servir o resultado guardado, com `computed` (horário, marca, versão, `stale`, `running`, `error`), e responde `pending` sem resultado. Criar também `GET /api/computations` (leitor) e `POST /api/computations/{name}` (testador; 404 para nome desconhecido).
- [x] 4.2 Tela Ontologia: "calculado em … sobre a carga de …", o selo "desatualizado" e "recalculando", e o botão "Recalcular" só para o testador. Tela Propostas: a última descoberta, a marca e quantas pendentes ela gerou.
- [x] 4.3 Testes:
  - os testes do endpoint de defeitos em `tests/test_portal_graph.py`, ajustados;
  - o leitor recebe 403 ao pedir um cálculo;
  - o endpoint não lê o grafo quando há resultado guardado;
  - na interface, a tela Ontologia mostra o horário e o selo, e a tela Propostas a última descoberta.

## 5. Documentação e verificação

- [x] 5.1 Atualizar o roteiro (a tela Ontologia, a tela Propostas e o comando depois da carga), o relatório de volume (problema 5) e o R5 no roadmap.
- [x] 5.2 Medir em `experiments/volume/measure.py`:
  - a leitura dos defeitos guardados e o tempo dos cálculos na escala de 10;
  - os caminhos de ataque na escala de 100.

  Registrar no relatório. Se os caminhos passarem de 2 s, abrir um item no roadmap.
- [x] 5.3 Rodar as suítes (projeto, COGL, `refdocs --check`, validação da ontologia, `tsc`) e conferir o CI.
