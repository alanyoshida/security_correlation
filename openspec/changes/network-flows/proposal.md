# Proposal

## Why

O grafo responde "quem é este recurso e o que ele alcança", mas não "com quem ele falou". Na verificação com o modelo real, o agente apontou essa lacuna duas vezes: na triagem ("a ontologia não representa conexões de rede nem destinos externos") e na pergunta "para quais destinos externos o api-checkout se conectou?". Num alerta de comando e controle (T1071), o destino da conexão é justamente o que se investiga. É o item R8 do roadmap.

## What Changes

- **Fluxos de rede como fatos.** Cada registro de fluxo (como os do VPC Flow Logs) vira um fato `NetworkFlow` no índice novo `flows`, com:
  - a origem e o destino (IP, porta e protocolo);
  - os bytes e os pacotes;
  - o início e o fim;
  - o recurso de origem e, quando é interno, o de destino.

  O alvo do fato é o recurso que tinha o IP de origem **naquele instante**, pelo `HAS_ADDRESS` com vigência, o mesmo raciocínio da travessia.
- **Destinos externos e conexões no grafo:**
  - um destino fora das redes conhecidas vira um nó `ExternalEndpoint` (`external:<ip>`);
  - a carga resume os fluxos em arestas `CONNECTS_TO`, de `Resource` para `Resource` ou para `ExternalEndpoint`, uma por origem, destino, porta e protocolo, com `since` (o primeiro fluxo), `until` (o último), os bytes somados e a contagem. A aresta tem fonte e vigência como as outras, então o filtro de tempo vale.
- **A carga dos fluxos é uma etapa própria** (`context/flows.py`), não um adaptador da COGL. Os adaptadores resolvem a entidade por um campo e uma chave, sem tempo, e um fluxo precisa do recurso que tinha o IP no instante dele. Ensinar isso à linguagem fica registrado no roadmap.
- **Padrões:** `TRIAGEM-IP` e `TRIAGEM-RECURSO` ganham o salto `connections` (`CONNECTS_TO`: com quem o recurso falou no período) e o grupo de fatos `flows`. O `T1071` fica como está nesta change: mudar os saltos dele mudaria o resultado do caso salvo (`case-6a57552ed9`), e isso deve passar por uma proposta de edição testada contra o caso.
- **Dados sintéticos:**
  - um registro bruto de fluxos (`raw/vpc_flow.json`);
  - o `api-checkout` falando com um destino externo de teste (`203.0.113.50`, da faixa reservada para documentação) na porta 443 em volta do horário do alerta (o C2 do cenário);
  - fluxos internos normais (o `api-checkout` com o `db-pagamentos` na 5432);
  - um fluxo de outro recurso que usou o mesmo IP em outro horário, como armadilha do tempo;
  - a resposta esperada.
- **O agente de investigação** passa a buscar no índice `flows` com a mesma lista fechada, e a ver `CONNECTS_TO` no Cypher.

Fora do escopo:
- fontes reais de fluxo (VPC Flow Logs da AWS, logs de firewall do GCP), que vêm num adaptador por fonte com dados reais e aval da segurança;
- movimento lateral nos caminhos de ataque (o salto de um recurso explorável para outro por `CONNECTS_TO`), que fica para uma change seguinte, já com o dado;
- DNS e reputação de destinos.

## Capabilities

### New Capabilities

- `network-flows`: os fluxos como fatos, os destinos externos e as conexões resumidas no grafo, com a resolução da origem pelo IP no instante do fluxo.

### Modified Capabilities

Nenhuma no nível das specs. Os padrões, a travessia e o agente ganham dados novos sem mudar os requisitos deles.

## Impact

- **Ontologia:** o tipo `ExternalEndpoint`, o tipo de fato `NetworkFlow` (índice `flows`) e as relações `CONNECTS_TO` (grafo) e `FLOWS_FROM` (fato para o recurso de origem).
- **Código novo:** `context/flows.py` (resolução, fatos, resumo); `context/load.py` chama a etapa.
- **Gerador:** fluxos sintéticos e a resposta esperada.
- **Padrões:** `TRIAGEM-IP` e `TRIAGEM-RECURSO`.
- **Agente:** `flows` entra na lista de índices de `search_facts_query`.
- **Testes:**
  - a resolução pelo instante, com a armadilha;
  - o resumo em arestas;
  - os padrões;
  - o agente buscando fluxos.
