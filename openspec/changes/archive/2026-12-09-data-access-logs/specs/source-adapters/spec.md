## ADDED Requirements

### Requirement: Ator do fato no adaptador
O fato de um adaptador SHALL poder declarar `actor`, o nome local da entidade que agiu. A carga SHALL gravar o ID, o tipo e o nome dela em `context.actor`, como faz com o alvo em `context.target`. Um ator sem correspondência SHALL entrar nas pendências como um alvo sem correspondência. O validador MUST recusar um ator que não seja uma entidade declarada no adaptador.

#### Scenario: Evento do CloudTrail com ator
- **WHEN** o adaptador `cloudtrail_data` declara `actor: identity` e um evento traz o ARN da `worker-conciliacao-role`
- **THEN** o fato carregado tem `context.actor.id` igual ao ID dessa role, e `context.target.id` igual ao ID do bucket

#### Scenario: Ator que não é entidade do adaptador
- **WHEN** um adaptador declara `actor: usuario`, sem entidade `usuario`
- **THEN** o validador falha e informa o arquivo e o nome local
