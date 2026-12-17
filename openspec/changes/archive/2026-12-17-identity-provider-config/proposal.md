## Why

O grafo sabe quem é cada identidade e o que ela alcança, mas não sabe como ela se autentica. O mapa de cobertura do ATT&CK (R20) marca 8 técnicas com o dado `identity_provider_config` faltando. Entre elas estão desligar ou trocar o MFA de alguém (`T1556.006`), afrouxar uma regra de acesso condicional (`T1556.009`), acrescentar uma federação ou um certificado para forjar logins (`T1556.007`, `T1606.002`) e a conta root sem MFA (`T1078.001`).

O ambiente é multicloud, com três provedores de identidade:
- a AWS entra por SSO apontando para um **Keycloak**;
- o GCP usa as identidades do **Google Workspace**;
- o **Entra ID** do Azure está integrado com uma conta AWS por SSO.

Hoje nenhum deles está no grafo. Por isso, quando um alerta cita a role de SSO de uma pessoa, a investigação não chega a quem é a pessoa, em qual provedor ela entrou nem se ela tinha MFA.

Esta change é a fase 2 do R23. A fase 1 (`resource-config`) trouxe o histórico de configuração dos recursos.

## What Changes

- **Provedor de identidade no grafo.** Um tipo novo, `IdentityProvider`, para o Keycloak, o Google Workspace, o Entra ID e os provedores SAML ou OIDC cadastrados numa conta AWS. Relações novas:
  - `AUTHENTICATED_BY`: a pessoa até o provedor onde ela faz login;
  - `TRUSTS`: a conta AWS, o projeto ou outro provedor até o provedor em que confia, com o protocolo e o período de validade. É a federação.
- **Pessoas dos provedores.** As pessoas do Keycloak, do Workspace e do Entra viram `HumanIdentity`. A pessoa federada liga-se, por `CAN_ASSUME`, às roles de SSO que ela assume na AWS, e o caminho de uma role de SSO chega até a pessoa. A conta root de cada conta AWS também vira uma `HumanIdentity`.
- **Estado de autenticação da identidade.** Atributos novos em `Identity`:
  - `mfa`: os métodos registrados, vazio quando não há nenhum;
  - `admin`: se é administrador no provedor;
  - `default_account`: se é conta padrão, como a root ou o admin de fábrica;
  - `email`.
- **Acesso condicional.** Um tipo novo, `AccessPolicy`, para as políticas que exigem MFA ou limitam a origem do login: o acesso condicional do Entra, o acesso baseado em contexto do Workspace e o fluxo de autenticação com OTP do Keycloak. Relações novas:
  - `DEFINED_IN`: a política até o provedor;
  - `APPLIES_TO`: a política até cada identidade que ela cobre, com o efeito (`include` ou `exclude`) e o período.
- **Histórico da configuração de identidade.** Um coletor, `context/idp_history.py`, lê os estados capturados de cada provedor (fonte bruta `idp_config_items`, num envelope comum) e escreve duas fontes derivadas, como o coletor da fase 1:
  - `idp_config`: um fato `ConfigChange` por configuração que mudou, com o valor de antes e o de depois;
  - `idp_inventory`: provedores, pessoas, políticas, federações e quem cada política cobre, com o período de cada um.
- **Mudança de configuração além dos recursos.** O alvo de um `ConfigChange` passa a poder ser uma identidade, uma conta, um provedor ou uma política. Por exemplo, o MFA da pessoa removido, a política de senha da conta afrouxada ou um certificado acrescentado à federação do Entra.
- **Triagem de identidade.** O `TRIAGEM-IDENTIDADE` passa a trazer:
  - o provedor da pessoa e as federações dele;
  - as políticas que a cobrem ou a excluem;
  - quem, por SSO, chega à role;
  - as mudanças de configuração dos 30 dias anteriores ao horário.
- **Dados sintéticos.** O gerador passa a escrever os três provedores, a federação deles com a AWS, as pessoas e as políticas, com estes eventos antes do horário do alerta:
  - o MFA de uma pessoa trocado;
  - uma pessoa excluída de uma política de MFA;
  - um provedor SAML desconhecido acrescentado a uma conta;
  - um certificado novo na federação do Entra;
  - a política de senha do Keycloak afrouxada;
  - a conta root de uma conta sem MFA.
- **Ensaio com o Keycloak local.** Um exportador lê um realm sintético do Keycloak do projeto pela API de administração e escreve os itens no envelope comum. Assim, ao menos um provedor é provado fora do gerador.
- **Mapa de cobertura.** As técnicas que o dado novo atende mudam de estado, e a lacuna de modelo "atributo de conta padrão ou root" sai do mapa.

## Capabilities

### New Capabilities
- `identity-provider-config`: os provedores de identidade e a federação deles no grafo, as pessoas e o estado de autenticação delas, as políticas de acesso condicional, o coletor do histórico de configuração de identidade, os adaptadores `idp_config` e `idp_inventory` e o exportador do Keycloak.

### Modified Capabilities
- `resource-config`: um requisito novo para as mudanças da configuração de identidade, com alvo em identidades, contas, provedores e políticas.
- `triage-patterns`: a triagem de identidade traz o provedor, as políticas, quem chega à identidade por SSO e as mudanças de configuração recentes.
- `attack-coverage`: o dado `identity_provider_config` passa a existir nos dados carregados, e o mapa registra as técnicas que ele atende.

## Impact

- **Ontologia:** `ontology/ontology.yaml`:
  - tipos `IdentityProvider` e `AccessPolicy`;
  - relações `AUTHENTICATED_BY`, `TRUSTS`, `DEFINED_IN` e `APPLIES_TO`;
  - atributos novos em `Identity`;
  - `CHANGES` com mais tipos de destino.

  Adaptadores novos: `ontology/adapters/idp_config.yaml` e `idp_inventory.yaml`. O padrão `ontology/patterns/TRIAGEM-IDENTIDADE.yaml` ganha saltos e fatos.
- **Código:**
  - `context/idp_history.py` (novo);
  - `context/load.py`: a fonte bruta que só alimenta o coletor e o mapeamento dela;
  - `synthetic/generate.py`: provedores, pessoas, políticas e histórico;
  - um exportador do Keycloak em `experiments/idp-rehearsal/`.
- **Docs:** `docs/attack-coverage/coverage.yaml`, a página gerada `docs/cobertura-attack.md`, `docs/roteiro-investigacao.md` e `docs/roadmap.md`.
- **Fora desta change:**
  - os eventos de login e de emissão de token (`auth_events`, ligados ao R9);
  - os exportadores do Workspace, do Entra e do IAM, que dependem de acesso real e do aval da segurança;
  - recursos do Azure além do Entra ID.
