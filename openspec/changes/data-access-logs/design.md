# Design: logs de acesso a dados (R22)

## Context

Hoje os fatos têm um alvo só:
- **Adaptador:** o adaptador da COGL resolve as entidades do documento bruto, e `build_fact` (`context/adapt.py`) grava em `context.target` a primeira entidade resolvida da lista `fact.target`.
- **Busca:** `search_facts_with_totals` (`context/tools.py`) filtra sempre por `context.target.id` e pelo tipo do fato, ordena do mais recente para o mais antigo e devolve o total. Não há janela de tempo nos fatos: só os saltos têm `observed_within`.
- **Quem usa a busca:** a investigação (`context/investigate.py`), os caminhos de ataque, as ferramentas do agente (`context/toolbox.py`) e o MCP. Eles também usam `search_facts` (`context/tools.py`).

Os fluxos de rede (R8) têm uma etapa de carga própria porque resolvem a origem pelo endereço e pelo instante. Eles também gravam o resumo `CONNECTS_TO` no Neo4j. Os logs de acesso não precisam de nenhum dos dois:
- eles trazem a identidade e o recurso pelo nome ou pelo ARN;
- a conversa decidiu que nada deles vai para o grafo (proposal, Why).

## Goals / Non-Goals

**Goals:**
- O fato de acesso é buscável tanto pelo recurso quanto pela identidade, com o mesmo mecanismo das outras buscas de fatos.
- A carga passa por adaptadores declarados, sem código por fonte.
- O volume não chega ao grafo, e a busca fica limitada pela janela, pelo limite e pelo total.

**Non-Goals:**
- Agregar os acessos (por exemplo, contagem por ator e operação) dentro dos padrões. O agente já agrega pela busca livre no Elasticsearch, e o portal mostra a lista com o total.
- Retenção ou rotação do índice `data_access`.
- Eventos de controle da nuvem (`cloud_api_events`), como `PutBucketPolicy` e `DeleteBucket`.

## Decisions

**1. O ator é um segundo ID no documento, e não um segundo fato.**
- O documento ganha `context.actor` (`id`, `type`, `name`) ao lado de `context.target`.
- **Alternativa recusada:** gravar dois documentos por evento, um com o recurso como alvo e outro com a identidade. Isso dobraria o volume, que é a preocupação principal, e duplicaria cada evento nas contagens.
- **Alternativa recusada:** gravar o ator só em campos da fonte. A busca dos padrões ficaria presa ao formato de cada fonte.

**2. A relação de fatos declara o campo do ID.**
- `TOUCHES` (`DataAccess` → `DataStore`) não declara `field`, então usa `context.target.id`.
- `PERFORMED_BY` (`DataAccess` → `Identity`) declara `field: context.actor.id`.
- A busca do grupo de fatos usa o campo da relação do grupo. O padrão não precisa saber onde o ID está, e as relações existentes não mudam.
- **Alternativa recusada:** uma chave `by: actor` no grupo de fatos do padrão. Isso espalharia por cada padrão um detalhe que é do tipo de fato.

**3. A janela fica no grupo de fatos (`within`), e não no tipo.**
- O mesmo tipo pode pedir janelas diferentes conforme a técnica. Achados e incidentes continuam sem janela.
- A busca recebe o instante da investigação: `investigate`, `toolbox` e `attack_paths` já têm o `at` da travessia e passam a repassá-lo.
- Sem instante, como numa consulta do agente sem horário, a janela não se aplica e valem o limite e o total.

**4. Duas fontes sintéticas, cada uma com o seu adaptador.**

| Fonte | Formato | Recurso | Identidade |
|---|---|---|---|
| `cloudtrail_data` | evento de dados do S3, como na integração AWS CloudTrail do Elastic | `aws.cloudtrail.resources.arn` (o ARN do bucket, normalização `identity`, chave `id`) | `aws.cloudtrail.user_identity.arn`, que para uma role assumida é `arn:aws:sts::<conta>:assumed-role/<role>/<sessão>` |
| `db_audit` | auditoria do RDS com autenticação IAM | o nome da instância, com chave `last_segment` e escopo `cloud.account.id` | `user.name`, que é o nome da role, com chave `last_segment` e escopo da conta |

