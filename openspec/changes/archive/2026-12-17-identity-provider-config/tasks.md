## 1. Ontologia

- [x] 1.1 `ontology/ontology.yaml` (D3, D6):
  - tipos `IdentityProvider` (chave `provider_id`) e `AccessPolicy` (chave `policy_id`);
  - relações `AUTHENTICATED_BY`, `TRUSTS` (com `protocol`), `DEFINED_IN` e `APPLIES_TO` (com `effect`);
  - atributos `email`, `mfa`, `admin` e `default_account` em `Identity`;
  - destino de `CHANGES` ampliado para `Resource`, `Identity`, `Scope`, `IdentityProvider` e `AccessPolicy`.

  Conferir com `python -m ontology.validate`, os testes da ontologia, a conferência do que fica no grafo e no Elasticsearch (R25) e a lista de tipos acrescentados depois da conversão em `tests/test_migrate.py`.
- [x] 1.2 Adaptadores, aceitos pelo validador:
  - `ontology/adapters/idp_config.yaml`: fatos `ConfigChange` com o alvo resolvido pelo tipo do objeto;
  - `ontology/adapters/idp_inventory.yaml`: `create` do provedor, da pessoa, da política e da role de SSO, com `AUTHENTICATED_BY`, `TRUSTS`, `DEFINED_IN`, `APPLIES_TO`, `CAN_ASSUME` e `LOCATED_IN`, com `since` e `until`.

## 2. Coletor do histórico de identidade

- [x] 2.1 Passar `get` e `text` de `context/config_history.py` para `context/history.py`, comum aos dois coletores, sem mudar o comportamento da fase 1. Os testes do coletor da fase 1 seguem passando.
- [x] 2.2 `context/idp_history.py`, a partir do envelope de D1:
  - mapa `SETTINGS` por provedor e tipo de objeto;
  - diferença de cada item para o anterior, como na fase 1;
  - inventário com os períodos de provedores, pessoas, políticas e federações;
  - expansão dos grupos das políticas, com a exclusão vencendo a inclusão (D5).

  Testes de unidade sem os stores:
  - MFA trocado;
  - pessoa excluída e depois incluída de novo (dois períodos);
  - federação acrescentada e removida;
  - pessoa apagada;
  - política desligada;
  - nenhum segredo de credencial no resultado.
- [x] 2.3 `idp_config_items` em `COLLECTOR_ONLY_SOURCES` e o `configuration` sem índice (`RAW_OPAQUE`). `python -m context.idp_history` reescreve os índices derivados e reprocessa as duas fontes. Testes do comando e da descoberta.

## 3. Dados sintéticos

- [x] 3.1 `synthetic/generate.py`:
  - os três provedores (Keycloak federado nas contas AWS pelo Identity Center, Workspace usado pelos projetos do GCP, Entra federado na `logistica-prod`);
  - as pessoas, com e-mail e MFA;
  - as roles de SSO por conta;
  - as políticas;
  - a root de cada conta;
  - a resposta esperada em `answer_key["identity_provider"]`.

  Eventos antes do horário do alerta:
  - o MFA de uma pessoa trocado;
  - uma pessoa excluída da política de MFA do Entra;
  - um provedor SAML desconhecido acrescentado à `pagamentos-prod`;
  - um certificado novo na federação do Entra;
  - a política de senha do Keycloak afrouxada;
  - a root da `sandbox-legado` sem MFA.

  O sorteio dos achados MUST NOT mudar: conferir contra os dados de antes, como na fase 1.
- [x] 3.2 Testes com os stores (`tests/test_identity_provider_config.py`):
  - todos os fatos carregados e com alvo, sem pendências das fontes de identidade;
  - a role de SSO chega à pessoa e ao provedor;
  - a pessoa excluída tem os dois `APPLIES_TO` com os períodos;
  - o provedor desconhecido e o `TRUSTS` a partir da conta;
  - a root sem MFA;
  - `rederive` devolve os mesmos dados.

## 4. Agentes, cobertura e ensaio

- [x] 4.1 `ontology/patterns/TRIAGEM-IDENTIDADE.yaml` com os saltos e os fatos de D7, e o caso de teste do padrão atualizado. Teste da travessia a partir da pessoa excluída da política, no horário do alerta. O resumo de um fato de identidade para o agente traz a configuração, os valores e o instante.
- [x] 4.2 `docs/attack-coverage/coverage.yaml`:
  - tirar `identity_provider_config` de `T1556`, `T1556.006`, `T1556.007`, `T1556.009`, `T1606`, `T1606.002`, `T1078.001` e `T1201`;
  - tirar a lacuna da conta padrão;
  - acrescentar as relações em `uses` e mudar o estado onde o sinal já está no grafo.

  Regenerar `docs/cobertura-attack.md` e conferir com `--check`.
- [x] 4.3 `experiments/idp-rehearsal/export_keycloak.py` (D8): realm sintético `corp-sintetico` no Keycloak local, duas capturas com mudanças entre elas, carga do resultado e relatório em `experiments/idp-rehearsal/RELATORIO.md`. A senha de administração é lida do `.env` e nunca impressa, e o realm do portal não é tocado.

## 5. Documentação e verificação

- [x] 5.1 Documentação:
  - `docs/roteiro-investigacao.md`: o provedor de identidade, as políticas e as mudanças de identidade na triagem de identidade, com a contagem de nós atualizada;
  - roadmap com a fase 2 do R23 "em andamento" e, como ideia, juntar as identidades da mesma pessoa em provedores diferentes;
  - guias com contagens fixas (`cogl/docs/guides/verify-graph.md`, o tour do site).
- [x] 5.2 Verificação:
  - `openspec validate identity-provider-config --strict`;
  - a suíte da COGL;
  - a suíte completa do projeto, em segundo plano.

  Corrigir as contagens que mudaram (`test_export_graph`, `test_storage_check`, `test_migrate`).
