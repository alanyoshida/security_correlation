# Proposal

## Why

A regra do projeto é que o Neo4j guarda a estrutura (entidades e relações que mudam pouco) e o Elasticsearch guarda os logs e os fatos, que são muitos e chegam o tempo todo. Hoje essa regra só existe na cabeça de quem escreve a ontologia e os adaptadores. Nada impede um adaptador de log de criar arestas no grafo, e nada avisa quando o grafo começa a crescer com o volume de eventos em vez do número de entidades.

O R22 e o R26 seguiram a regra à mão: os acessos a dados ficaram só no Elasticsearch e são desenhados na hora. O R25 transforma a regra em verificação antes de chegarem dados reais. Com dados reais, uma aresta por evento faria o grafo explodir.

## What Changes

- **Regra na validação dos adaptadores:** um adaptador de log de eventos MUST NOT declarar relações do grafo (`relationships`). Log de eventos é o adaptador cujo fato declara `actor` (quem fez o quê em qual entidade), o mesmo critério que a descoberta já usa (`is_event_log`) para não propor esses pares como arestas. O validador recusa o adaptador e explica o motivo. Um adaptador de achados, como o `tenable_cs`, continua podendo criar relações de estrutura, como a `LOCATED_IN` da proposta pendente.
- **Conferência da divisão entre os bancos** (`python3 -m context.storage_check`), somente leitura:
  - conta, por tipo e por relação, os nós e as arestas no Neo4j;
  - conta os documentos em cada índice de fatos no Elasticsearch;
  - avisa quando uma relação do grafo tem, em média, arestas demais por nó de origem, o sinal de que ela cresce com eventos;
  - avisa quando os nós `ExternalEndpoint`, que nascem dos fluxos, passam de uma fração do grafo.
- **Resumo da carga:** a carga inclui o resultado da conferência no resumo que já imprime. Um aviso não desfaz a carga.
- **CI:** a conferência roda depois da carga sintética. Um aviso faz o CI falhar, porque o cenário sintético deve ficar dentro dos limites.
- **Medida dos fluxos:** o gerador de escala (`experiments/volume/scale.py`) ganha uma opção que espalha os fluxos por muitos destinos externos e portas. A medida decide se o resumo `CONNECTS_TO` fica como está, ganha um corte ou sai do grafo, e o resultado vai para o relatório de volume. Mudar o comportamento dos fluxos, se a medida pedir, fica para uma change própria.

## Capabilities

### New Capabilities
- `storage-split`: a conferência de que o grafo guarda estrutura e o Elasticsearch guarda eventos. Cobre as contagens por tipo, relação e índice, os avisos de crescimento, os limites, a saída na carga e no CI.

### Modified Capabilities
- `source-adapters`: novo requisito. Um adaptador de log de eventos (fato com `actor`) não declara relações do grafo.

## Impact

- `cogl/src/cogl/checks.py` (`validate_adapter`) e a referência da COGL (`cogl.refdocs`). A regra vale para a linguagem toda, e não só para este projeto.
- Novo `context/storage_check.py`; `context/load.py` (o resumo).
- `.github/workflows/tests.yml`: um passo novo depois da carga.
- `experiments/volume/scale.py` e `experiments/volume/RELATORIO.md`: a opção e a medida dos fluxos.
- Docs: `docs/roadmap.md` (R25) e a página da ontologia ou da carga que explica onde cada coisa fica.
- Nenhum adaptador atual quebra: os dois logs de eventos (`cloudtrail_data` e `db_audit`) não declaram relações. A proposta pendente `reg-b1b6748731` (`LOCATED_IN` no `tenable_cs`) continua aprovável.
- `discovery/relationships.py`: o `is_event_log` passa a usar a mesma função da COGL, para os dois lugares não divergirem.
