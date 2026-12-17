# Design: configuração do provedor de identidade (R23, fase 2)

## Context

**O que a fase 1 deixou.** `context/config_history.py` lê os itens brutos do AWS Config (fonte `aws_config_items`, sem adaptador, em `COLLECTOR_ONLY_SOURCES`), compara cada item com o anterior do mesmo recurso e escreve fontes derivadas:
- `aws_config`: os fatos `ConfigChange`;
- `config_inventory`: os nós criados com `create`.

O gerador chama `derive()`. Para dados de fora, `python -m context.config_history` reescreve os índices derivados e roda `reload_source`. A carga roda primeiro as fontes que criam nós. O `ConfigChange` tem alvo (`CHANGES` → `Resource`) e não tem ator.

**Identidades hoje.** `Identity` (abstrata, chave `provider_id`) tem `HumanIdentity` e `WorkloadIdentity`, com `name` e `cloud_provider`. As relações de identidade são:
- `AUTHENTICATES_AS` (credencial → identidade);
- `CAN_ASSUME` (identidade → identidade);
- `ACCESSES` (identidade → recurso);
- `LOCATED_IN` (identidade → escopo).

No sintético há 2 pessoas, ambas usuários do IAM da AWS com chave de acesso, 12 roles da AWS e 3 service accounts do GCP. Não há Azure.

**Como os provedores guardam a configuração.** Nenhum dos quatro guarda o estado inteiro a cada mudança, como o AWS Config faz:
- o **Keycloak** tem a representação do realm, dos usuários (com os tipos de credencial, como `otp` e `webauthn`), dos fluxos de autenticação e dos provedores de identidade, e eventos de administração, quando ligados;
- o **Google Workspace** tem os usuários no Directory API (`isEnrolledIn2Sv`, `isEnforcedIn2Sv`, `isAdmin`), os níveis de acesso do acesso baseado em contexto e o log de auditoria de administração;
- o **Entra ID** tem, no Microsoft Graph, os usuários, os métodos de autenticação, as políticas de acesso condicional, a configuração de federação dos domínios e o log de auditoria;
- o **IAM da AWS** tem os provedores SAML e OIDC da conta, a política de senha da conta e o relatório de credenciais, que diz se a root tem MFA. O IAM Identity Center tem a fonte de identidade externa e os conjuntos de permissão, que viram roles `AWSReservedSSO_*` em cada conta.

O histórico, então, é uma série de estados capturados por um exportador. A diferença sai da comparação, como na fase 1.

## Goals / Non-Goals

**Goals:**
- Pôr os provedores, a federação, as pessoas e as políticas no grafo, com o período de cada um.
- Ligar a role de SSO de uma conta AWS à pessoa que a assume e ao provedor onde ela entrou.
- Trazer as mudanças de configuração de identidade como fatos `ConfigChange`, no mesmo índice da fase 1.
- Fazer tudo nos dados sintéticos, com a resposta esperada, e provar o exportador do Keycloak no Keycloak local.

**Non-Goals:**
- **Eventos de login e de token** (`auth_events`). Dizem se alguém usou o MFA trocado; são do R9.
- **Exportadores do Workspace, do Entra e do IAM.** Dependem de acesso real e do aval da segurança. O envelope comum (D1) diz o que cada um terá de escrever.
- **Grupos como nós.** O coletor expande os grupos em pessoas (D5).
- **Avaliar uma política de acesso condicional por completo.** O grafo diz quem ela cobre e o que exige (MFA, origem). Não simula o resultado de um login.
- **Recursos do Azure além do Entra ID.**

## Decisions

### D1. Um envelope comum para os estados capturados, com o objeto nativo dentro

A fonte bruta `idp_config_items` (só do coletor, em `COLLECTOR_ONLY_SOURCES`) traz um documento por objeto e por captura:

```json
{"provider": "keycloak", "provider_id": "keycloak:corp", "object_type": "user",
 "object_id": "keycloak:corp/users/ana.exemplo", "captured_at": "2026-11-19T21:52:00Z",
 "status": "present", "configuration": { "...": "a representação nativa do provedor" }}
```

Os campos são:
- `provider`: `keycloak`, `google_workspace`, `entra_id` ou `aws_iam`;
- `object_type`: `provider`, `user`, `policy` ou `account`;
- `status`: `present` ou `deleted`.

O `configuration` é a representação do próprio provedor (do Keycloak, do Graph, do Directory API ou do IAM), guardada sem índice, como o `configuration` do AWS Config na fase 1 (`RAW_OPAQUE`).

