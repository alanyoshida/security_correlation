## ADDED Requirements

### Requirement: Triagem de identidade mostra como ela se autentica
O padrão `TRIAGEM-IDENTIDADE` SHALL responder também:
- em qual provedor de identidade a pessoa faz login, quem confia nesse provedor e em quem ele confia;
- quais políticas de acesso cobrem ou excluem a identidade;
- quais pessoas chegam a ela por SSO.

Os fatos SHALL trazer as mudanças de configuração da identidade, do provedor e das políticas nos 30 dias anteriores ao horário.

#### Scenario: Pessoa excluída da política de MFA
- **WHEN** o padrão roda a partir da pessoa do Entra que foi excluída da política de MFA, no horário do alerta
- **THEN** aparecem o provedor Entra, a conta `logistica-prod` que confia nele, a política com o efeito `exclude` e as mudanças de configuração da política e do provedor

#### Scenario: Role de SSO
- **WHEN** o padrão roda a partir da role de SSO de administração da `pagamentos-prod`
- **THEN** aparecem a pessoa que a assume e o provedor Keycloak onde ela faz login
