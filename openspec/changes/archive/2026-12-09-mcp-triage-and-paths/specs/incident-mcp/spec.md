## MODIFIED Requirements

### Requirement: Ferramentas de investigação somente leitura
O servidor SHALL oferecer exatamente seis ferramentas: `list_patterns`, `resolve_observable`, `traverse`, `search_facts`, `attack_paths` e `crown_jewel_suggestions`. Nenhuma ferramenta MUST escrever no grafo, nos índices, nas propostas, nos casos ou na ontologia. Cada ferramenta SHALL descrever seus argumentos com um esquema que recusa campos desconhecidos.

#### Scenario: Ferramentas oferecidas
- **WHEN** um cliente lista as ferramentas do servidor
- **THEN** recebe só as seis, cada uma com descrição e esquema de argumentos

#### Scenario: Nenhuma escrita
- **WHEN** um cliente chama as seis ferramentas com quaisquer argumentos válidos
- **THEN** a contagem de nós e arestas do grafo, os documentos dos índices e os arquivos de propostas, casos e ontologia continuam iguais

### Requirement: Proposta escolhida por quem opera o servidor
O servidor SHALL poder ser iniciado com uma proposta em teste, inclusive uma proposta de edição. Com ela, todas as ferramentas MUST enxergar os dados em teste dessa proposta ou a ontologia editada; sem ela, só os dados definitivos. A proposta MUST NOT ser argumento de nenhuma ferramenta.

#### Scenario: Servidor sem proposta
- **WHEN** a relação de identidade só existe como dado em teste e o servidor foi iniciado sem proposta
- **THEN** o salto de identidade da travessia vem vazio

#### Scenario: Servidor com a proposta
- **WHEN** o servidor foi iniciado com a proposta que recria a relação de identidade
- **THEN** o salto de identidade e o de alcance trazem os IDs do gabarito

#### Scenario: Cliente tenta escolher a proposta
- **WHEN** um cliente envia um argumento de proposta numa chamada de ferramenta
- **THEN** a chamada é recusada como argumento inválido e nada é consultado

## ADDED Requirements

### Requirement: Caminhos de ataque pelo MCP
A ferramenta `attack_paths` SHALL devolver, no instante pedido, os caminhos da internet até os potes de ouro em ordem de prioridade, no máximo 10, com o total. Com uma lista de 1 a 50 IDs, só os caminhos que passam por eles; com `null`, os de maior prioridade. O filtro opcional por pote de ouro SHALL valer como na tela de caminhos.

#### Scenario: Caminhos de um recurso do alerta
- **WHEN** o cliente pede os caminhos que passam pelo `api-checkout` de produção às 03:12 de 20/11/2026
- **THEN** recebe os caminhos do gabarito que passam por ele, com os passos, os achados que os tornam exploráveis, os fatores e o total

#### Scenario: Caminhos de maior prioridade
- **WHEN** o cliente pede os caminhos sem entidades no mesmo instante
- **THEN** recebe os 6 caminhos do gabarito, do de maior prioridade para o de menor

### Requirement: Sugestões de potes de ouro pelo MCP
A ferramenta `crown_jewel_suggestions` SHALL devolver, no instante pedido, os bancos e buckets sem pote de ouro com os sinais e a evidência de cada um, na mesma ordem do portal, no máximo 20, com o total. Ela MUST NOT criar proposta nem devolver o rascunho da declaração.

#### Scenario: Sugestões do cenário
- **WHEN** o cliente pede as sugestões às 03:12 de 20/11/2026 com limite 2
- **THEN** recebe `db-pagamentos-dev` e `db-rotas` com os sinais, e o total 5

#### Scenario: Pote declarado numa proposta
- **WHEN** o servidor foi iniciado com uma proposta de edição que declara o `etiquetas-logistica` como pote de ouro
- **THEN** o `etiquetas-logistica` não aparece entre as sugestões

### Requirement: Triagem pelos padrões
As instruções do servidor SHALL dizer que a triagem de um observável é feita pelo padrão `TRIAGEM-*` do tipo dele, listado em `list_patterns` e percorrido com `traverse`. O servidor MUST NOT chamar nenhum modelo de linguagem.

#### Scenario: Triagem de uma identidade
- **WHEN** o cliente lista os padrões e percorre o `TRIAGEM-IDENTIDADE` a partir da `api-checkout-role`
- **THEN** recebe os saltos do gabarito da triagem de identidade
