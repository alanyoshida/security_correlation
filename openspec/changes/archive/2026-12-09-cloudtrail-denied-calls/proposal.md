# Proposal

## Why

O adaptador `cloudtrail_data` não lê o resultado da chamada (`event.outcome`) nem o código do erro. A integração AWS do Elastic traz as chamadas negadas junto com as outras. Em produção, uma leitura negada (`AccessDenied`) viraria um fato `DataAccess` igual a uma leitura que aconteceu, e apareceria nos acessos observados (R26) e nos padrões T1530 e T1485 como acesso.

A primeira fatia das bases públicas (R27) mostrou o tamanho do ruído: 78% das chamadas do flaws.cloud deram erro, de gente testando credenciais vazadas. O defeito precisa ser corrigido antes de qualquer CloudTrail real entrar no pipeline.

## What Changes

- **O fato guarda o resultado.** Todo `DataAccess` passa a ter `data_access.outcome`, com `success` ou `failure`, e `data_access.error` com o código do erro quando há.
  - O `cloudtrail_data` lê `event.outcome` e `aws.cloudtrail.error_code`.
  - O `db_audit` lê `event.outcome`.
  - Um documento sem `event.outcome` fica sem o campo, e as consultas o contam como bem-sucedido, que é o comportamento de hoje.
- **Acessos observados:** os pares e o total contam só os acessos bem-sucedidos. As tentativas negadas vêm à parte, agregadas pelo mesmo par identidade → recurso, com contagem, primeira e última tentativa e os códigos de erro. A tela mostra "N tentativas negadas" e lista os pares, sem desenhar aresta.
- **Padrões e agente:**
  - os fatos `DataAccess` dos padrões T1530 e T1485 continuam vindo todos, porque uma tentativa negada também é sinal, mas cada fato traz o resultado;
  - a descrição da ferramenta de busca de fatos passa a citar `data_access.outcome`, para o agente separar o que aconteceu do que foi tentado.
- **Cenário sintético:** ganha duas leituras negadas da `api-antifraude-role` no `comprovantes-pagamentos`, na madrugada do alerta, com IDs fixos depois da numeração. O gabarito passa a trazer o resultado de cada acesso.
- **Bases públicas (R27):** as chamadas negadas passam pelo adaptador como os outros documentos. A fonte à parte `cloudtrail_denied` sai do experimento.

## Capabilities

### New Capabilities
(nenhuma)

### Modified Capabilities
- `data-access`: o fato traz o resultado e o código do erro.
- `observed-access`: os pares contam só os acessos bem-sucedidos, e as tentativas negadas vêm à parte.
- `public-datasets`: as chamadas negadas passam pelo adaptador.

## Impact

- **Ontologia:**
  - `ontology/adapters/cloudtrail_data.yaml` e `db_audit.yaml`;
  - a descrição do `DataAccess` em `ontology/ontology.yaml`.
- **Código:**
  - `context/load.py`: o mapeamento de `data_access.outcome` e `data_access.error`;
  - `context/toolbox.py`: a descrição da busca de fatos;
  - `portal/api/observed_access.py`;
  - `portal/web/src/screens/GraphScreen.tsx`.
- **Cenário e experimentos:**
  - `synthetic/generate.py` e os dados gerados;
  - `experiments/public-datasets/to_ecs.py` e `run.py`.
- **Testes:**
  - os de acesso a dados e de acessos observados;
  - as contagens do índice `data_access`, que passa de 117 para 119;
  - os das bases públicas.
- **Documentação:** `docs/portal.md` (acessos observados) e o roadmap.
