## ADDED Requirements

### Requirement: Campo do ID na relação de fatos
Uma relação com `storage: facts` SHALL poder declarar `field`, o campo do documento que guarda o ID da entidade do outro lado. Sem `field`, o campo é `context.target.id`. O validador MUST recusar `field` numa relação de grafo.

#### Scenario: Relação pelo ator
- **WHEN** `PERFORMED_BY` declara `storage: facts` e `field: context.actor.id`
- **THEN** a busca de fatos por essa relação filtra pelo ID da identidade guardado em `context.actor.id`

#### Scenario: Relação sem campo
- **WHEN** `AFFECTS` não declara `field`
- **THEN** a busca continua filtrando por `context.target.id`

#### Scenario: Campo numa relação de grafo
- **WHEN** `ACCESSES`, que é aresta do grafo, declara `field`
- **THEN** o validador falha e informa a relação

### Requirement: Janela no grupo de fatos do padrão
Um grupo de `facts` de um padrão SHALL poder declarar `within`, uma duração ISO 8601. Com `within` e um instante na investigação, só contam os fatos com `@timestamp` entre o instante menos a duração e o instante. Sem instante, a janela não se aplica. A relação do grupo SHALL decidir o campo do ID buscado.

#### Scenario: Grupo com janela
- **WHEN** um grupo declara `within: P1D` e a investigação roda às 03:12 de 2026-11-20
- **THEN** só vêm os fatos entre 03:12 de 2026-11-19 e 03:12 de 2026-11-20

#### Scenario: Duração inválida
- **WHEN** um grupo declara `within: um dia`
- **THEN** o validador falha e informa o padrão, o grupo e o valor
