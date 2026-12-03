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
A origem de um fluxo MUST ser o recurso que tinha o IP de origem, na rede do registro, no instante do início do fluxo, pelo `HAS_ADDRESS` em vigor. Um fluxo sem recurso naquele instante MUST ficar sem alvo e ser contado no resumo da carga. Ele MUST NOT ser ligado a quem teve o IP antes ou depois.

#### Scenario: Mesmo IP, outro horário
- **WHEN** um fluxo de `10.20.3.17` acontece às 10:00 do dia do alerta, quando o IP já era do `api-antifraude`
- **THEN** o alvo do fato é o `api-antifraude`, e não o `api-checkout`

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
