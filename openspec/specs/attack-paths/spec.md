# attack-paths Specification

## Purpose
Mostra por onde um atacante sai da internet e chega a um pote de ouro: a porta de entrada, o recurso explorável, a identidade e o acesso. Cada caminho tem uma nota que explica a prioridade.

## Requirements

### Requirement: Caminho da internet ao pote de ouro
Um caminho de ataque SHALL ser uma cadeia de arestas em vigor no horário pedido:

1. começa no nó `internet`;
2. passa por `EXPOSES` e, se houver, por `ROUTES_TO`, até um recurso;
3. segue por `USES_IDENTITY`, zero ou mais `CAN_ASSUME` (no máximo 3) e `ACCESSES`;
4. termina num recurso designado por um pote de ouro da ontologia em uso.

Um `DataStore` exposto direto e designado SHALL ser um caminho de um passo.

#### Scenario: Caminho do cenário
- **WHEN** a pessoa pede os caminhos no horário do alerta
- **THEN** aparece `internet → load balancer → api-checkout → api-checkout-role → db-pagamentos`, com cada aresta e a fonte dela

#### Scenario: Bucket público designado
- **WHEN** o bucket designado está exposto direto
- **THEN** aparece o caminho de um passo `internet → bucket`

#### Scenario: Recurso de desenvolvimento não entra
- **WHEN** o `api-checkout` de desenvolvimento não tem exposição
- **THEN** nenhum caminho passa por ele

### Requirement: Forma do caminho num padrão
A forma do caminho SHALL ser definida por um padrão de investigação da COGL, que muda por proposta de edição e é testável por casos como os outros. Uma edição em teste do padrão ou dos potes de ouro SHALL valer nos caminhos quando escolhida.

#### Scenario: Padrão na lista
- **WHEN** a pessoa abre a tela de travessia
- **THEN** o padrão dos caminhos de ataque aparece na lista e começa em `Internet`

### Requirement: Explorabilidade pelos fatos
Cada recurso do caminho entre a entrada e a identidade SHALL ser marcado como explorável quando ele, a imagem que roda ou o repositório dela tiver um achado aberto com exploit público ou de severidade crítica. O caminho MUST citar os achados que o tornam explorável.

Um caminho sem recurso explorável SHALL aparecer como potencial, com nota menor, e não pode ser escondido.

#### Scenario: RCE com exploit público
- **WHEN** o repositório do `api-checkout` tem a dependência com execução remota de código e exploit público
- **THEN** o caminho aparece como explorável, citando esse achado

#### Scenario: Caminho potencial
- **WHEN** o recurso exposto não tem achado explorável aberto
- **THEN** o caminho aparece como potencial, com a nota mais baixa e o motivo

### Requirement: Nota explicada
Cada caminho SHALL ter uma nota de 0 a 100, calculada de quatro fatores:

- a exposição;
- a explorabilidade;
- o impacto do pote de ouro;
- o nível de acesso da última aresta (leitura, escrita ou administração).

Os pesos MUST vir de um arquivo de configuração. O portal MUST mostrar o valor de cada fator ao lado da nota. Os caminhos SHALL vir ordenados pela nota.

#### Scenario: Ordem
- **WHEN** há o caminho explorável até `db-pagamentos` e um caminho potencial até outro recurso designado
- **THEN** o explorável vem primeiro, e cada um mostra os quatro fatores

### Requirement: Tela de caminhos de ataque
O portal SHALL ter uma tela "Caminhos de ataque", para o papel leitor ou acima, com:

- a lista ordenada;
- o filtro por pote de ouro, pelo horário e pela proposta em teste;
- cada caminho como cadeia e como grafo;
- a lista dos potes de ouro declarados.

A consulta MUST ser só de leitura, e o número de caminhos devolvidos MUST ter limite, com o total informado.

#### Scenario: Filtro por pote de ouro
- **WHEN** a pessoa filtra por "Dados de cartão"
- **THEN** só aparecem os caminhos que terminam em recursos designados por ele

#### Scenario: Muitos caminhos
- **WHEN** há mais caminhos que o limite
- **THEN** a tela mostra os de nota mais alta e diz quantos ficaram de fora

### Requirement: Caminhos na triagem
A triagem de um alerta SHALL incluir, calculados pelo servidor, os caminhos de ataque que passam pelo recurso do alerta ou pela identidade dele. Um caminho que só termina num recurso que essa identidade também alcança MUST NOT entrar, porque não passa pelo alerta. O agente de triagem SHALL ter uma ferramenta somente leitura que devolve os caminhos que passam por uma entidade. Essa ferramenta MUST NOT aparecer no servidor MCP nesta mudança.

#### Scenario: Alerta no api-checkout
- **WHEN** a triagem do IP do cenário termina
- **THEN** o relatório traz os dois caminhos que passam pelo `api-checkout`, o primeiro até `db-pagamentos` com a nota e os fatores, sem os caminhos do bastion, e a tela os mostra na triagem com um link para a tela de caminhos
