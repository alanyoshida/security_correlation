# identity-provider-config Specification

## Purpose
Traz para a investigação como cada identidade se autentica. Os provedores de identidade, a federação deles com as contas e projetos, as pessoas com o estado de MFA e as políticas de acesso condicional viram parte do grafo, e cada mudança dessa configuração vira um fato. Responde técnicas cujo sinal está no provedor de identidade, como MFA trocado, pessoa excluída de uma política, federação ou certificado novo, política de senha afrouxada e conta root sem MFA.

## Requirements

### Requirement: Provedores de identidade no grafo
Cada provedor de identidade SHALL ser um nó `IdentityProvider`, com o tipo do provedor (`kind`), a política de senha e se exige MFA de todos. Isso vale para o Keycloak, o Google Workspace, o Entra ID e cada provedor SAML ou OIDC cadastrado numa conta AWS.

#### Scenario: Os três provedores do ambiente
- **WHEN** a carga lê a configuração do Keycloak, do Workspace e do Entra
- **THEN** o grafo tem três nós `IdentityProvider`, com `kind` igual a `keycloak`, `google_workspace` e `entra_id`

### Requirement: Federação entre contas e provedores
Uma conta, um projeto ou outro provedor que aceita logins de um provedor SHALL ligar-se a ele por `TRUSTS`, com o protocolo (`saml` ou `oidc`) e o período em que a confiança valeu. Um provedor cadastrado numa conta e desconhecido do inventário SHALL virar um nó com `kind` igual ao protocolo, criado pela fonte.

#### Scenario: Conta AWS com SSO pelo Keycloak
- **WHEN** a carga lê a configuração do Identity Center da conta `pagamentos-prod`
- **THEN** a conta tem `TRUSTS` até o provedor Keycloak, com o protocolo `saml`

#### Scenario: Provedor SAML desconhecido acrescentado
- **WHEN** a carga lê o item da conta que passa a ter um provedor SAML novo
- **THEN** o grafo tem um `IdentityProvider` novo com `TRUSTS` a partir da conta, com `since` no instante da captura

### Requirement: Pessoas dos provedores
Cada pessoa de um provedor SHALL ser uma `HumanIdentity` ligada a ele por `AUTHENTICATED_BY`, com os atributos:
- `email`;
- `mfa`: os métodos registrados, vazio quando não há nenhum;
- `admin`: se é administradora no provedor;
- `default_account`: se é conta padrão.

A conta root de cada conta AWS SHALL ser uma `HumanIdentity` com `default_account` verdadeiro.

#### Scenario: Conta root sem MFA
- **WHEN** a carga lê o relatório de credenciais da conta `sandbox-legado`
- **THEN** a root dessa conta é uma `HumanIdentity` com `default_account` verdadeiro e `mfa` vazio

### Requirement: Caminho do SSO até a pessoa
Uma pessoa com conjunto de permissão numa conta AWS SHALL ter `CAN_ASSUME` até a role de SSO dessa conta. Assim, a travessia vai da role até a pessoa e o provedor.

#### Scenario: Role de SSO até a pessoa
- **WHEN** o agente parte da role de SSO de administração da conta `pagamentos-prod`
- **THEN** a travessia chega à pessoa que a assume e ao provedor Keycloak onde ela faz login

### Requirement: Políticas de acesso condicional no grafo
Cada política que exige MFA ou limita a origem do login SHALL ser um nó `AccessPolicy`, com o estado (`enabled`, `report_only`, `disabled`), se exige MFA e as condições. A política SHALL ligar-se ao provedor por `DEFINED_IN` e a cada identidade que cobre por `APPLIES_TO`, com o efeito (`include` ou `exclude`) e o período. Os grupos da política SHALL ser expandidos nas pessoas, e uma exclusão explícita SHALL vencer a inclusão pelo grupo.

#### Scenario: Pessoa excluída da política de MFA
- **WHEN** a carga lê a política do Entra que passa a excluir uma pessoa
- **THEN** a pessoa tem `APPLIES_TO` com `effect` igual a `exclude` a partir dessa política, com `since` no instante da captura
- **AND** o `APPLIES_TO` com `effect` igual a `include` da mesma pessoa tem `until` no mesmo instante

### Requirement: Histórico da configuração de identidade
Os estados capturados de cada provedor SHALL chegar num envelope comum (fonte `idp_config_items`), com o provedor, o tipo e o ID do objeto, o instante da captura, o estado (`present` ou `deleted`) e a representação nativa do provedor. Um coletor SHALL comparar cada item com o anterior do mesmo objeto e escrever:
- um fato `ConfigChange` por configuração que mudou, com o valor de antes e o de depois;
- o inventário de provedores, pessoas, políticas, federações e coberturas, com os períodos.

#### Scenario: MFA de uma pessoa trocado
- **WHEN** a carga lê duas capturas da pessoa no Keycloak, a primeira com OTP e a segunda com outro OTP criado depois
- **THEN** existe um fato `ConfigChange` com a pessoa como alvo, a configuração `mfa` e os dois valores

#### Scenario: Fonte do coletor fora da descoberta
- **WHEN** a descoberta de mapeamentos roda sobre as fontes brutas
- **THEN** a fonte `idp_config_items` não aparece como fonte sem adaptador

### Requirement: Segredos fora do envelope
Os segredos das credenciais de uma pessoa (senha, semente de OTP, chave de um método de MFA) MUST NOT entrar no envelope nem nos fatos. De cada método de MFA SHALL entrar só o tipo e a data de criação.

#### Scenario: Pessoa com OTP
- **WHEN** o exportador captura uma pessoa com OTP registrado
- **THEN** o item tem o tipo `otp` e a data de criação do método, e nenhum campo do segredo

### Requirement: Provedores de identidade nos dados sintéticos
Os dados sintéticos SHALL ter os três provedores do ambiente, com resposta esperada:
- o Keycloak, federado nas contas AWS pelo Identity Center;
- o Google Workspace, usado pelos projetos do GCP;
- o Entra ID, federado na conta `logistica-prod`.

#### Scenario: Provedores carregados
- **WHEN** a carga dos dados sintéticos termina
- **THEN** os provedores, as pessoas, as políticas e as federações esperados estão no grafo, sem pendências das fontes de identidade

### Requirement: Eventos de configuração de identidade nos dados sintéticos
Antes do horário do alerta, os dados sintéticos SHALL ter, com resposta esperada:
- o MFA de uma pessoa trocado;
- uma pessoa excluída de uma política de MFA do Entra;
- um provedor SAML desconhecido acrescentado a uma conta;
- um certificado novo na federação do Entra;
- a política de senha do Keycloak afrouxada;
- a conta root de uma conta sem MFA.

#### Scenario: Eventos carregados
- **WHEN** a carga dos dados sintéticos termina
- **THEN** os fatos `ConfigChange` esperados estão no índice `config_changes`, cada um com o seu alvo

### Requirement: Exportador do Keycloak provado no Keycloak local
Um exportador SHALL ler um realm do Keycloak pela API de administração e escrever os itens no envelope comum. O ensaio SHALL rodar num realm sintético e separado do Keycloak local do projeto, sem tocar no realm do portal, e o resultado SHALL passar pelo coletor e pelos adaptadores sem pendências.

#### Scenario: Duas capturas do realm sintético
- **WHEN** o ensaio captura o realm, remove o OTP de uma pessoa, afrouxa a política de senha e captura de novo
- **THEN** a carga do resultado tem os dois fatos `ConfigChange` e a pessoa sem MFA no grafo
