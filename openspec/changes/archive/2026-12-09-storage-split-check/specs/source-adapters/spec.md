## ADDED Requirements

### Requirement: Log de eventos não cria aresta no grafo
Um adaptador de log de eventos, isto é, cujo fato declara `actor`, MUST NOT declarar relações do grafo em `relationships`. O validador SHALL recusar esse adaptador e dizer que o par ator e alvo de cada evento fica no fato, no Elasticsearch, e não vira aresta. Um adaptador sem fato ou com fato sem `actor`, como os de inventário e os de achados, continua podendo declarar relações.

#### Scenario: Log de acesso com relação
- **WHEN** o adaptador `cloudtrail_data`, cujo fato `DataAccess` declara `actor`, declara uma relação `ACCESSES`
- **THEN** o validador recusa o adaptador e explica que eventos não criam arestas no grafo

#### Scenario: Fonte de achados com relação de estrutura
- **WHEN** o adaptador `tenable_cs`, cujo fato `PostureFinding` não declara `actor`, declara a relação `LOCATED_IN` da proposta `reg-b1b6748731`
- **THEN** o validador aceita o adaptador

#### Scenario: Adaptador de inventário
- **WHEN** o adaptador `compute_inventory`, sem fato, declara a relação `USES_IDENTITY`
- **THEN** o validador aceita o adaptador
