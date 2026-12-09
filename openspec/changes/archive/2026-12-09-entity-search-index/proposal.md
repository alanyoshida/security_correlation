# Proposal

## Why

A busca de entidade do portal (`GET /api/entities`, usada pela tela Grafo e pelas sugestões da travessia enquanto a pessoa digita) filtra com `toLower(n.id) CONTAINS toLower($q) OR toLower(n.name) CONTAINS toLower($q)`. O Neo4j não consegue usar índice nessa expressão e lê todos os nós `Entity`, duas vezes: uma para a página e outra para o total. No teste de volume, o tempo cresceu com o grafo: 0,01 s com 132 nós e 0,24 s com 118 mil. Como a sugestão roda a cada tecla, esse custo se multiplica, e com um inventário real ele cresce de novo.

## What Changes

- Cada nó `Entity` passa a guardar duas chaves de busca, `search_id` e `search_name`: o ID e o nome em minúsculas. Elas são gravadas pela carga nos três pontos que escrevem nós: a carga do grafo, os potes de ouro e os destinos dos fluxos.
- Dois índices de texto do Neo4j (`TEXT INDEX`) sobre essas chaves. Os índices são criados pela carga, junto com os que já existem.
- A busca usa as chaves indexadas, com o mesmo comportamento para quem busca:
  - trecho em qualquer posição;
  - sem diferença de maiúsculas;
  - pelo ID ou pelo nome;
  - os exatos primeiro;
  - o filtro por tipo;
  - o total.
- As chaves de busca não aparecem no detalhe do nó nem na exportação do grafo.
- Um grafo já carregado, sem as chaves, ganha as chaves e os índices com `python3 -m context.search_index`, sem recarregar.
- A medida da busca no teste de volume é refeita na escala de 1.000.

## Capabilities

### New Capabilities
- `entity-search`: a busca de entidade por trecho do ID ou do nome. Cobre o comportamento (o que casa, a ordem, o filtro e o total), o índice que a atende e as chaves de busca, que ficam fora do que a tela mostra.

### Modified Capabilities
(nenhuma: o requisito de total em `result-totals` não muda)

## Impact

- `portal/api/graph.py` (`search_entities`).
- `context/load.py` (`load_graph`, `load_crown_jewels`, a criação dos índices), `context/flows.py` (`write_graph`).
- Novo `context/search_index.py`: os nomes das chaves, a criação dos índices e o preenchimento de um grafo já carregado.
- `context/stores.py` (`Graph.cypher`) e `context/readonly_cypher.py` (`to_json`): tiram as chaves de todo nó do resultado.
- Testes: `tests/test_portal_graph.py` e um teste novo do índice. `experiments/volume/RELATORIO.md`: a medida nova.
- Neo4j 5 Community: os índices de texto existem nessa edição. Não há dependência nova.
