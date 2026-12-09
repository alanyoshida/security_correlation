# Proposal

## Why

A primeira fatia das bases públicas (R27) leu só as chamadas de objeto do S3. Ficaram de fora 95% do flaws.cloud e 91% do Invictus, que são eventos de gerenciamento do CloudTrail: `AssumeRole`, `CreateAccessKey`, `PutBucketPolicy`, `RunInstances`, `GetCallerIdentity` e outros.

Esses eventos importam por dois motivos:
- **Sinais que os padrões pedem e nenhum log traz hoje.** Os padrões T1078, T1078.004, T1199 e a triagem de identidade perguntam, no campo `activity`, por credenciais criadas, roles assumidas e políticas alteradas. Hoje a resposta só pode vir do analista.
- **Volume de verdade.** Com 1,9 milhão de eventos e 78% de chamadas negadas, o flaws.cloud é o teste de carga que a primeira fatia não conseguiu fazer.

## What Changes

- **Novo tipo de fato `ApiCall`, no índice `api_calls`.** Cada chamada de gerenciamento vira um fato, só no Elasticsearch, seguindo a regra do R25: nenhuma aresta no grafo. O fato tem:
  - a ação, o serviço e o resultado (`success` ou `failure`, com o erro), como no R29;
  - o ator (`PERFORMED_BY`, a identidade que chamou);
  - o alvo, quando o CloudTrail traz em `resources` (`ACTS_ON`, por exemplo a role assumida, o usuário que ganhou a chave ou o bucket da política).
- **Um adaptador novo, `cloudtrail_management`.** Ele lê o formato da integração AWS do Elastic. As chamadas de objeto do S3 continuam no `cloudtrail_data`, e o adaptador novo cuida do resto.
- **Os padrões ganham um salto de fatos.** T1078, T1078.004, T1199 e a triagem de identidade passam a trazer as chamadas da identidade no dia do alerta. No T1199, entram também as chamadas sobre a identidade, ou seja, quem a assumiu.
- **Cenário sintético:** ganha alguns eventos de gerenciamento com gabarito, como a `api-checkout-role` assumindo a `conciliacao-cross-role` e o `ana.exemplo` criando uma chave de acesso, e uma tentativa negada.
- **Bases públicas:**
  - a conversão passa a manter os eventos de gerenciamento;
  - o experimento carrega o flaws.cloud inteiro nos bancos do experimento;
  - o relatório mede o tempo, o tamanho do índice e a conferência da divisão entre os bancos.
- **Agente:** a busca de fatos passa a conhecer o índice `api_calls` e os campos dele. Continua sem dado real para LLM.

## Capabilities

### New Capabilities
- `api-calls`: chamadas de gerenciamento da cloud como fatos, com ator, alvo e resultado, nos padrões de identidade.

### Modified Capabilities
- `public-datasets`: a conversão mantém os eventos de gerenciamento, e o experimento mede o volume do flaws.cloud.

## Impact

- **Ontologia:**
  - o tipo `ApiCall`;
  - as relações `ACTS_ON` e `PERFORMED_BY` (esta passa a aceitar `ApiCall`);
  - `ontology/adapters/cloudtrail_management.yaml`;
  - os padrões T1078, T1078.004, T1199 e TRIAGEM-IDENTIDADE.
- **Código:**
  - `context/load.py` (`FACT_ROOTS` e o mapeamento);
  - `context/toolbox.py`;
  - `synthetic/generate.py`;
  - `experiments/public-datasets/` (`to_ecs.py`, `run.py`, relatório).
- **Testes:** cenário, padrões, adaptador, busca do agente, bases públicas e as contagens de índices.
- **Documentação:** `docs/roteiro-investigacao.md`, o portal (o índice novo na busca de fatos) e o roadmap.
