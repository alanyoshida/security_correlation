# source-adapters Specification

## Purpose

Traduz cada fonte bruta para tipos, IDs canônicos e relações da ontologia por meio de um arquivo declarativo por fonte, para que incluir ou corrigir uma fonte não exija código novo.

## Requirements

### Requirement: Adaptador declarado por fonte
Cada fonte bruta SHALL ter um arquivo de adaptador versionado no git que declare o índice de origem, os campos que identificam entidades (campo, tipo da ontologia, normalização) e as regras de relação (campo de origem, relação, campo de destino). O adaptador MUST usar só tipos e relações que existem na ontologia.

#### Scenario: Adaptador válido
- **WHEN** o validador roda sobre um adaptador que só cita tipos e relações da ontologia
- **THEN** o validador passa sem erro

#### Scenario: Adaptador cita tipo inexistente
- **WHEN** um adaptador declara um campo mapeado para um tipo que não existe na ontologia
- **THEN** o validador falha e informa o arquivo, o campo e o tipo desconhecido

#### Scenario: Relação incompatível com os tipos
- **WHEN** uma regra de relação liga campos cujos tipos não são aceitos pelos lados `de` e `para` da relação
- **THEN** o validador falha e informa a regra e os tipos esperados

### Requirement: Normalizações declaradas e finitas
As normalizações que um adaptador pode usar SHALL vir de uma lista fechada e documentada (por exemplo, minúsculas, sufixo de ARN, URL de repositório canônica, prefixo de projeto), e cada uma MUST ser determinística.

#### Scenario: Normalização conhecida
- **WHEN** um adaptador mapeia `asset.cloud.instance_id` com a normalização de ID de instância para ARN
- **THEN** a carga produz o ARN canônico do recurso a partir do valor bruto

#### Scenario: Normalização desconhecida
- **WHEN** um adaptador declara uma normalização fora da lista
- **THEN** o validador falha e informa a normalização desconhecida

### Requirement: Carga aplica adaptadores sem código por fonte
A carga SHALL ler os documentos brutos de cada fonte com adaptador e produzir o alvo canônico de cada fato e as arestas declaradas, sem código específico de fonte.

#### Scenario: Fato bruto ganha alvo canônico
- **WHEN** um achado bruto do Snyk traz `project.name` igual a `org-sintetica/api-checkout` e o adaptador mapeia esse campo para `Repository`
- **THEN** o fato carregado tem `context.target.id` igual à URL canônica do repositório e herda a BU dele

#### Scenario: Valor sem correspondência
- **WHEN** o valor normalizado de um campo mapeado não corresponde a nenhuma entidade do grafo
- **THEN** o documento é carregado sem alvo e o caso entra na lista de pendências com a fonte, o campo e o valor

### Requirement: Arestas de adaptador são rastreáveis
Toda aresta criada por regra de adaptador SHALL levar `source`, `since`, a identificação da regra que a criou e a versão da ontologia em vigor na carga.

#### Scenario: Aresta com origem
- **WHEN** a carga cria uma aresta a partir de uma regra de adaptador
- **THEN** a aresta tem `source` igual à fonte do adaptador, `rule` igual ao identificador da regra e `ontology_version` igual à versão carregada

#### Scenario: Desfazer uma regra
- **WHEN** uma regra é retirada do adaptador e a carga roda de novo
- **THEN** nenhuma aresta com aquela `rule` continua no grafo

### Requirement: Desambiguação pelo escopo
Uma entidade de um adaptador SHALL poder declarar `scope`: o campo do documento com a conta ou o projeto, a normalização do valor e a chave do escopo. Quando o documento traz esse campo, a entidade MUST resolver só para candidatos localizados (`LOCATED_IN`) num escopo cuja chave casa com o valor. Um candidato único fora desse escopo MUST NOT virar alvo: o valor fica pendente com o motivo `out_of_scope`. Sem o campo no documento, a resolução é a de antes.

#### Scenario: Mesmo nome de VM em dois projetos
- **WHEN** um achado do Tenable cita a VM `worker-01`, que existe nos projetos `a` e `b`, e traz `cloud.account.id: b`
- **THEN** o achado tem como alvo a VM do projeto `b`

#### Scenario: Candidato único noutro escopo
- **WHEN** o documento cita uma VM que só existe no projeto `a`, mas traz `cloud.account.id: b`
- **THEN** o achado fica sem alvo, e o valor aparece pendente como `out_of_scope`

#### Scenario: Documento sem o campo de escopo
- **WHEN** o documento não traz `cloud.account.id`
- **THEN** a entidade resolve como antes da declaração

### Requirement: Escopo conferido pelo validador
O validador SHALL recusar um `scope` cuja normalização ou chave não estejam na lista fechada, ou declarado numa entidade de um tipo que não aceita `LOCATED_IN`.

#### Scenario: Chave desconhecida
- **WHEN** um adaptador declara `scope: {field: cloud.account.id, value: identity, key: arn_suffix}` e `arn_suffix` não é uma chave da lista
- **THEN** o validador falha, informando o arquivo, a entidade e a chave

### Requirement: Ator do fato no adaptador
O fato de um adaptador SHALL poder declarar `actor`, o nome local da entidade que agiu. A carga SHALL gravar o ID, o tipo e o nome dela em `context.actor`, como faz com o alvo em `context.target`. Um ator sem correspondência SHALL entrar nas pendências como um alvo sem correspondência. O validador MUST recusar um ator que não seja uma entidade declarada no adaptador.

#### Scenario: Evento do CloudTrail com ator
- **WHEN** o adaptador `cloudtrail_data` declara `actor: identity` e um evento traz o ARN da `worker-conciliacao-role`
- **THEN** o fato carregado tem `context.actor.id` igual ao ID dessa role, e `context.target.id` igual ao ID do bucket

#### Scenario: Ator que não é entidade do adaptador
- **WHEN** um adaptador declara `actor: usuario`, sem entidade `usuario`
- **THEN** o validador falha e informa o arquivo e o nome local

### Requirement: Log de eventos não cria aresta no grafo
Um adaptador de log de eventos, isto é, cujo fato declara `actor`, MUST NOT declarar relações do grafo em `relationships`. O validador SHALL recusar esse adaptador e dizer que o par ator e alvo de cada evento fica no fato, no Elasticsearch, e não vira aresta. Um adaptador sem fato ou com fato sem `actor`, como os de inventário e os de achados, continua podendo declarar relações.

#### Scenario: Log de acesso com relação
- **WHEN** o adaptador `cloudtrail_data`, cujo fato `DataAccess` declara `actor`, declara uma relação `ACCESSES`
- **THEN** o validador recusa o adaptador e explica que eventos não criam arestas no grafo

#### Scenario: Fonte de achados com relação de estrutura
- **WHEN** o adaptador `tenable_cs`, cujo fato `PostureFinding` não declara `actor`, declara a relação `LOCATED_IN` da proposta `reg-b1b6748731`
- **THEN** o validador aceita o adaptador

#### Scenario: Adaptador de inventário
- **WHEN** o adaptador `compute_inventory`, sem fato, declara a relação `USES_IDENTITY`
- **THEN** o validador aceita o adaptador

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
