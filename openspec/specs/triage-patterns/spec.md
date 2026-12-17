# triage-patterns Specification

## Purpose
Define os padrões de triagem por tipo de observável que não é um IP nem um recurso: identidade, credencial e imagem. Cada um diz o que a triagem responde a partir da entidade do alerta, e todos seguem a convenção dos saltos `resource` e `identity`, que liga a triagem aos caminhos de ataque.

## Requirements

### Requirement: Triagem de uma identidade
O padrão `TRIAGEM-IDENTIDADE` SHALL começar numa `Identity`, ou num subtipo dela, e responder:
- em qual conta ou projeto a identidade está e a cadeia de escopos acima;
- quais recursos a usam e quais credenciais autenticam como ela;
- em quais identidades ela se transforma, até 3 níveis;
- o que ela e essas identidades alcançam.

Os fatos SHALL trazer os incidentes da identidade e das credenciais, os achados e os incidentes do que ela alcança e os achados dos recursos que a usam.

#### Scenario: Role do api-checkout de produção
- **WHEN** o padrão roda a partir da `api-checkout-role` da conta `pagamentos-prod`, no horário do alerta
- **THEN** aparecem o `api-checkout` de produção como quem a usa, a `conciliacao-cross-role` como identidade assumível e o `db-pagamentos` (escrita), o `comprovantes-pagamentos` (leitura) e os `logs-centralizados` (pela role assumida) como alcance

#### Scenario: Subtipo usa o padrão da identidade
- **WHEN** o observável é uma `HumanIdentity` ou uma `WorkloadIdentity`
- **THEN** a triagem escolhe o `TRIAGEM-IDENTIDADE`

### Requirement: Triagem de uma credencial
O padrão `TRIAGEM-CREDENCIAL` SHALL começar numa `Credential` e responder:
- em qual identidade ela autentica;
- onde essa identidade está;
- quais recursos usam essa identidade;
- em quais identidades ela se transforma e o que alcança.

Os fatos SHALL trazer os incidentes da credencial e da identidade, e os achados e os incidentes do que ela alcança.

#### Scenario: Chave de acesso de uma pessoa
- **WHEN** o padrão roda a partir da chave `AKIASYNTEXEMPLO00001`
- **THEN** aparecem a pessoa `ana.exemplo`, a conta `pagamentos-prod` e a leitura do `comprovantes-pagamentos`, e o salto de quem usa a identidade não alcança nenhum recurso

### Requirement: Triagem de uma imagem
O padrão `TRIAGEM-IMAGEM` SHALL começar numa `Image` e responder:
- quais recursos a rodam, em qual conta e de qual serviço;
- de qual repositório ela vem;
- o dono e a unidade de negócio da imagem e do repositório;
- a identidade de quem a roda e o que essa identidade alcança.

Os fatos SHALL trazer os achados da imagem, do repositório e dos recursos que a rodam, e os incidentes desses recursos.

#### Scenario: Imagem de produção do api-checkout
- **WHEN** o padrão roda a partir do digest da imagem `registro.exemplo.test/api-checkout` na tag `1.8.2`
- **THEN** aparecem o `api-checkout` de produção, o repositório `api-checkout`, a `api-checkout-role` e o alcance dela, e entre os fatos o achado `ACH-SYNT-00001` do repositório

#### Scenario: Outra tag é outra imagem
- **WHEN** o padrão roda a partir da imagem na tag `1.9.0`
- **THEN** aparece só o `api-checkout` de desenvolvimento

### Requirement: Saltos com nomes da convenção da triagem
Todo padrão de triagem SHALL chamar de `resource` o salto que chega ao recurso do alerta e de `identity` o que chega à identidade, quando tiver esses saltos. Assim os caminhos de ataque da triagem passam pela entidade do alerta, pelo recurso e pela identidade sem código específico de cada padrão.

#### Scenario: Caminhos de ataque numa triagem de identidade
- **WHEN** a triagem da `api-checkout-role` de produção termina
- **THEN** o relatório traz os caminhos de ataque que passam pela role, entre eles o de prioridade 80 até o `db-pagamentos`

### Requirement: Cada padrão novo tem um caso de teste
Cada padrão de triagem novo SHALL ter um caso de teste em `cases/` sobre os dados sintéticos. O caso confere os saltos e os fatos esperados do gabarito do gerador, e passa na suíte de casos.

#### Scenario: Casos na suíte
- **WHEN** a pessoa roda todos os casos
- **THEN** os casos das três triagens novas passam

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
