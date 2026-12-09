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
