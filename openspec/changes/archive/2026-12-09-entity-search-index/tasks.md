## 1. Chaves e índices

- [x] 1.1 `context/search_index.py`: `SEARCH_PROPS`, a linha `SEARCH_SET`, `ensure(graph)` com os índices `entity_search_id` e `entity_search_name`, e o comando que preenche um grafo já carregado (idempotente)
- [x] 1.2 Gravar as chaves em `load_graph`, `load_crown_jewels` e `flows.write_graph`, e chamar `ensure` na carga junto com os índices existentes

## 2. Busca

- [x] 2.1 `search_entities` com a união das duas buscas indexadas, o filtro por tipo, os exatos primeiro, o limite e o total, com o mesmo contrato de resposta
- [x] 2.2 `Graph.cypher` e `readonly_cypher.to_json` tiram as chaves de busca de todo nó do resultado

## 3. Testes

- [x] 3.1 Busca: trecho no meio, maiúsculas, exato primeiro, filtro por tipo com total, chaves fora da resposta
- [x] 3.2 Plano: `EXPLAIN` da consulta usa os dois índices de texto
- [x] 3.3 Carga: todo nó `Entity` tem as chaves, inclusive os potes de ouro e os destinos externos; o comando de preenchimento num grafo sem chaves e rodando duas vezes

## 4. Medida e documentação

- [x] 4.1 Refazer a medida da busca na escala de 1.000 e registrar em `experiments/volume/RELATORIO.md`, restaurando a carga sintética ao fim
- [x] 4.2 R14 como "em andamento" no roadmap, com o link para a change, e o comando de preenchimento na documentação do portal
