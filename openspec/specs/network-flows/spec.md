# network-flows Specification

## Purpose
Mostra com quem cada recurso falou pela rede: os fluxos como fatos, os destinos fora das redes conhecidas e as conexões resumidas no grafo, com a origem resolvida pelo IP no instante de cada fluxo.

## Requirements

### Requirement: Fluxo como fato
Cada registro de fluxo SHALL virar um fato `NetworkFlow` no índice `flows`, com:
- a origem e o destino (IP e porta);
- o protocolo;
- os bytes e os pacotes;
- o início e o fim;
- a fonte;
- o recurso de origem como alvo.

Quando o destino é um recurso conhecido, o fato SHALL trazer também o ID dele.

#### Scenario: Fluxo do api-checkout
- **WHEN** a carga lê um fluxo de `10.20.3.17` na `vpc-pagamentos-prod` para `203.0.113.50:443` às 03:05 do dia do alerta
- **THEN** existe um fato `NetworkFlow` com o `api-checkout` de produção como alvo e o destino `203.0.113.50`

### Requirement: Origem pelo IP no instante do fluxo
A origem de um fluxo MUST ser o recurso que tinha o IP de origem, na rede do registro, no instante do início do fluxo, pelo `HAS_ADDRESS` em vigor. Um fluxo sem recurso naquele instante MUST ficar sem alvo e entrar nas pendências da carga, na fonte `vpc_flow`, no campo do IP de origem, com o motivo `no_holder` ou `unmatched`. Ele MUST NOT ser ligado a quem teve o IP antes ou depois.

#### Scenario: Mesmo IP, outro horário
- **WHEN** um fluxo de `10.20.3.17` acontece às 10:00 do dia do alerta, quando o IP já era do `api-antifraude`
- **THEN** o alvo do fato é o `api-antifraude`, e não o `api-checkout`

#### Scenario: Fluxo sem origem
- **WHEN** um fluxo sai de um IP interno que nenhum recurso tinha no início do fluxo
- **THEN** o fato fica sem alvo, e o IP aparece nas pendências da carga como `vpc_flow` com o motivo `no_holder`

### Requirement: Destinos externos e conexões resumidas
Um destino fora das redes conhecidas SHALL virar um nó `ExternalEndpoint`. A carga SHALL resumir os fluxos em arestas `CONNECTS_TO`, uma por origem, destino, porta e protocolo, com:
- `since` (o primeiro fluxo) e `until` (o último);
- os bytes somados;
- a contagem de fluxos;
- a fonte.

#### Scenario: Conexão resumida
- **WHEN** o `api-checkout` tem três fluxos para `203.0.113.50:443` entre 02:50 e 03:20
- **THEN** existe uma aresta `CONNECTS_TO` do `api-checkout` para `external:203.0.113.50`, com a contagem 3, os bytes somados, `since` às 02:50 e `until` às 03:20

### Requirement: Fluxos na investigação
Os padrões de triagem SHALL trazer as conexões do recurso no período (o salto `connections`) e os fluxos dele (o grupo `flows`). A busca no Elasticsearch do agente de investigação SHALL aceitar o índice `flows`.

#### Scenario: Triagem mostra o destino
- **WHEN** a triagem do IP do cenário roda no horário do alerta
- **THEN** o salto `connections` alcança `external:203.0.113.50`, e o grupo `flows` traz os fluxos do `api-checkout`, com o total

#### Scenario: Pergunta ao agente
- **WHEN** a pessoa pergunta ao agente para quais destinos externos o `api-checkout` se conectou
- **THEN** ele consegue responder pelos fluxos ou pelas arestas `CONNECTS_TO`, em vez de declarar falta de modelo

### Requirement: Fluxos por adaptador declarado
Os fluxos de rede SHALL entrar pela carga comum, pelo adaptador `vpc_flow` em `ontology/adapters/`, sem código próprio da fonte. Ele declara a origem e o destino por endereço e instante, o destino de fora como `ExternalEndpoint` e as arestas `CONNECTS_TO` resumidas por porta e protocolo. A fonte SHALL aparecer no editor do portal, só para leitura, ser reprocessada sozinha e aceitar dados em teste numa proposta, como as outras.

#### Scenario: Reprocessar só os fluxos
- **WHEN** a fonte `vpc_flow` é reprocessada sozinha
- **THEN** as arestas `CONNECTS_TO` e os fatos da fonte são refeitos, os nós externos que ficaram sem aresta saem do grafo, e as outras fontes não mudam

#### Scenario: Adaptador no editor
- **WHEN** a pessoa abre a lista de adaptadores no editor do portal
- **THEN** `vpc_flow` aparece ao lado dos outros adaptadores, só para leitura, e o validador aceita o arquivo

### Requirement: Mesma carga de fluxos de antes
No cenário sintético, os fatos `NetworkFlow`, os nós `ExternalEndpoint` e as arestas `CONNECTS_TO` carregados pelo adaptador MUST ficar iguais aos da carga por código: mesmas contagens, mesmos alvos, mesmos destinos e mesmos valores nas arestas.

#### Scenario: Mesma carga do cenário
- **WHEN** o cenário sintético é carregado com o adaptador `vpc_flow`
- **THEN** os fluxos do `api-checkout` para `203.0.113.50:443` formam uma aresta `CONNECTS_TO` com a contagem, os bytes, o `since` e o `until` do gabarito, e o índice `flows` tem um fato por registro
