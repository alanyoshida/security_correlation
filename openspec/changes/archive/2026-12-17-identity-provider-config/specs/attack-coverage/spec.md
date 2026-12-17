## ADDED Requirements

### Requirement: Técnicas atendidas pela configuração do provedor de identidade
O mapa de cobertura SHALL refletir que a configuração do provedor de identidade está nos dados carregados. As técnicas cujo sinal está nessa configuração MUST NOT citar mais `identity_provider_config` como dado que falta, e a lacuna de modelo "atributo de conta padrão ou root na Identity" MUST sair do mapa. Uma técnica que ainda depende dos logins ou da emissão de tokens SHALL continuar citando os eventos de autenticação.

#### Scenario: MFA modificado
- **WHEN** a pessoa procura o `T1556.006` (MFA)
- **THEN** ele não cita mais `identity_provider_config` como dado que falta, usa as relações `AUTHENTICATED_BY` e `APPLIES_TO` e continua citando os eventos de autenticação

#### Scenario: Conta padrão
- **WHEN** a pessoa procura o `T1078.001` (contas padrão)
- **THEN** ele não cita mais a lacuna de modelo da conta padrão
