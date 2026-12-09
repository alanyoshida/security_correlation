# storage-split Specification

## Purpose

Confere que o Neo4j guarda a estrutura (entidades e relações que mudam pouco) e o Elasticsearch guarda os logs e os fatos, e avisa quando o grafo começa a crescer com o volume de eventos e não com o número de entidades.

## Requirements

### Requirement: Contagem por banco
A conferência SHALL contar, somente leitura, os nós do Neo4j por tipo, as arestas por relação e os documentos de cada índice de fatos do Elasticsearch, e SHALL mostrar as contagens lado a lado. Ela MUST NOT gravar nada em nenhum dos dois bancos.

#### Scenario: Carga sintética
- **WHEN** a pessoa roda a conferência depois da carga dos dados sintéticos
- **THEN** ela mostra as contagens por tipo, por relação e por índice de fatos, e nada é gravado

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

### Requirement: Destinos externos
A conferência SHALL avisar quando os nós `ExternalEndpoint`, que nascem dos fluxos, passam de uma fração dos nós do grafo. A fração é 25% por padrão e pode ser trocada.

#### Scenario: Muitos destinos externos
- **WHEN** um grafo tem mais nós `ExternalEndpoint` que a fração permitida
- **THEN** a conferência avisa, com o número de destinos externos, o total de nós e a fração

### Requirement: Conferência na carga e no CI
A carga completa SHALL incluir o resultado da conferência no resumo que imprime, e um aviso MUST NOT desfazer a carga. A conferência SHALL ter uma saída que termina com erro quando há aviso. O CI SHALL rodá-la depois da carga sintética, para que o cenário sintético fique sempre dentro dos limites.

#### Scenario: Resumo da carga
- **WHEN** a carga completa termina
- **THEN** o resumo traz as contagens e os avisos da conferência

#### Scenario: Aviso no CI
- **WHEN** uma mudança faz o grafo sintético passar de um limite
- **THEN** o passo da conferência no CI falha e mostra o aviso

### Requirement: Medida dos fluxos em escala
O gerador de escala SHALL ter uma opção que espalha os fluxos de rede por muitos destinos externos e portas distintos. O relatório de volume SHALL registrar quantas arestas `CONNECTS_TO` e quantos nós `ExternalEndpoint` resultam e o que a conferência diz deles.

#### Scenario: Fluxos espalhados
- **WHEN** a escala é gerada com os fluxos espalhados e carregada
- **THEN** a conferência mostra a média de arestas `CONNECTS_TO` por origem e a fração de destinos externos, e o relatório de volume registra os números
