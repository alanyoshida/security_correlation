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

### Requirement: Pedir os acessos observados na tela Grafo
Na tela Grafo, num recurso de dados ou numa identidade, a pessoa SHALL poder pedir os acessos observados, escolhendo o tamanho da janela (1 hora, 1 dia, 7 dias ou 30 dias, com 1 dia como padrão) e o instante em que ela termina, que vazio significa o acesso mais recente da entidade. Os acessos observados MUST ser só da tela: buscar outra entidade os remove, e nada é gravado.

#### Scenario: Bucket de comprovantes na madrugada
- **WHEN** a pessoa busca o `comprovantes-pagamentos`, pede os acessos observados e escolhe o fim às 03:12 do dia do alerta
- **THEN** aparecem as arestas `ACCESSED` da `api-checkout-role`, da `worker-conciliacao-role` e da `api-antifraude-role`

#### Scenario: Entidade sem acesso possível
- **WHEN** a entidade escolhida é um workload
- **THEN** a ação de acessos observados não aparece

### Requirement: Estilo do acesso observado
Cada par SHALL aparecer como uma aresta `ACCESSED` da identidade para o recurso, com um estilo que não se confunde com as arestas do grafo nem com as de uma proposta em teste, e com espessura que acompanha o número de acessos. Um par sem permissão no grafo e uma permissão sem uso SHALL ter destaques próprios.

#### Scenario: Acesso sem permissão e permissão sem uso
- **WHEN** os acessos observados do `comprovantes-pagamentos` estão na tela, com fim às 03:12 e janela de 1 dia
- **THEN** a aresta da `api-antifraude-role` aparece destacada como sem permissão no grafo, e a aresta `ACCESSES` da `ana.exemplo` aparece destacada como permissão sem uso

### Requirement: Detalhe do acesso observado
O detalhe da aresta observada MUST mostrar a origem (o log, índice `data_access`), as fontes, o número de acessos, o primeiro e o último, a contagem por operação e a marcação contra a permissão, com o nível.

#### Scenario: Detalhe de um acesso observado
- **WHEN** a pessoa clica na aresta `ACCESSED` da `worker-conciliacao-role`
- **THEN** o detalhe mostra que a origem é o log, 60 exclusões, o primeiro e o último acesso e a permissão de nível `write`

### Requirement: Resumo dos acessos observados
A tela SHALL mostrar a janela usada (início e fim), "N de M" pares, quantos pares e arestas há em cada marcação (com permissão, sem permissão no grafo e permissão sem uso) e quantos acessos vieram sem ator.

#### Scenario: Resumo da madrugada
- **WHEN** os acessos observados do `comprovantes-pagamentos` estão na tela, com fim às 03:12 e janela de 1 dia
- **THEN** a tela mostra 3 pares (sem corte; com corte seria "mostrando N de M"), 2 com permissão, 1 sem permissão no grafo, as permissões sem uso e 1 acesso sem ator
