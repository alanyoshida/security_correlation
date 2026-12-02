# Design

## Context

- **Padrões de triagem:** `TRIAGEM-IP` (início `NetworkAddress`) e `TRIAGEM-RECURSO` (início `Resource`).
  - `portal/api/assistants.triage_pattern` escolhe o padrão cujo `technique` começa com `TRIAGEM-` e cujo `start_type` é o tipo do observável ou um ancestral dele.
  - O campo "Tipo" da tela de triagem é texto livre.
- **Resolução:** `resolve_observable` acha uma entidade que não é endereço pelo ID exato ou, sem ele, pelo nome exato, filtrando pelo escopo (`LOCATED_IN`).
  - Uma `Image` não tem `LOCATED_IN`, então o filtro de escopo não serve para ela.
- **Caminhos de ataque na triagem:** `alert_entities` junta os nós dos saltos `start`, `resource` e `identity` das travessias do padrão de triagem.
- **Relações que os padrões novos usam:** todas já existem na ontologia:
  - `USES_IDENTITY` e `RUNS_IMAGE` ao contrário;
  - `AUTHENTICATES_AS`, `CAN_ASSUME`, `ACCESSES`, `LOCATED_IN`, `CHILD_OF`, `BUILT_FROM`, `PART_OF`, `BELONGS_TO` e `OWNED_BY`;
  - nos fatos, `AFFECTS` e `INVOLVES`.
- **Dados sintéticos:**
  - a `api-checkout-role` existe em `pagamentos-prod` e em `pagamentos-dev`, com o mesmo nome;
  - a imagem `registro.exemplo.test/api-checkout` tem duas tags: `1.8.2`, que roda em prod, e `1.9.0`, que roda em dev;
  - a chave `AKIASYNTEXEMPLO00001` autentica como `ana.exemplo`, que lê o `comprovantes-pagamentos`, e nenhum recurso usa essa identidade.

## Goals / Non-Goals

**Goals:**
- A triagem começa por uma identidade, uma credencial ou uma imagem, sem código de cenário.
- Os caminhos de ataque da triagem continuam funcionando para os tipos novos.
- A pessoa escolhe o tipo numa lista e não precisa saber o nome do tipo na ontologia.

**Non-Goals:**
- Padrões de triagem para `ExternalEndpoint`, `Repository` e `Scope`.
- Escopo para imagens na resolução do observável.
- Dados sintéticos novos.

## Decisions

**1. Os padrões entram direto no repositório, como os padrões das changes anteriores.**
Eles são arquivos novos em `ontology/patterns/`, conferidos pela validação e pelos casos. O R10 sugeria rascunhá-los pelo assistente de padrões e passá-los por proposta de edição. Isso exigiria aprovar três propostas, o que é decisão do aprovador, e o resultado no repositório seria o mesmo.
- *Alternativa:* criar os padrões como propostas de edição pendentes e deixar a aprovação para a pessoa. Fica como opção se o time preferir que padrão novo sempre passe por aprovação.

**2. Os saltos dos padrões novos.**
- `TRIAGEM-IDENTIDADE` (`start_type: Identity`):
  - `scope` (LOCATED_IN) e `hierarchy` (CHILD_OF\*5);
  - `resource`: `Compute -USES_IDENTITY-> Identity`, ao contrário;
  - `resource_scope`: o LOCATED_IN do `resource`;
  - `credentials`: AUTHENTICATES_AS, ao contrário;
  - `assumable_identities` (CAN_ASSUME\*3);
  - `reach` (ACCESSES, de `start` e de `assumable_identities`) e `reach_scope`.

  Os fatos têm a `target: start` (`identity_incidents`) e os grupos `credential_incidents`, `resource_findings`, `reach_findings` e `reach_incidents`.

  A identidade do alerta é o próprio início, por isso não há salto `identity`. `alert_entities` já pega o `start`.
- `TRIAGEM-CREDENCIAL` (`start_type: Credential`):
  - `identity`: AUTHENTICATES_AS;
  - depois, os mesmos saltos do padrão da identidade, partindo de `identity`.

  Os fatos são `credential_incidents` (`target: start`), `identity_incidents` e os achados e incidentes do alcance.
- `TRIAGEM-IMAGEM` (`start_type: Image`):
  - `repository` (BUILT_FROM);
  - `image_owner` e `image_business_unit` (OWNED_BY e BELONGS_TO a partir de `start`);
  - `repository_owner` e `repository_business_unit`;
  - `resource`: `Compute -RUNS_IMAGE-> Image`, ao contrário;
  - `scope` e `service` do `resource`;
  - `identity` (USES_IDENTITY do `resource`), `assumable_identities` e `reach`.

  Os fatos são `image_findings` (`target: start`), `repository_findings`, `resource_findings`, `resource_incidents` e `reach_findings`.

Os nomes `resource` e `identity` seguem a convenção (requisito da spec), e `alert_entities` não muda.

**3. A lista de tipos vem da ontologia em uso.**
`GET /api/agent/triage/types` (testador) devolve, para cada padrão `TRIAGEM-*`:
- o `start_type`;
- o padrão;
- os subtipos que caem nele, com o mesmo cálculo de `triage_pattern`;
- um exemplo.

O exemplo fica numa tabela pequena do portal, por tipo, com os valores do cenário sintético. Ele não vai para o padrão, para não mudar a gramática da COGL nesta change. Um tipo sem exemplo aparece sem ele.

A tela troca o campo de texto por uma lista. Os subtipos ficam como opções separadas, como `HumanIdentity` e `WorkloadIdentity`, porque a resolução por nome procura pelo rótulo do tipo e fica mais precisa com o subtipo.

**4. O prompt fala da entidade do alerta.**
Duas trocas em `TRIAGE_SYSTEM`:
- "the context of the resource" passa a ser "the context of the alert's entity (a resource, an identity, a credential or an image)";
- "Call attack_paths with the alert's resource and identity" passa a ser "with the alert's entity, resource and identity".

O relatório não muda de forma.

**5. Casos e gabarito.**
- O gerador calcula os valores esperados das três triagens a partir do próprio plano, sem usar o código testado: os saltos principais e os fatos.
- `tests/test_scenario.py` roda cada padrão contra o gabarito.
- Os três casos em `cases/` são gravados com os IDs esperados, no formato dos casos atuais, e passam na suíte de casos.

## Risks / Trade-offs

- **Nomes repetidos:** a `api-checkout-role` existe em duas contas. Sem escopo, a triagem lista as duas e pede o escopo, como já faz com o IP. O exemplo da tela traz o escopo `pagamentos-prod`.
- **Imagem pelo nome:** o nome vale para as duas tags. O exemplo usa o digest, e a regra de ambiguidade cobre o resto.
- **Saltos que não alcançam nada,** como "quem usa" a identidade de uma pessoa: aparecem como lacuna de dados no relatório, o que é o esperado e não um erro.
- **Padrões fora do fluxo de aprovação:** ver a decisão 1.
