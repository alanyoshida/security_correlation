## MODIFIED Requirements

### Requirement: Busca no Elasticsearch só de leitura
A ferramenta de busca SHALL aceitar só os índices de fatos, as consultas `bool`, `term`, `terms`, `range`, `match`, `exists` e `ids`, as agregações `terms`, `date_histogram`, `cardinality`, `value_count`, `min` e `max`, e no máximo 50 documentos e 50 baldes. Qualquer outra chave, script ou índice MUST ser recusada antes de chegar ao Elasticsearch, com o motivo.

#### Scenario: Agregação por severidade
- **WHEN** o agente conta os achados abertos do repositório do `api-checkout` por severidade
- **THEN** a ferramenta devolve os baldes e o total

#### Scenario: Script recusado
- **WHEN** a consulta tem `script` ou aponta para o índice `portal-audit`
- **THEN** a ferramenta recusa com o motivo, sem consultar o Elasticsearch

#### Scenario: Acessos a dados por operação
- **WHEN** o agente conta, no índice `data_access`, os acessos ao `comprovantes-pagamentos` na madrugada do alerta por operação e por ator
- **THEN** a ferramenta devolve os baldes e o total
