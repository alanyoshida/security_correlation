## ADDED Requirements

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
