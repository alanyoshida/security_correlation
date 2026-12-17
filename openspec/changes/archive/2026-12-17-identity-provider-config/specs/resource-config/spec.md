## ADDED Requirements

### Requirement: Mudança da configuração de identidade como fato
Uma mudança da configuração de identidade SHALL virar um fato `ConfigChange` no mesmo índice `config_changes`, com alvo numa identidade, numa conta ou projeto, num provedor de identidade ou numa política de acesso. O fato SHALL trazer o provedor e o tipo do objeto no lugar do tipo de recurso, o instante, a configuração, o valor de antes e o de depois.

#### Scenario: Política de senha de um provedor afrouxada
- **WHEN** a carga lê a captura do Keycloak com a política de senha mais fraca
- **THEN** existe um fato `ConfigChange` no índice `config_changes` com o provedor Keycloak como alvo, a configuração `password_policy` e os dois valores