- A operação vem da ação pelo mapa de valores do adaptador. Por exemplo, `GetObject` vira `read`, `PutObject` vira `write`, `DeleteObject` e `DeleteObjects` viram `delete`, e `ListObjects` vira `list`. No banco, `SELECT` vira `read`, `INSERT` e `UPDATE` viram `write`, e `DELETE`, `DROP` e `TRUNCATE` viram `delete`.
- O ARN de sessão da role assumida pede uma normalização de valor nova, `assumed_role_arn`, que o transforma em `arn:aws:iam::<conta>:role/<role>`. Ela entra na lista fechada de `cogl/src/cogl/normalizations.py`.

**5. A história do cenário.** Os eventos acontecem na madrugada de 2026-11-20, perto do alerta das 03:12:
- **Leituras:** a `api-checkout-role` lê dezenas de objetos do `comprovantes-pagamentos` entre 03:00 e 03:10. Isso combina com o fluxo para `203.0.113.50` às 03:05 (R8) e com a história da `T1190` e da `T1552.005`.
- **Exclusões:** a `worker-conciliacao-role` apaga objetos do `comprovantes-pagamentos` e linhas do `db-pagamentos` entre 03:05 e 03:12.
- **Rotina:** a `notifica-pagamento-role` faz leituras de rotina nos dias anteriores, fora da janela de um dia.
- **Identidade desconhecida:** um evento de uma role que não existe no grafo, para as pendências.

O volume fica na casa das centenas. É o bastante para o limite e o total aparecerem, sem pesar nos testes. O gabarito (`expected_techniques` e um `expected_data_access`) é calculado pelo gerador a partir dos eventos, e nunca escrito à mão.

**6. Os padrões.** Todos os grupos novos têm `within: P1D`.

| Padrão | Grupo | Alvo | Relação |
|---|---|---|---|
| `T1530` | `data_access` | `start` | `TOUCHES` |
| `T1485` | `identity_activity` | `start` | `PERFORMED_BY` |
| `T1485` | `data_activity` | `data_reach` | `TOUCHES` |

Os casos de `T1530` e `T1485` são regravados pelo portal, numa cópia do projeto, e conferidos contra o gabarito.

**7. Nada no grafo, conferido por teste.** Um teste carrega o cenário com e sem as duas fontes e compara a contagem de nós e arestas do Neo4j. Assim, uma regra de relação esquecida num adaptador (`relationships`) aparece na hora.

## Risks / Trade-offs

- **[Volume real muito maior que o sintético]** → Mitigação: a busca é sempre por IDs, com janela, limite e total. O índice usa `keyword` nos IDs e na operação. A retenção fica para quando houver dado real.
- **[Mudança na linguagem da COGL: `field`, `actor` e `within`]** → Mitigação: os três são opcionais, e o comportamento sem eles é o atual. O documento de referência, o validador, o servidor de linguagem e os testes da COGL mudam juntos.
- **[A busca dos padrões sem `at` traz o histórico inteiro de acessos]** → Mitigação: o limite e o total continuam valendo. O portal e o MCP sempre passam o `at` da travessia.
- **[Regravar os casos de `T1530` e `T1485`]** → Mitigação: os saltos não mudam, só entram grupos de fatos novos. A comparação com o gabarito confere o resto.
- **[A versão da ontologia]** → Decisão na implementação: a versão fica em 0.2.0, como nos fluxos de rede (R8). Tipos e relações novos, sem mudar os existentes, não sobem a versão. Os cálculos de segundo plano (R5) já rodam de novo pela marca da carga da fonte.

## Migration Plan

Não há dado real para migrar. Para aplicar a mudança, basta regenerar o cenário sintético e recarregar. O índice `data_access` nasce na carga. Para desfazer, basta reverter a change e apagar o índice. Como o grafo não é tocado, ele não precisa de nada.
