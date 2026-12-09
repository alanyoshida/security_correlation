# Spec Delta

## MODIFIED Requirements

### Requirement: Registro de auditoria
Toda ação que altera estado (pôr em teste, descartar teste, aprovar, rejeitar, criar caso, julgar, rodar o agente, salvar uma edição como proposta), toda consulta Cypher livre e todo pedido ao assistente de Cypher SHALL gerar um registro de auditoria com a pessoa, a ação, o alvo, o horário e o resultado.

#### Scenario: Aprovação auditada
- **WHEN** uma proposta é aprovada pelo portal
- **THEN** existe um registro com a pessoa, a ação `approve`, o ID da proposta, o horário, o resultado e o commit gerado

#### Scenario: Ação recusada também é registrada
- **WHEN** uma ação é recusada por falta de papel
- **THEN** existe um registro dela com o resultado `refused`

#### Scenario: Pedido ao assistente de Cypher auditado
- **WHEN** uma pessoa pede uma consulta ao assistente de Cypher
- **THEN** existe um registro com a pessoa, a ação `cypher_assist`, a pergunta, a consulta entregue, o modelo, se a consulta passou na conferência e o resultado