O coletor sabe, por `(provider, object_type)`, onde está cada configuração que interessa. É um mapa `SETTINGS` como o da fase 1. Por exemplo, no Keycloak o `user` tem `mfa` nos `credentials` de tipo `otp` ou `webauthn`, e o `provider` (o realm) tem `password_policy`.

**Alternativa descartada:** uma fonte bruta por provedor, no formato da API de cada um. Seriam quatro coletores com a mesma lógica de comparação. O envelope deixa a diferença de formato no exportador, que já é específico do provedor, e mantém um coletor só.

**Alternativa descartada:** estender a fonte `aws_config_items`. O AWS Config não registra o Keycloak, o Workspace nem o Entra, e misturar os formatos tornaria o coletor da fase 1 ambíguo.

### D2. Um coletor novo, `context/idp_history.py`, com a comparação da fase 1

O coletor agrupa os itens por `object_id`, em ordem de `captured_at`, e escreve duas fontes derivadas:
1. **`idp_config`: um documento por configuração que mudou**, com `change.setting`, `change.before` e `change.after` em texto, como na fase 1. O primeiro item de um objeto emite `status` ("" → `present`) e um item `deleted` emite `status` → `deleted`;
2. **`idp_inventory`: o estado do último item de cada objeto, com os períodos.**
   - O provedor, a pessoa e a política vêm com `created_at` e `deleted_at`.
   - A federação vem com `trusted_at` e `untrusted_at`.
   - Cada par política–pessoa vem com `effect` e o período.

As funções de texto e de comparação (`get`, `text`) passam para um módulo comum aos dois coletores, `context/history.py`, em vez de serem copiadas.

Onde roda é igual à fase 1:
- o gerador chama `idp_history.derive()`;
- para dados de fora, `python -m context.idp_history` reescreve os índices derivados e roda `reload_source` em cada um.

### D3. O modelo: um provedor, a federação e a política como nós

- **`IdentityProvider`** (grafo, chave `provider_id`), com:
  - `name` e `kind`, que vale `keycloak`, `google_workspace`, `entra_id` ou `saml` / `oidc` para um provedor cadastrado só numa conta AWS e desconhecido do inventário;
  - `password_policy` (texto) e `mfa_required` (o provedor exige MFA de todos).
- **`AUTHENTICATED_BY`**: `HumanIdentity` → `IdentityProvider`. A pessoa faz login nele.
- **`TRUSTS`**: `Scope` ou `IdentityProvider` → `IdentityProvider`, com `protocol` (`saml` ou `oidc`) e o período. Representa:
  - a conta AWS que aceita o Keycloak pelo Identity Center;
  - a conta AWS que aceita o Entra;
  - o projeto ou a organização do GCP que usa o Workspace;
  - o Entra que confia num domínio federado.
- **`AccessPolicy`** (grafo, chave `policy_id`), com `name`, `state` (`enabled`, `report_only`, `disabled`), `requires_mfa` e `conditions` (texto: origem, aplicativos).
- **`DEFINED_IN`**: `AccessPolicy` → `IdentityProvider`.
- **`APPLIES_TO`**: `AccessPolicy` → `Identity`, com `effect` (`include` ou `exclude`) e o período.
- **Atributos novos em `Identity`**:
  - `mfa`: texto com os métodos em ordem, como `"otp,webauthn"`, ou vazio;
  - `admin` e `default_account`: booleanos;
  - `email`.

**Por que nós, e não só atributos:**
- a pergunta da investigação é "quem esta política cobre, e quem ela exclui";
- uma federação desconhecida é um nó que a triagem precisa ver como vizinho da conta;
- o período da aresta `APPLIES_TO` mostra quando alguém foi excluído.

**Alternativa descartada:** a política como atributo da pessoa (`covered_by_mfa_policy: true`). Perde qual política, a exclusão e o período.

**`IdentityProvider` não é um `Scope`.** Um `Scope` está na hierarquia de recursos (organização, conta, projeto) e tem `CHILD_OF`. O provedor é transversal: um Keycloak serve várias contas.

### D4. IDs das pessoas e o caminho do SSO

O `provider_id` de uma pessoa segue o provedor:
- `keycloak:<realm>/users/<username>`;
- `workspace:<domínio>/users/<email>`;
- `entra:<tenant>/users/<userPrincipalName>`;
- a root da conta AWS é `arn:aws:iam::<conta>:root`.

