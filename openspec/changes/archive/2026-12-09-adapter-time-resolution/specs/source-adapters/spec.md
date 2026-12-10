## ADDED Requirements

### Requirement: Resolução por endereço e instante
Uma entidade de um adaptador SHALL poder declarar `address` no lugar de `normalization`. O bloco traz:
- `network`: o campo do documento com a rede;
- `at`: o campo do documento com o instante.

O valor do campo da entidade é um IP. A entidade MUST resolver para o recurso que tinha o endereço `<rede>/<ip>` no instante do documento: uma aresta `HAS_ADDRESS` com `since` até o instante e `until` vazio ou depois dele. A resolução MUST NOT ligar o documento a quem teve o endereço antes ou depois.

#### Scenario: Mesmo IP em dois horários
- **WHEN** o IP `10.20.3.17` da `vpc-pagamentos-prod` era do `api-checkout` até as 06:00 e é do `api-antifraude` desde então, e dois documentos citam esse IP, às 03:05 e às 10:00
- **THEN** o primeiro resolve para o `api-checkout`, e o segundo para o `api-antifraude`

### Requirement: Endereço sem dono no instante
Quando ninguém tinha o endereço no instante do documento, a entidade MUST ficar sem correspondência, e o valor MUST ficar pendente:
- com o motivo `no_holder`, se o endereço é conhecido no grafo ou é interno;
- com o motivo `unmatched`, nos outros casos.

São internos os endereços privados, de loopback, de link local e de NAT de operadora. Os blocos de documentação, como `203.0.113.0/24`, não são.

#### Scenario: Endereço interno sem dono no instante
- **WHEN** um documento cita `10.0.0.200`, que nenhum recurso tinha naquele instante
- **THEN** a entidade fica sem correspondência, e o valor aparece pendente com o motivo `no_holder`

#### Scenario: Entidade com as duas formas
- **WHEN** uma entidade declara `address` e `normalization`
- **THEN** o validador falha e informa o arquivo e a entidade

#### Scenario: Tipo que não tem endereço
- **WHEN** uma entidade com `address` declara um tipo que não é origem de `HAS_ADDRESS`, como `Identity`
- **THEN** o validador falha e informa o arquivo, a entidade e os tipos aceitos

### Requirement: Nó externo para endereço de fora
O bloco `address` SHALL poder declarar `external` com um tipo da ontologia guardado no grafo. Quando o IP não é interno e nenhum recurso conhecido tem o endereço, a entidade MUST resolver para um nó desse tipo, com o ID `external:<ip>` e o IP como nome e valor. A carga cria o nó se ele não existe.

O nó MUST existir no grafo só enquanto alguma aresta chega a ele. Ao reprocessar a fonte, um nó externo que ficou sem arestas MUST ser apagado.

#### Scenario: Destino na internet
- **WHEN** um documento cita o destino `203.0.113.50`, e a entidade declara `external: ExternalEndpoint`
- **THEN** a entidade resolve para `external:203.0.113.50`, do tipo `ExternalEndpoint`

#### Scenario: Destino interno desconhecido
- **WHEN** um documento cita o destino `10.0.0.200`, e a entidade declara `external`
- **THEN** a entidade não vira nó externo: fica pendente com o motivo `no_holder`

#### Scenario: Tipo externo fora do grafo
- **WHEN** `external` cita um tipo guardado só no Elasticsearch
- **THEN** o validador falha e informa o arquivo, a entidade e o tipo

### Requirement: Arestas resumidas
Uma regra de relação SHALL poder declarar `summary`, e então cria uma aresta por grupo de origem, destino e valores de `by`, e não uma por documento. Cada aresta resumida MUST levar `since` (o menor instante), `until` (o maior valor do campo de `until`), a contagem (no nome de `count`), as somas de `sum`, os valores de `by`, `source`, `rule` e `ontology_version`. O validador MUST recusar `summary` sem `by` ou sem `count`.

#### Scenario: Três fluxos numa conexão
- **WHEN** o `api-checkout` tem três documentos para `203.0.113.50`, porta 443, protocolo `tcp`, entre 02:50 e 03:20, e a regra declara `summary` com `by: {port: dst_port, protocol: protocol}`, `count: flows` e `sum: {bytes: bytes}`
- **THEN** existe uma aresta só, com `flows` igual a 3, os bytes somados, `since` às 02:50, `until` às 03:20 e `port` igual a `443`

#### Scenario: Porta diferente, aresta diferente
- **WHEN** o mesmo par tem documentos para as portas 443 e 8443
- **THEN** existem duas arestas, uma por porta

### Requirement: Entidades e título no fato
O fato de um adaptador SHALL poder declarar:
- `links`: um campo do fato para cada nome local de entidade. A carga grava nesse campo o ID e o tipo da entidade resolvida, e não grava nada quando ela não resolveu.
- `title`: um modelo de título que cita campos brutos entre chaves, como `{src_ip} → {dst_ip}:{dst_port}/{protocol}`. Um campo ausente no documento vira texto vazio.

O validador MUST recusar um `links` que cite uma entidade não declarada no adaptador.

#### Scenario: Destino do fluxo no fato
- **WHEN** o adaptador `vpc_flow` declara `links: {destination: destination}`, e o destino resolve para `external:203.0.113.50`
- **THEN** o fato tem `destination.id` igual a `external:203.0.113.50` e `destination.type` igual a `ExternalEndpoint`

#### Scenario: Título montado
- **WHEN** o fato declara `title: "{src_ip} → {dst_ip}:{dst_port}/{protocol}"`
- **THEN** o título de um fluxo de `10.20.3.17` para `203.0.113.50:443` em `tcp` é `10.20.3.17 → 203.0.113.50:443/tcp`
