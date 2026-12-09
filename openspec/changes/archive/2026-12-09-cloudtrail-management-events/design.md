# Design

## Context

- **Os fatos hoje:** `Finding`, `Incident`, `Risk`, `NetworkFlow` e `DataAccess`, cada um num índice (`FACT_ROOTS` em `context/load.py`). Um fato aponta para o grafo pelo `context.target.id` e, no `DataAccess`, pelo `context.actor.id` (`PERFORMED_BY`).
- **Os padrões** têm saltos de fatos com `within: P1D` (T1530, T1485). O T1078, o T1078.004, o T1199 e a triagem de identidade só têm `Incident` e `Finding`.
- **O CloudTrail real:**
  - um `AssumeRole` traz a role em `resources`;
  - um `CreateAccessKey` traz o usuário em `requestParameters.userName`, e às vezes em `resources`;
  - a integração do Elastic mapeia `resources` para `aws.cloudtrail.resources.arn` e deixa `request_parameters` como texto.
- **As bases públicas (R27)** já são convertidas para o formato da integração, e o R29 trouxe o resultado da chamada para o fato.

## Goals / Non-Goals

**Goals:**
- As chamadas de gerenciamento como fatos ligados ao ator e ao alvo, nos padrões de identidade.
- Medir o pipeline com o flaws.cloud inteiro.

**Non-Goals:**
- Extrair o alvo de `request_parameters`, porque o texto varia por ação. Fica para depois, por ação, se o relatório mostrar que faz falta.
- Criar nós a partir das chamadas no grafo do projeto. No experimento, o grafo continua nascendo do log, como na primeira fatia.
- Alertas por regra, como chave criada fora do horário.

## Decisions

**1. Um tipo de fato novo, `ApiCall`, e não um `DataAccess` mais largo.**
- `DataAccess` responde "quem leu ou apagou o dado". `ApiCall` responde "quem mudou o controle". Os padrões e a tela de acessos observados filtram por tipo, e misturar os dois exigiria filtro em todo lugar.
- O nome segue o idioma da ontologia (inglês) e não amarra à AWS: um log de auditoria do GCP ou do Azure cabe no mesmo tipo.

**2. Relações `ACTS_ON` (alvo) e `PERFORMED_BY` (ator).**
- `PERFORMED_BY` passa a aceitar `ApiCall`.
- `ACTS_ON` é nova: vai de `ApiCall` para `Identity`, `Credential` ou `Resource`, usando o `context.target.id`.
- *Alternativa:* reaproveitar `TOUCHES`. Foi descartada porque `TOUCHES` vai para `DataStore`, e o alvo de uma chamada de gerenciamento é quase sempre uma identidade.

**3. O alvo vem só de `aws.cloudtrail.resources.arn`.**
- Ele é o que a integração estrutura.
- O adaptador resolve o alvo como `Identity` ou `Resource`, com a normalização `assumed_role_arn`, nos mesmos moldes do `cloudtrail_data`.
- Um alvo que o grafo não conhece vai para as pendências.

**4. Um adaptador separado, `cloudtrail_management`, com índice bruto próprio.**
- A integração do Elastic põe tudo num índice só. A carga do projeto lê uma fonte por adaptador, então a conversão (no experimento) e o cenário sintético separam as fontes.
- Em produção, a separação vira um filtro na leitura do índice da integração (`event.provider` e `event.action`). Isso fica anotado para a etapa de dados reais da empresa, e não muda nada agora.

**5. Padrões: um salto por identidade, `within: P1D`.**
- `identity_api_calls` (`ApiCall` `PERFORMED_BY` `Identity`) entra no T1078, no T1078.004 e na TRIAGEM-IDENTIDADE.
- O T1199 ganha também `assumed_by` (`ApiCall` `ACTS_ON` `Identity`).
- O gabarito do cenário (`expected_techniques`) ganha esses saltos.

**6. Volume no experimento.**
- O `run.py` carrega o flaws.cloud com a mesma carga do projeto, em lotes. O relatório traz o tempo, os fatos e o tamanho em disco de `api_calls` (`_cat/indices`), e a conferência da divisão entre os bancos.
- Se a memória do `run.py` passar de alguns GB, porque a carga lê a fonte inteira para a memória, o relatório registra isso. Um leitor em fluxo fica como achado, e não entra nesta change.

## Risks / Trade-offs

- **Alvo sem `resources`.** Muitas ações não trazem `resources` (por exemplo `CreateAccessKey` sem o usuário). → O fato fica sem alvo, e o relatório conta quantos ficaram assim por ação.
- **Memória com 1,9 milhão de documentos.** → A medida diz se precisa de leitura em fluxo, e o experimento roda fora do CI.
- **Contagens dos testes:** os índices passam a incluir `api_calls`. → Os testes que listam índices de fatos são atualizados.
