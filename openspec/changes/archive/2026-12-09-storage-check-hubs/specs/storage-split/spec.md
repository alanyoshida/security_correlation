## MODIFIED Requirements

### Requirement: Relação que cresce com eventos
Para cada relação, a conferência SHALL dividir as arestas pelo maior entre o número de origens distintas e o de destinos distintos, e SHALL avisar quando essa razão passa do limite (20 por padrão, pode ser trocado). O aviso SHALL dizer a relação, a razão, as origens, os destinos e o limite. A média por origem e o máximo aparecem só como informação.

#### Scenario: Grafo sintético dentro do limite
- **WHEN** a conferência roda sobre a carga sintética
- **THEN** ela não dá aviso

#### Scenario: Hub de estrutura
- **WHEN** um grafo tem 4.000 arestas `EXPOSES` saindo do único nó `Internet` para 4.000 recursos distintos
- **THEN** a razão da `EXPOSES` é 1 e a conferência não avisa

#### Scenario: Uma aresta por evento
- **WHEN** um grafo tem uma relação com 2.000 arestas entre 10 origens e 20 destinos
- **THEN** a conferência avisa essa relação, com a razão de 100, as origens, os destinos e o limite
