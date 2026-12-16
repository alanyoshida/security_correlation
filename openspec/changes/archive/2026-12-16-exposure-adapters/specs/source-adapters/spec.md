## ADDED Requirements

### Requirement: Entidade fixa
Uma entidade de um adaptador SHALL poder declarar `fixed` com um ID, no lugar de `field` e de `normalization`. A entidade MUST resolver sempre para o nó com esse ID, em todo documento. O tipo MUST ter a chave fixa (`key: fixed_id`), como `Internet`. Se o nó não existir, a carga MUST criá-lo, com o ID como nome.

#### Scenario: A internet como origem
- **WHEN** o adaptador `cloud_exposure` declara a entidade `internet` com `type: Internet` e `fixed: internet`
- **THEN** toda aresta da regra que parte dela sai do nó `internet`, e o grafo tem um só nó `Internet`

#### Scenario: Tipo sem chave fixa
- **WHEN** uma entidade com `fixed` declara o tipo `Workload`
- **THEN** o validador falha e informa o arquivo, a entidade e os tipos aceitos

### Requirement: Entidade criada a partir do documento
Uma entidade SHALL poder declarar `create` para um nó que só a fonte conhece, com `attributes`: cada atributo do nó com o campo bruto de onde vem, ou com um mapa de valores. O ID do nó MUST ser o valor do campo da entidade, e o nó MUST levar a fonte (`source`) e os atributos lidos. Um atributo obrigatório que falte MUST deixar a entidade pendente com o motivo `missing_attribute`.

Cada entidade MUST declarar exatamente uma das formas: `normalization`, `address`, `fixed` ou `create`.

#### Scenario: Load balancer criado pela fonte
- **WHEN** um documento de `cloud_exposure` traz o load balancer `lb-api-checkout`, com o ARN, o `kind` `load_balancer` e a conta
- **THEN** a carga cria o nó `EntryPoint` com esse ARN, o `kind` e a fonte `cloud_exposure`

#### Scenario: Valor fora do enum
- **WHEN** o mapa de valores leva o tipo bruto `application` para `load_balancer`, e um documento traz `network`, fora do mapa
- **THEN** a entidade fica sem correspondência, pendente com o motivo `missing_attribute`

#### Scenario: Duas formas na mesma entidade
- **WHEN** uma entidade declara `create` e `normalization`
- **THEN** o validador falha e informa o arquivo e a entidade

#### Scenario: Atributo que o tipo não tem
- **WHEN** `create.attributes` cita `region`, e o tipo `EntryPoint` não tem esse atributo
- **THEN** o validador falha e informa o arquivo, a entidade e o atributo

### Requirement: Nós criados saem com a fonte
Ao reprocessar a fonte, um nó criado por ela que não veio em nenhum documento MUST ser apagado, com as suas arestas. Um nó com o mesmo ID que já existe por outra fonte MUST NOT ser sobrescrito: a entidade resolve para ele.

#### Scenario: Load balancer que sumiu da fonte
- **WHEN** a fonte `cloud_exposure` é reprocessada sem o documento do `lb-api-checkout-dev`
- **THEN** o nó desse load balancer e as suas arestas saem do grafo

#### Scenario: Nó que já existe
- **WHEN** a entidade criada tem o ID de um nó que veio do inventário
- **THEN** a entidade resolve para esse nó, e os atributos dele não mudam

### Requirement: Fim da validade e atributos na regra
Uma regra de relação SHALL poder declarar:
- `until`: o campo bruto com o fim da validade da aresta. Um documento sem o campo, ou com ele vazio, cria uma aresta em vigor;
- `attributes` da regra: cada propriedade da aresta com o campo bruto de onde vem.

O validador MUST recusar uma propriedade que não seja atributo da relação na ontologia. As propriedades MUST NOT substituir `source`, `since`, `until`, `rule` nem `ontology_version`.

#### Scenario: Exposição encerrada pela fonte
- **WHEN** o documento do load balancer de desenvolvimento traz `rule_removed_at` igual a `2026-11-15T00:00:00Z`, e a regra declara `until: rule_removed_at`
- **THEN** a aresta `EXPOSES` tem `until` igual a `2026-11-15T00:00:00Z` e não vale às 03:12 de 2026-11-20

#### Scenario: Porta, protocolo e regra na aresta
- **WHEN** a regra declara `attributes: {port: from_port, protocol: ip_protocol, opened_by: group_id}`
- **THEN** a aresta `EXPOSES` tem a porta, o protocolo e o ID do security group do documento

#### Scenario: Propriedade que a relação não tem
- **WHEN** a regra de `ROUTES_TO` declara `attributes: {port: port}`, e `ROUTES_TO` não tem o atributo `port`
- **THEN** o validador falha e informa o arquivo, a regra e a propriedade
