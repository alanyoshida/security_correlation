# result-graph Specification

## Purpose
Mostra junto de cada resposta do agente de investigação o grafo do que ele encontrou, montado pelo servidor a partir dos dados, com os fatos como nós. A pessoa pode expandir o grafo nó a nó para continuar explorando.

## Requirements

### Requirement: Grafo escolhido pelo agente, montado pelo servidor
O agente SHALL poder pedir um ou mais grafos para a resposta, cada um com um título e os IDs das entidades e dos fatos que o compõem. O servidor SHALL montar cada grafo:

- busca os nós pelo ID;
- completa as arestas do grafo entre eles, em vigor no horário da sessão e com a proposta da sessão;
- liga cada fato pedido aos seus alvos, por arestas marcadas como fato.

#### Scenario: Service accounts de um recurso
- **WHEN** a pessoa pergunta quais service accounts o `api-checkout` de produção usa e o agente pede o grafo com o recurso e a identidade
- **THEN** a resposta mostra o recurso e a `api-checkout-role` ligados por `USES_IDENTITY`, com a fonte da aresta

#### Scenario: Vulnerabilidades de um recurso
- **WHEN** a pessoa pergunta quais vulnerabilidades o repositório do `api-checkout` tem e o agente pede o grafo com o repositório e os achados
- **THEN** a resposta mostra o repositório e os achados como nós de fato, com a severidade, ligados por arestas `AFFECTS` tracejadas

### Requirement: Tamanho do grafo
Cada grafo MUST ter no máximo 150 nós. Quando o pedido passar disso, o grafo SHALL dizer quantos nós ficaram de fora, para o agente e na tela.

#### Scenario: Pedido grande
- **WHEN** o agente pede um grafo com 180 IDs
- **THEN** o grafo tem 150 nós e diz que 30 ficaram de fora

### Requirement: Só entra o que veio dos dados
Um ID pedido para o grafo que nenhuma ferramenta da sessão devolveu MUST ser recusado, e o agente recebe a lista dos recusados.

#### Scenario: ID não devolvido
- **WHEN** o agente pede um grafo com um ID que nenhuma ferramenta devolveu
- **THEN** esse ID não entra, e o agente recebe a recusa

### Requirement: Fatos como nós
Achados, incidentes e riscos SHALL aparecer no grafo como nós de tipo fato, com:
- o ID;
- o título;
- a severidade, quando houver;
- o estado.

A aresta até o alvo usa a relação da ontologia (`AFFECTS`, `INVOLVES`, `REFERS_TO`) e MUST ser visualmente distinta das arestas do grafo, porque vem do Elasticsearch.

#### Scenario: Incidente ligado ao recurso
- **WHEN** o grafo pedido inclui o `INC-SYNT-0001` e o `api-checkout`
- **THEN** o incidente aparece como nó de fato, ligado ao recurso por `INVOLVES` tracejada

### Requirement: Grafo explorável
Na tela, clicar num nó do grafo da resposta SHALL expandir os vizinhos dele, com o horário e a proposta da sessão, mostrando "N de M" e o filtro por relação quando passa do limite. Num nó de entidade, a pessoa SHALL poder trazer também os fatos dele, com o total de cada tipo; num nó de fato, aparecem os alvos. A expansão MUST ir direto à API do portal, sem chamar o agente.

#### Scenario: Expandir a identidade
- **WHEN** a pessoa clica na `api-checkout-role` no grafo da resposta
- **THEN** aparecem as identidades que ela assume e os recursos que ela acessa, sem nova chamada ao agente

#### Scenario: Fatos de um recurso
- **WHEN** a pessoa pede os fatos do `api-checkout` no grafo
- **THEN** aparecem os achados abertos, os incidentes e os riscos ligados a ele, como nós de fato

### Requirement: Perguntar sobre um nó
Cada nó do grafo SHALL ter a ação "perguntar sobre este nó", que preenche a próxima mensagem da sessão com a referência ao nó (tipo, nome e ID), para o agente continuar a partir dele.

#### Scenario: Continuar a partir de um nó
- **WHEN** a pessoa expande o grafo até o `logs-centralizados` e escolhe "perguntar sobre este nó"
- **THEN** a caixa de mensagem traz a referência ao bucket, e a próxima resposta trata dele

### Requirement: Acessos observados no grafo da resposta
No grafo explorável da resposta do agente, o menu de um nó de recurso de dados ou de identidade SHALL ter a ação "Ver acessos observados". Ela traz os acessos observados na janela de 1 dia que termina no instante da sessão, com a proposta da sessão.

O resultado SHALL usar:
- o mesmo estilo e o mesmo detalhe de aresta da tela Grafo;
- o mesmo resumo por marcação e "N de M".

A ação MUST ir direto à API do portal, sem chamar o agente, e MUST NOT mudar o que o agente sabe da sessão.

#### Scenario: Acessos do bucket a partir da resposta
- **WHEN** a resposta do agente mostra o `comprovantes-pagamentos` e a pessoa escolhe "Ver acessos observados" numa sessão às 03:12 do dia do alerta
- **THEN** aparecem as arestas `ACCESSED` da `api-checkout-role` e da `worker-conciliacao-role`, sem nova chamada ao agente

#### Scenario: Nó de fato
- **WHEN** a pessoa abre o menu de um nó de fato
- **THEN** a ação de acessos observados não aparece
