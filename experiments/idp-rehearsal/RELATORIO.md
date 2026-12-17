# Ensaio da configuração de identidade com o Keycloak local

**Data:** 17/12/2026 · **Change:** `identity-provider-config` (R23, fase 2) · **Script:** `experiments/idp-rehearsal/export_keycloak.py`

## O que o ensaio prova

O exportador do Keycloak lê um realm pela API de administração e escreve os estados no envelope comum do coletor (`idp_config_items`). O resultado passa pelo coletor `context/idp_history.py` e pelos adaptadores `idp_inventory` e `idp_config` sem pendências. É o único provedor provado fora do gerador sintético: os exportadores do Google Workspace, do Entra ID e do IAM dependem de acesso real.

## Como roda

```bash
.venv/bin/python experiments/idp-rehearsal/export_keycloak.py
```

O script segue estes passos:

1. **Cria o realm do ensaio.** O realm `corp-sintetico` é separado do realm `context-graph` do portal, que nunca é tocado. Ele tem:
   - três pessoas sintéticas, duas delas com OTP e uma com o papel `admin`;
   - a política de senha `length(12) and digits(1) and notUsername`;
   - um provedor SAML externo (`idp-externo`).
2. **Captura o estado:** o realm, as pessoas com os papéis e os tipos de credencial, o passo de OTP do fluxo `browser` e os provedores externos.
3. **Muda duas configurações:** remove o OTP da `carla.exemplo` e afrouxa a política de senha para `length(6)`.
4. **Captura de novo.**
5. **Passa as duas capturas pelo coletor e pelos adaptadores**, sobre um grafo vazio e sem os stores.
6. **Grava o resultado** em `experiments/idp-rehearsal/data/` (fora do git) e apaga o realm. A opção `--keep` mantém o realm.

A senha de administração vem do `.env` (`KEYCLOAK_ADMIN_PASSWORD`) e não é impressa. A semente do OTP é gerada na hora e nunca é lida de volta: de cada credencial o exportador lê só o tipo e a data de criação. O resumo confere que nenhum campo `secretData` ou `credentialData` chegou às capturas.

## Resultado

O ensaio rodou em 17/12/2026, com o Keycloak 26.4.7 do `docker-compose.yml`.

- **Capturas:** 10 itens em duas capturas (realm, três pessoas e o passo de OTP em cada uma).
- **Nós criados:**
  - o provedor do realm;
  - o `idp-externo` (tipo `saml`), ligado ao realm por `TRUSTS`;
  - as três pessoas, com `AUTHENTICATED_BY`;
  - a política `browser-otp`, com `DEFINED_IN` e `APPLIES_TO`.
- **Fatos `ConfigChange`:** todos com alvo. Entre eles estão a mudança `mfa` da `carla.exemplo` (do OTP para vazio) e a mudança `password_policy` do provedor.
- **Estado final:** a `carla.exemplo` está no grafo sem MFA.
- **Pendências:** nenhuma.
- **Segredos nas capturas:** nenhum.

## O que o ensaio mostrou

- **Requisito do OTP.** O fluxo `browser` padrão do Keycloak 26 tem o passo de OTP como `CONDITIONAL`, sem papéis na condição. O coletor o lê como uma política que cobre todas as pessoas do realm e exige MFA. Na prática, o Keycloak só pede OTP a quem tem um registrado, e o grafo ainda não distingue isso.
- **Primeira captura gera um fato por configuração.** A primeira captura de cada objeto gera um fato por configuração não vazia, como na fase 1. Assim, o histórico começa com o estado inicial, e não só com as mudanças.
- **O Keycloak não guarda histórico de configuração.** Os eventos de administração precisam ser ligados no realm e não trazem o estado inteiro. O exportador tira fotos, e a frequência delas limita o que o histórico vê. Uma mudança feita e desfeita entre duas fotos some.
