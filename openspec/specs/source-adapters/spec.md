# source-adapters Specification

## Purpose

Traduz cada fonte bruta para tipos, IDs canônicos e relações da ontologia por meio de um arquivo declarativo por fonte, para que incluir ou corrigir uma fonte não exija código novo.

## Requirements

### Requirement: Adaptador declarado por fonte
Cada fonte bruta SHALL ter um arquivo de adaptador versionado no git que declare o índice de origem, os campos que identificam entidades (campo, tipo da ontologia, normalização) e as regras de relação (campo de origem, relação, campo de destino). O adaptador MUST usar só tipos e relações que existem na ontologia.

#### Scenario: Adaptador válido
- **WHEN** o validador roda sobre um adaptador que só cita tipos e relações da ontologia
- **THEN** o validador passa sem erro

#### Scenario: Adaptador cita tipo inexistente
- **WHEN** um adaptador declara um campo mapeado para um tipo que não existe na ontologia
- **THEN** o validador falha e informa o arquivo, o campo e o tipo desconhecido

#### Scenario: Relação incompatível com os tipos
- **WHEN** uma regra de relação liga campos cujos tipos não são aceitos pelos lados `de` e `para` da relação
- **THEN** o validador falha e informa a regra e os tipos esperados

### Requirement: Normalizações declaradas e finitas
As normalizações que um adaptador pode usar SHALL vir de uma lista fechada e documentada (por exemplo, minúsculas, sufixo de ARN, URL de repositório canônica, prefixo de projeto), e cada uma MUST ser determinística.

#### Scenario: Normalização conhecida
- **WHEN** um adaptador mapeia `asset.cloud.instance_id` com a normalização de ID de instância para ARN
- **THEN** a carga produz o ARN canônico do recurso a partir do valor bruto

#### Scenario: Normalização desconhecida
- **WHEN** um adaptador declara uma normalização fora da lista
- **THEN** o validador falha e informa a normalização desconhecida

### Requirement: Carga aplica adaptadores sem código por fonte
A carga SHALL ler os documentos brutos de cada fonte com adaptador e produzir o alvo canônico de cada fato e as arestas declaradas, sem código específico de fonte.

#### Scenario: Fato bruto ganha alvo canônico
- **WHEN** um achado bruto do Snyk traz `project.name` igual a `org-sintetica/api-checkout` e o adaptador mapeia esse campo para `Repository`
- **THEN** o fato carregado tem `context.target.id` igual à URL canônica do repositório e herda a BU dele

#### Scenario: Valor sem correspondência
- **WHEN** o valor normalizado de um campo mapeado não corresponde a nenhuma entidade do grafo
- **THEN** o documento é carregado sem alvo e o caso entra na lista de pendências com a fonte, o campo e o valor

### Requirement: Arestas de adaptador são rastreáveis
Toda aresta criada por regra de adaptador SHALL levar `source`, `since`, a identificação da regra que a criou e a versão da ontologia em vigor na carga.

#### Scenario: Aresta com origem
- **WHEN** a carga cria uma aresta a partir de uma regra de adaptador
- **THEN** a aresta tem `source` igual à fonte do adaptador, `rule` igual ao identificador da regra e `ontology_version` igual à versão carregada

#### Scenario: Desfazer uma regra
- **WHEN** uma regra é retirada do adaptador e a carga roda de novo
- **THEN** nenhuma aresta com aquela `rule` continua no grafo
