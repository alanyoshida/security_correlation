# Proposal: logs de acesso a dados (R22)

## Why

Os padrões `T1530` e `T1485` dizem quem *pode* ler ou apagar um banco ou bucket, mas não quem *de fato* leu ou apagou. Esse é o dado que o mapa de cobertura marca como `data_access_logs` em várias técnicas (`T1530`, `T1213`, `T1485`, `T1486`, `T1619`, `T1074.002`). Logs de acesso a dados são muitos, então eles não devem entrar no banco de grafo: o grafo guarda a estrutura (quem pode acessar o quê), e o Elasticsearch guarda os eventos.

## What Changes

- **Um tipo de fato novo, `DataAccess`, no índice `data_access` do Elasticsearch.** Cada leitura, escrita, exclusão ou listagem num bucket ou banco vira um documento com:
  - a operação normalizada (`read`, `write`, `delete`, `list`) e a ação original;
  - o instante, a origem (IP e user agent) e a fonte;
  - o recurso acessado como alvo;
  - a identidade que agiu como ator.
- **Nada no Neo4j.** A carga desses logs não cria nós nem arestas. A ligação com o grafo é pelos IDs: o documento guarda o ID do recurso e o ID da identidade, e a investigação junta os dois na hora da consulta.
- **O fato passa a poder ter um ator, além do alvo.**
  - O adaptador declara a entidade do ator (`fact.actor`).
  - A ontologia declara em qual campo do documento cada relação de fatos guarda o ID (`field`). Assim, `TOUCHES` busca pelo recurso e `PERFORMED_BY` busca pela identidade.
- **Um grupo de fatos do padrão pode ter uma janela (`within`).** Ela limita os fatos ao período antes do instante da investigação, porque eventos sem janela trariam o histórico inteiro.
- **Duas fontes sintéticas com adaptadores:**
  - `cloudtrail_data`, eventos de dados do S3 no formato da integração AWS CloudTrail do Elastic;
  - `db_audit`, auditoria de banco no formato do RDS.
  
  O cenário ganha uma história: na madrugada do alerta, a `api-checkout-role` lê muitos objetos do `comprovantes-pagamentos` e a `worker-conciliacao-role` apaga objetos e linhas. Há também leituras de rotina dias antes, fora da janela, e um evento de uma identidade desconhecida, que vai para as pendências.
- **Os padrões `T1530` e `T1485` ganham grupos de fatos de acesso.** O `T1530` mostra quem acessou o armazenamento. O `T1485` mostra os acessos aos dados alcançados e o que a identidade fez. Os casos dos dois são regravados e o gabarito cresce.
- **A busca no Elasticsearch do agente passa a aceitar o índice `data_access`.**
- **O mapa de cobertura é revisto** nas técnicas que esperavam `data_access_logs`.

## Capabilities

### New Capabilities
- `data-access`: os logs de acesso a dados como fatos só no Elasticsearch, com alvo e ator, a janela da investigação e a regra de não tocar o grafo.

### Modified Capabilities
- `ontology-language`: a relação de fatos declara o campo do documento que guarda o ID, e o grupo de fatos do padrão aceita `within`.
- `source-adapters`: o fato do adaptador pode declarar um ator, que entra no documento e nas pendências como o alvo.
- `technique-patterns`: `T1530` e `T1485` trazem os acessos de fato.
- `investigation-agent`: a busca no Elasticsearch aceita o índice `data_access`.

## Impact

- **Ontologia:** `ontology/ontology.yaml` ganha o tipo `DataAccess`, as relações `TOUCHES` e `PERFORMED_BY` e o atributo `field` nas relações de fatos.
- **COGL:** a gramática de adaptador (`fact.actor`), a de padrão (`within` em `facts`) e a de ontologia (`field` em relação de fatos), com o documento de referência, o validador e o servidor de linguagem.
- **Carga:** `context/adapt.py` grava `context.actor`, e `context/load.py` ganha o mapeamento dos campos novos do índice.
- **Busca:** `context/tools.py` (`search_facts_with_totals`) usa o campo da relação e a janela. Isso vale para a triagem, os padrões, o portal e o MCP.
- **Dados sintéticos:** `synthetic/generate.py` gera as duas fontes e o gabarito.
- **Casos:** os casos de `T1530` e `T1485` em `cases/` são regravados.
- **Docs:** o roteiro de investigação, o mapa de cobertura (`docs/attack-coverage/coverage.yaml` e `docs/cobertura-attack.md`) e o roadmap.
- **Fora do escopo:** qualquer resumo dos acessos no Neo4j, a ingestão real de CloudTrail ou auditoria de banco (depende do aval da segurança), os eventos de API de controle (`cloud_api_events`), e o padrão da `T1213`.
