## Why

No teste de volume, com 118 mil nós, dois cálculos pesados rodam a cada pedido:
- os defeitos do grafo levam 12 s em cada abertura da tela Ontologia, porque o endpoint lê o grafo inteiro;
- a descoberta leva 38 s, e só roda quando alguém lembra de chamar a linha de comando.

Os dois só mudam quando os dados ou a ontologia mudam. É o item R5 do roadmap.

## What Changes

- **Marca de mudança dos dados:** cada operação que muda os dados registra uma marca num índice próprio, com o tipo, o horário e a versão da ontologia. São elas:
  - a carga completa (`context.load`) e a de uma fonte só;
  - a recarga dos potes de ouro;
  - pôr uma proposta em teste e descartar o teste;
  - a aprovação.
- **Cálculos em segundo plano no portal:**
  - um vigia confere a última marca a cada 30 s, e também logo depois das ações do próprio portal que mudam os dados;
  - quando a marca ou a versão da ontologia mudaram, ele dispara os cálculos como trabalhos, pelo mecanismo de trabalhos que já existe;
  - roda um trabalho por cálculo de cada vez.
- **Resultado guardado:** cada cálculo guarda o último resultado com a marca e a versão da ontologia de que partiu, o horário e a duração. Enquanto um novo cálculo roda, o anterior continua sendo servido, marcado como desatualizado.
- **Defeitos do grafo:** `GET /api/ontology/defects` devolve o resultado guardado, com:
  - quando foi calculado;
  - a carga e a versão de que partiu;
  - se está desatualizado ou sendo calculado.

  A tela Ontologia mostra isso. Quem tem o papel de testador pode pedir um novo cálculo.
- **Descoberta:** roda sozinha depois de cada mudança dos dados, com a mesma regra da linha de comando: grava as propostas pendentes, mantém os julgamentos e os testes e respeita as decisões. Ela nunca aprova nada. A tela Propostas mostra quando a descoberta rodou por último e sobre qual carga.
- **Linha de comando:** `python -m context.computations` roda os cálculos sem o portal, para testes e para depois de uma carga feita à mão.
- **Teste de volume:** passa a medir o tempo de ler o resultado guardado e o tempo do cálculo em segundo plano.

Fora do escopo:
- **Caminhos de ataque:** cada pedido tem o próprio horário, proposta e pote de ouro, então não há um resultado único para guardar, e na escala de 10 levam 0,2 s. O teste de volume mede os caminhos na escala de 100. Se passarem de 2 s, entra um item novo no roadmap.
- **Os defeitos que entram e saem com uma edição no Editor:** continuam calculados na hora, porque dependem do texto em edição.
- **Mais de um processo do portal:** o vigia assume um só processo.

## Capabilities

### New Capabilities
- `background-computations`: a marca de mudança dos dados, os cálculos pesados disparados por ela em segundo plano, o resultado guardado com a marca e a versão da ontologia, e como o portal mostra se o resultado está em dia.

### Modified Capabilities
<!-- nenhuma: os defeitos e a descoberta mudam de quando rodam, não do que calculam -->

## Impact

- **Carga e propostas:** `context/load.py` (carga completa, fonte e potes de ouro), `discovery/trial.py` e `discovery/decision.py` passam a registrar a marca.
- **Código novo:** `context/computations.py`, com:
  - as marcas;
  - o registro dos cálculos (defeitos e descoberta);
  - o armazenamento do resultado;
  - a linha de comando.
- **Portal:**
  - `portal/api/app.py` (o vigia, iniciado com a API);
  - `portal/api/graph.py` (defeitos pelo resultado guardado);
  - um endpoint de estado dos cálculos;
  - as telas Ontologia e Propostas.
- **Índices novos no Elasticsearch:** `context-changes` (as marcas) e `portal-computed` (os resultados).
- **Testes:** testes novos dos cálculos, ajuste dos testes do endpoint de defeitos e da interface, e `experiments/volume/measure.py`.
- **Dados sintéticos:** nenhum dado novo.
