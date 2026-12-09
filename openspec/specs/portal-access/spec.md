# portal-access Specification

## Purpose

Garante que só pessoas autenticadas usem o portal, que cada uma só faça o que o seu papel permite e que toda ação que altera algo fique registrada com quem fez.

## Requirements

### Requirement: Login por OIDC
O portal SHALL autenticar as pessoas por OIDC num provedor configurável e MUST NOT guardar senhas. Toda chamada à API sem token válido MUST ser recusada.

#### Scenario: Acesso sem login
- **WHEN** alguém abre o portal sem sessão
- **THEN** é levado à página de login do provedor e volta ao portal depois de autenticar

#### Scenario: API sem token
- **WHEN** uma chamada chega à API sem token ou com token expirado ou de outro emissor
- **THEN** a API responde 401 e não executa nada

### Requirement: Papéis
O portal SHALL reconhecer os papéis leitor, testador e aprovador, vindos do provedor. O leitor vê o grafo, a ontologia, as propostas e os testes. O testador também cria casos, põe propostas em teste e roda testes. O aprovador também aprova e rejeita.

#### Scenario: Leitor tenta testar
- **WHEN** uma pessoa só com o papel leitor tenta pôr uma proposta em teste
- **THEN** a API responde 403 e nada é gravado

#### Scenario: Testador tenta aprovar
- **WHEN** uma pessoa com o papel testador e sem o papel aprovador tenta aprovar uma proposta
- **THEN** a API responde 403 e a proposta continua pendente

### Requirement: Identidade de quem decide vem do login
O nome e o e-mail gravados como autor de uma aprovação, rejeição, caso de teste ou julgamento SHALL vir do token da pessoa autenticada, e MUST NOT ser aceitos como parâmetro da requisição.

#### Scenario: Autor do commit
- **WHEN** uma pessoa aprova uma proposta pelo portal
- **THEN** o commit gerado tem o nome e o e-mail do token dela como autor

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
