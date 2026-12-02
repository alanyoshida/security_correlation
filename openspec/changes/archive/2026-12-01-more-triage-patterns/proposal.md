## Why

A triagem só sabe começar por um IP (`TRIAGEM-IP`) ou por um recurso (`TRIAGEM-RECURSO`). Muitos alertas de cloud nomeiam outra coisa:
- uma identidade: uma role usada fora do padrão;
- uma credencial: uma chave de acesso vazada ou usada de um lugar estranho;
- uma imagem: uma imagem com vulnerabilidade crítica publicada no registro.

Hoje, para esses alertas, a triagem é recusada ("não há padrão de triagem para o tipo"), e o analista precisa achar o recurso à mão antes de começar. É o item R10 do roadmap.

## What Changes

- **Três padrões de triagem novos**, na mesma forma dos atuais:
  - **`TRIAGEM-IDENTIDADE`** (início: `Identity`):
    - onde a identidade está e de quem é, pela conta e pela cadeia de escopos;
    - quem a usa (os recursos, pelo `USES_IDENTITY` ao contrário) e as credenciais dela;
    - em quais identidades ela se transforma e o que ela alcança;
    - os fatos: incidentes da identidade e das credenciais, e achados e incidentes do que ela alcança e de quem a usa.
  - **`TRIAGEM-CREDENCIAL`** (início: `Credential`):
    - a identidade em que a credencial autentica;
    - daí, o mesmo que a identidade: onde está, quem mais a usa, em quem se transforma e o que alcança;
    - os incidentes da credencial e da identidade.
  - **`TRIAGEM-IMAGEM`** (início: `Image`):
    - onde a imagem roda (os recursos, pelo `RUNS_IMAGE` ao contrário), em qual conta e de quem;
    - de qual repositório vem, e o dono e a unidade de negócio da imagem e do repositório;
    - a identidade de quem a roda e o que ela alcança;
    - os achados da imagem, do repositório e dos recursos, e os incidentes desses recursos.
- **Os padrões seguem a convenção de nomes da triagem:** o salto do recurso se chama `resource` e o da identidade, `identity`. Assim a triagem continua achando os caminhos de ataque pelo recurso ou pela identidade do alerta sem código novo.
- **Triagem no portal:**
  - o campo "Tipo" vira uma lista com os tipos que têm padrão de triagem, vinda da ontologia em uso;
  - cada tipo traz um exemplo do cenário sintético;
  - um subtipo, como `HumanIdentity` ou `WorkloadIdentity`, usa o padrão do tipo de cima, como já acontece com `Workload` e `TRIAGEM-RECURSO`.
- **Prompt da triagem:** passa a falar da "entidade do alerta", e não só do recurso.
- **Casos de teste e gabarito:** um caso por padrão novo, sobre os dados sintéticos que já existem, com os valores esperados no gabarito do gerador. Os casos são estes:
  - a role `api-checkout-role`;
  - a chave `AKIASYNTEXEMPLO00001`, da `ana.exemplo`;
  - a imagem do `api-checkout`.
- **Documentação:** um passo do roteiro com a triagem de uma credencial; o R10 no roadmap.

Fora do escopo:
- padrões de triagem para endereços externos (`ExternalEndpoint`), repositórios e escopos;
- dados sintéticos novos;
- mudanças no MCP de investigação, que já lista todo padrão da pasta.

## Capabilities

### New Capabilities
- `triage-patterns`: os padrões de triagem por tipo de observável: identidade, credencial e imagem, o que cada um responde e a convenção dos saltos `resource` e `identity`.

### Modified Capabilities
- `triage-assistant`: a triagem aceita os tipos que têm padrão de triagem, escolhidos numa lista, e o relatório fala da entidade do alerta, que pode não ser um recurso.

## Impact

- **Ontologia:** três arquivos novos em `ontology/patterns/`. A ontologia em si não muda.
- **Casos:** três casos novos em `cases/`.
- **Gabarito:** `synthetic/generate.py` ganha os valores esperados das três triagens.
- **Portal:**
  - `portal/api/assistants.py`: o prompt e um endpoint, ou um campo, com os tipos que têm padrão de triagem;
  - `portal/web/src/screens/TriageScreen.tsx`: a lista de tipos com o exemplo.
- **Testes:** os padrões sobre os dados (`tests/test_scenario.py`), a escolha do padrão por tipo e a lista de tipos (`tests/test_portal_assistants.py`) e a interface.
- **Sem migração:** `TRIAGEM-IP` e `TRIAGEM-RECURSO` não mudam.
