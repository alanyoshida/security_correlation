# api-calls Specification

## Purpose

Trazer as chamadas de gerenciamento da cloud (CloudTrail), como assumir role, criar chave e mudar política, para a investigação como fatos no Elasticsearch, ligados ao grafo pelos IDs do ator e do alvo, sem criar arestas.

## Requirements

### Requirement: Chamada de gerenciamento como fato
Cada evento de gerenciamento do CloudTrail SHALL virar um fato `ApiCall` no índice `api_calls`, com a ação, o serviço, o instante, a origem (IP e user agent), o resultado (`success` ou `failure`) e, quando há, o código do erro. A identidade que chamou SHALL ser o ator, e o primeiro recurso de `resources`, quando existe, SHALL ser o alvo. As chamadas de objeto do S3 MUST NOT virar `ApiCall`: elas continuam como `DataAccess`.

#### Scenario: Role assumida
- **WHEN** a carga lê um `AssumeRole` da `api-checkout-role` sobre a `conciliacao-cross-role`
- **THEN** existe um fato `ApiCall` com a ação `AssumeRole`, o serviço `sts.amazonaws.com`, o resultado `success`, a `api-checkout-role` como ator e a `conciliacao-cross-role` como alvo

#### Scenario: Chamada negada
- **WHEN** a carga lê um `CreateAccessKey` com o erro `AccessDenied`
- **THEN** o fato `ApiCall` tem o resultado `failure` e o erro `AccessDenied`

#### Scenario: Sem alvo
- **WHEN** o evento não traz `resources`, como um `GetCallerIdentity`
- **THEN** o fato existe, com o ator e sem alvo

### Requirement: Nenhuma aresta a partir das chamadas
As chamadas de gerenciamento MUST NOT criar arestas nem nós no grafo. Um ator ou alvo que o grafo não conhece SHALL ir para as pendências da carga, como nos acessos a dados.

#### Scenario: Grafo igual depois da carga
- **WHEN** a carga lê os eventos de gerenciamento do cenário sintético
- **THEN** o número de nós e arestas do grafo é o mesmo de sem eles

### Requirement: Chamadas nos padrões de identidade
Os padrões T1078, T1078.004 e TRIAGEM-IDENTIDADE SHALL trazer as chamadas feitas pela identidade no dia antes do alerta. O T1199 SHALL trazer também as chamadas cujo alvo é a identidade, ou seja, quem a assumiu.

#### Scenario: Quem assumiu a role de outra conta
- **WHEN** a investigação roda o T1199 a partir da `conciliacao-cross-role`, no instante do alerta do cenário
- **THEN** o salto de chamadas traz o `AssumeRole` da `api-checkout-role`

#### Scenario: Chave criada pelo usuário
- **WHEN** a investigação roda o T1078 a partir do `ana.exemplo`, no instante do alerta do cenário
- **THEN** o salto de chamadas traz o `CreateAccessKey`

### Requirement: Busca de chamadas pelo agente
A busca de fatos do agente SHALL aceitar o índice `api_calls`, com os campos da ação, do serviço, do resultado, do ator e do alvo descritos na ferramenta.

#### Scenario: Contar chamadas negadas de uma identidade
- **WHEN** o agente agrega o índice `api_calls` por resultado, filtrando pelo ator
- **THEN** vem a contagem de `success` e de `failure`, com o total real
