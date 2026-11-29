# graph-visualization Specification

## Purpose

Permite ver o grafo do Neo4j e a ontologia pelo portal: explorar entidades, acompanhar a travessia de um padrão salto a salto e fazer consultas somente leitura, sem dar acesso direto ao banco.

## Requirements

### Requirement: Explorar a vizinhança de uma entidade
O portal SHALL buscar uma entidade pelo ID ou pelo nome e mostrar os vizinhos diretos, permitindo expandir qualquer vizinho. Cada aresta mostrada MUST exibir o tipo, a fonte, a vigência e, se houver, a regra e a proposta de origem.

#### Scenario: Expandir um workload
- **WHEN** a pessoa busca `api-checkout` e expande o nó
- **THEN** aparecem o cluster, a imagem, o escopo e os endereços, com a fonte e a vigência de cada aresta

#### Scenario: Muitos vizinhos
- **WHEN** um nó tem mais vizinhos que o limite de exibição
- **THEN** o portal mostra até o limite, informa o total e permite filtrar por tipo de relação

### Requirement: Dados em teste só aparecem quando pedidos
A visualização SHALL esconder arestas e fatos `in_trial` por padrão e MUST mostrá-los, destacados, só quando a pessoa escolhe uma proposta em teste.

#### Scenario: Com proposta escolhida
- **WHEN** a pessoa escolhe uma proposta em teste e expande um nó afetado por ela
- **THEN** as arestas dessa proposta aparecem com destaque diferente das definitivas

### Requirement: Travessia salto a salto
O portal SHALL executar um padrão de investigação a partir de um observável, horário e rede ou escopo, e mostrar a travessia como sequência de saltos. A pessoa pode avançar e voltar um salto, e cada salto MUST mostrar a relação, os nós alcançados e o número de consultas.

#### Scenario: Cenário do IP
- **WHEN** a pessoa executa o padrão T1071 para `10.20.3.17` às 03:12 de 20/11/2026 na rede `vpc-pagamentos-prod`
- **THEN** o primeiro salto destaca `api-checkout`, e os saltos seguintes destacam escopo, cluster, imagem, repositório, identidade e alcance, como no gabarito

#### Scenario: Observável ambíguo
- **WHEN** a pessoa executa o padrão sem informar rede nem escopo e o IP existe em duas redes
- **THEN** o portal lista os candidatos e pede a escolha antes de percorrer

### Requirement: Cypher somente leitura
O portal SHALL aceitar consultas Cypher livres de quem tem o papel testador ou aprovador e executá-las de modo que nenhuma escrita seja possível, com limite de tempo e de linhas. A consulta e quem a executou MUST ser registrados.

#### Scenario: Consulta de leitura
- **WHEN** a pessoa executa `MATCH (n:Workload) RETURN n.name LIMIT 5`
- **THEN** o portal mostra as linhas e o tempo de execução

#### Scenario: Tentativa de escrita
- **WHEN** a pessoa executa uma consulta com `CREATE`, `MERGE`, `SET`, `DELETE`, `REMOVE` ou uma chamada de procedimento que escreve
- **THEN** a consulta é recusada, nada muda no grafo e a tentativa fica registrada

#### Scenario: Consulta longa
- **WHEN** uma consulta passa do limite de tempo
- **THEN** ela é interrompida e o portal informa o limite

### Requirement: Ontologia vigente e histórico
O portal SHALL mostrar os tipos e a hierarquia da ontologia vigente, as relações com os tipos de origem e destino, os padrões de investigação e o histórico de versões, com a proposta e quem aprovou cada versão.

#### Scenario: Relação aprovada pelo portal
- **WHEN** a pessoa abre o histórico depois de uma relação nova ter sido aprovada
- **THEN** a versão nova aparece com a proposta, quem aprovou, o horário e o commit