O caminho do SSO até uma conta AWS é:
1. a pessoa `CAN_ASSUME` a role `AWSReservedSSO_<conjunto>_<sufixo>` de cada conta onde tem um conjunto de permissão;
2. a role é uma `WorkloadIdentity` da conta, que já existe no inventário ou que o adaptador `idp_inventory` cria com `create`.

No GCP, a pessoa do Workspace alcança os recursos por `ACCESSES` direto, com o nível do papel. É o mesmo formato das service accounts.

A mesma pessoa em dois provedores (Ana no Keycloak e no Workspace) são **duas** identidades com o mesmo `email`. Juntar as duas é uma decisão de identidade, não de configuração. Fica fora, e o `email` igual deixa a pista visível.

### D5. O coletor expande os grupos; a política aponta para pessoas

As políticas do Entra e do Workspace miram grupos, e as do Keycloak, papéis do realm. O coletor resolve os membros do grupo (que vêm no `configuration` do item do grupo, ou no do usuário, com `memberOf`) e escreve um par política–pessoa por membro. Uma exclusão explícita de uma pessoa vence a inclusão pelo grupo, e o par fica com `effect: exclude`.

Os grupos não viram nós. Um grupo novo na política aparece como pessoas novas em `APPLIES_TO` e como uma mudança `include_groups` no fato.

### D6. O alvo do `ConfigChange` passa a incluir identidades, contas, provedores e políticas

A relação de fatos `CHANGES` passa a ter como destino `[Resource, Identity, Scope, IdentityProvider, AccessPolicy]`. O adaptador `idp_config` resolve o alvo pelo `object_id`:
- `user` vira a pessoa;
- `provider` vira o provedor;
- `policy` vira a política;
- `account` vira a conta (`Scope`), para a política de senha e os provedores SAML de uma conta AWS.

A busca livre e o índice ficam os mesmos (`config_changes`). Um fato de identidade tem `config.object_type` e `config.provider` no lugar de `config.resource_type`.

### D7. Triagem de identidade

O `TRIAGEM-IDENTIDADE` ganha:
- **saltos:**
  - `identity_provider` (`AUTHENTICATED_BY`);
  - `provider_trusts` (`TRUSTS`, ao contrário, a partir do provedor: quem confia nele);
  - `access_policies` (`APPLIES_TO`, ao contrário);
  - `sso_people` (`CAN_ASSUME`, ao contrário, de pessoas até a identidade);
- **fatos:** `configuration_changes`, com as mudanças da identidade, do provedor e das políticas, `within: P30D`, como na triagem de recurso.

### D8. O exportador do Keycloak no ensaio

`experiments/idp-rehearsal/export_keycloak.py` usa a API de administração do Keycloak local (usuário `admin`, senha lida do `.env` e nunca impressa):
1. cria um realm **sintético e separado**, `corp-sintetico`, e nunca toca no realm `context-graph` do portal;
2. cria pessoas sintéticas, uma política de senha, OTP para algumas e um provedor de identidade SAML;
3. captura o estado no envelope de D1;
4. muda algumas configurações (remove um OTP, afrouxa a senha) e captura de novo.

O resultado passa pelo coletor e pelos adaptadores, e o relatório diz o que chegou. Os segredos das credenciais (o `secretData` de um OTP) nunca saem do Keycloak: o exportador lê só o `type` e a data de criação.

## Risks / Trade-offs

- **[Um provedor sem captura frequente perde mudanças rápidas.]** Uma exclusão feita e desfeita entre duas capturas some do histórico. → O design registra isso no envelope (`captured_at`). Os logs de auditoria de cada provedor ficam como fonte futura de eventos, junto com o R9.
- **[A expansão de grupos multiplica as arestas.]** Uma política para "todos os usuários" gera um `APPLIES_TO` por pessoa. → O sintético tem dezenas de pessoas. Com dados reais, o teste de volume do R13 diz se precisa de um nó de grupo.
- **[Duas identidades da mesma pessoa.]** A triagem de uma não mostra a outra. → O `email` igual fica nos dois nós. Juntar as duas é uma ideia para o roadmap.
- **[A role de SSO criada pelo adaptador pode divergir do inventário.]** → Ela usa o mesmo ID do Cartography (`arn:aws:iam::<conta>:role/aws-reserved/sso.amazonaws.com/AWSReservedSSO_*`). Quando o inventário traz a role, o nó é o mesmo.
- **[Fonte bruta sem adaptador.]** Como na fase 1, a descoberta de mapeamentos pula a fonte do coletor.
