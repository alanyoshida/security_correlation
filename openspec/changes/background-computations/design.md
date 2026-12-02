# Design

## Context

- **Defeitos:** `GET /api/ontology/defects` (`portal/api/graph.py`) lê o grafo inteiro com `read_graph` e roda `verify` da COGL a cada chamada. A tela Ontologia chama o endpoint ao abrir.
- **Descoberta:** `discovery.discover.discover(workspace, graph, facts, write=True)` perfila as fontes cruas e grava as propostas em `proposals/`. `write_proposals` já mantém os julgamentos e os testes das pendentes e respeita as decisões. Hoje só roda pela linha de comando (`python -m discovery discover`).
- **Quem muda os dados:**
  - `context.load.load` (carga completa) e `reload_source` (uma fonte);
  - `load_crown_jewels` (potes de ouro);
  - `discovery.trial` (pôr em teste e descartar);
  - `discovery.decision.approve`.

  A carga costuma rodar fora do portal, pela linha de comando, então o portal não sabe quando ela acontece.
- **Trabalhos:** `portal/api/jobs.py` roda ações longas numa thread, com o estado guardado no Elasticsearch (`portal-jobs`), e marca como interrompido o que estava rodando quando a API parou.
- **Medidas** (relatório de volume): os defeitos levam 12 s e a descoberta 38 s com 118 mil nós; os caminhos de ataque, 0,2 s na escala de 10.

## Goals / Non-Goals

**Goals:**
- A tela Ontologia abre sem ler o grafo.
- A descoberta roda sozinha depois de cada mudança dos dados, sem decidir nada.
- Quem olha o resultado sabe de quando ele é e se está em dia.
- Uma carga feita pela linha de comando também dispara os cálculos.

**Non-Goals:**
- Caminhos de ataque guardados. Eles dependem do horário, da proposta e do pote de ouro de cada pedido; o teste de volume mede a escala de 100 para decidir.
- Os defeitos de uma edição no Editor, que dependem do texto em edição.
- Fila distribuída ou mais de um processo do portal.
- Histórico dos resultados: só o último de cada cálculo, além do estado do trabalho.

## Decisions

**1. A marca fica no Elasticsearch e quem muda os dados a escreve.**
Um índice `context-changes`, com um documento por mudança:
- `id`: um uuid;
- `kind`: `load`, `source`, `crown_jewels`, `trial`, `discard_trial` ou `approve`;
- `at`: o horário;
- `ontology_version`;
- `ontology`: o caminho resolvido da pasta;
- `detail`: a fonte ou a proposta.

A marca é escrita no fim da operação e só quando ela deu certo. Uma função `context.computations.mark(facts, kind, ...)` é chamada por `load`, `reload_source`, `load_crown_jewels`, `trial` e `approve`.
- *Alternativa:* o portal conferir a contagem de nós e arestas. Foi descartada porque não percebe uma troca com o mesmo total e precisaria ler o banco.
- *Alternativa:* a carga chamar o portal por HTTP. Foi descartada porque prende a carga ao portal estar no ar e exige uma credencial na carga.

**2. O vigia roda no processo do portal.**
Uma thread iniciada com a API confere a última marca a cada 30 s (`PORTAL_COMPUTE_INTERVAL`) e logo depois das ações do portal que mudam os dados, pelo `done` dos trabalhos. Para cada cálculo, compara a marca e a versão da ontologia do último resultado com as atuais. Se diferem e não há trabalho daquele cálculo rodando, começa um pelo `Jobs` que já existe, com a ação `compute:<nome>` e a pessoa `system`.
- Uma marca que chega durante o cálculo é vista na conferência seguinte: o resultado em curso sai com a marca antiga, fica desatualizado, e o próximo ciclo dispara outro.
- O vigia só age sobre marcas cuja pasta de ontologia é a do portal (`workspace.ontology`). Uma carga feita com outra pasta, como nos testes com uma cópia, fica registrada mas não dispara nada. Sem essa regra, a descoberta gravaria no `proposals/` do portal propostas tiradas de dados carregados com outra ontologia.
- Nos testes, o portal é criado com o vigia desligado e os testes chamam a conferência direto.

**3. Resultado em `portal-computed`.**
Um documento por cálculo, com o id igual ao nome do cálculo. Os campos são:
- `name`, `change` (o id da marca), `ontology_version`;
- `started`, `finished`, `seconds`;
- `result` (objeto sem indexação, como em `portal-jobs`);
- `error` e `error_at`.

Um erro grava só `error` e `error_at` e mantém `result`, `change` e `finished` do último sucesso. O estado "em curso" vem do trabalho, não deste documento.

**4. O registro dos cálculos.**
`context/computations.py` declara cada cálculo como `nome → função(graph, facts, workspace) → resultado`:
- `defects`: o que o endpoint faz hoje (modelo, `read_graph`, `verify` e o resumo), com o mesmo formato de resposta;
- `discovery`: `discover(workspace, graph, facts, write=True)` sob a trava `decision.lock(workspace)`, a mesma da aprovação. O resultado guarda o resumo por fonte, os ids das propostas pendentes e inválidas geradas e a contagem.

A linha de comando `python -m context.computations [nome ...]` roda e grava da mesma forma, com a última marca.

**5. Endpoints e telas.**
- `GET /api/ontology/defects` (leitor) devolve os campos de antes mais `computed`: `finished`, `change`, `change_at`, `change_kind`, `ontology_version`, `stale`, `running` (id do trabalho ou nulo) e `error`. `stale` vale quando a marca ou a versão diferem das atuais. Sem resultado ainda, devolve `computed.pending: true` e listas vazias, com o total zero.
- `POST /api/computations/{name}` (testador) dispara um cálculo e devolve o trabalho; um nome desconhecido dá 404.
- `GET /api/computations` (leitor) devolve o estado de cada cálculo, para a tela Propostas e para a conferência nos testes.
- **Tela Ontologia:** "calculado em … sobre a carga de …". Com o resultado desatualizado, um selo "desatualizado" e "recalculando". O botão "Recalcular" só aparece para o testador. Enquanto não há resultado, "calculando os defeitos".
- **Tela Propostas:** "descoberta: última em … sobre a carga de …, N pendentes geradas", e o erro, se houver.

**6. Teste de volume.**
`measure.py` passa a medir:
- o tempo de `GET /api/ontology/defects` com o resultado guardado;
- o tempo do cálculo dos defeitos e da descoberta pela linha de comando;
- os caminhos de ataque na escala de 100.

## Risks / Trade-offs

- **A descoberta grava em `proposals/` sem alguém pedir:** a regra é a mesma da linha de comando. Ela só cria e atualiza pendentes, nunca decide, e respeita os julgamentos e as decisões. A tela mostra quando rodou. Se o time preferir só o relatório, o cálculo pode rodar com `write=False` e guardar as propostas sugeridas no resultado.
- **A descoberta e a aprovação ao mesmo tempo:** as duas usam a mesma trava. Se a trava está ocupada, a descoberta espera.
- **Uma mudança feita sem passar pelas funções acima não gera marca**, como um Cypher de escrita à mão. A pessoa testadora pode pedir o recálculo, e a tela mostra de quando é o resultado.
- **Um resultado desatualizado pode enganar:** o selo e o horário ficam junto dos números, e o testador pode forçar o cálculo.
- **Um processo só:** com dois portais, os dois calculariam. O limite fica documentado.
