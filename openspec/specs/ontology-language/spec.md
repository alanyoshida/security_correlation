# ontology-language Specification

## Purpose

Define as palavras, a estrutura e o significado do arquivo da ontologia, para que pessoas e programas leiam e estendam tipos, relações, propriedades e regras do mesmo jeito.

## Requirements

### Requirement: Documento de referência e versão da linguagem
A linguagem SHALL ter um documento de referência que lista cada palavra, onde ela pode aparecer, o que significa e um exemplo. O arquivo da ontologia SHALL declarar a versão da linguagem em `language`, separada da versão do conteúdo em `version`.

#### Scenario: Arquivo declara as duas versões
- **WHEN** uma pessoa abre `ontology/ontology.yaml`
- **THEN** encontra `language` com a versão da linguagem e `version` com a versão da ontologia

#### Scenario: Versão da linguagem desconhecida
- **WHEN** o arquivo declara em `language` uma versão maior que a suportada pelo leitor
- **THEN** a leitura é recusada com mensagem que diz a versão encontrada e a suportada

#### Scenario: Toda palavra aceita está documentada
- **WHEN** a lista de palavras da gramática é comparada com o documento de referência
- **THEN** nenhuma palavra da gramática falta no documento, e nenhuma do documento falta na gramática

### Requirement: Palavras em inglês alinhadas ao LinkML
A linguagem SHALL usar palavras em inglês. Onde o conceito for o mesmo do LinkML, SHALL usar a palavra do LinkML com o mesmo sentido: `is_a`, `abstract`, `mixin`, `mixins`, `attributes`, `range`, `required`, `multivalued`, `enums`, `permissible_values`, `rules`, `preconditions`, `postconditions`, `slot_conditions`, `description`. O documento de referência SHALL marcar quais palavras vêm do LinkML e quais são próprias.

#### Scenario: Herança escrita com a palavra do LinkML
- **WHEN** um tipo declara `is_a: Compute`
- **THEN** ele é tratado como subtipo de `Compute`

#### Scenario: Palavra antiga em português
- **WHEN** um arquivo usa `pai`, `abstrato` ou outra palavra da versão anterior
- **THEN** a leitura é recusada e a mensagem indica a palavra nova correspondente

### Requirement: Tipos com herança e tipo abstrato
A linguagem SHALL permitir declarar tipos em `types`, cada um com no máximo um pai em `is_a`. Um tipo marcado `abstract: true` SHALL NOT ter nós diretos. Um tipo sem pai é uma raiz e SHALL declarar `storage` e `key`; os descendentes herdam os dois.

#### Scenario: Subtipo herda o armazenamento da raiz
- **WHEN** `VirtualMachine` declara `is_a: Compute` e `Compute` declara `is_a: Resource`, que tem `storage: graph`
- **THEN** `VirtualMachine` é tratado como entidade do grafo

#### Scenario: Tipo de fatos declara o índice
- **WHEN** uma raiz declara `storage: facts`
- **THEN** ela também declara `index`, e os descendentes usam esse índice

### Requirement: Propriedades declaradas
A linguagem SHALL permitir declarar as propriedades de um tipo e de uma relação em `attributes`, cada uma com `range` (texto, número, booleano, data e hora, ou o nome de um enum), `required` e `multivalued` opcionais. As propriedades que toda relação carrega SHALL ser declaradas uma vez, em `edge_properties`. Um subtipo herda as propriedades do pai e dos mixins.

#### Scenario: Propriedade obrigatória de um tipo
- **WHEN** `Image` declara `attributes: {digest: {required: true}}`
- **THEN** todo nó `Image` precisa ter `digest`

#### Scenario: Propriedade de relação
- **WHEN** `ACCESSES` declara `attributes: {level: {range: AccessLevel, required: true}}`
- **THEN** toda aresta `ACCESSES` precisa ter `level` com um valor de `AccessLevel`

#### Scenario: Propriedade herdada
- **WHEN** `Resource` declara a propriedade `environment` e `Bucket` descende de `Resource`
- **THEN** `environment` é uma propriedade válida de `Bucket`

### Requirement: Listas de valores
A linguagem SHALL permitir declarar listas de valores em `enums`, cada uma com `permissible_values`, e usar o nome da lista como `range` de uma propriedade.

#### Scenario: Lista usada como faixa de valores
- **WHEN** `enums` declara `ScopeLevel` com `organization`, `group` e `scope`, e `Scope.level` tem `range: ScopeLevel`
- **THEN** só esses três valores são aceitos em `level`

#### Scenario: Valor com descrição
- **WHEN** um valor de `permissible_values` declara `description`
- **THEN** o arquivo é aceito e a descrição não muda a validação

### Requirement: Mixins
A linguagem SHALL permitir declarar um tipo com `mixin: true` e aplicá-lo a outros tipos com `mixins: [...]`. Um mixin SHALL NOT ter nós diretos nem `storage`. Um tipo que aplica um mixin recebe as propriedades dele e SHALL ser aceito onde o mixin é origem ou destino de uma relação.

#### Scenario: Mixin como origem de relação
- **WHEN** `Ownable` é um mixin, `Image` declara `mixins: [Ownable]` e `OWNED_BY` declara `from: [Ownable]`
- **THEN** uma aresta `OWNED_BY` que parte de um nó `Image` é válida

#### Scenario: Tipo novo entra na relação só pelo mixin
- **WHEN** um tipo novo declara `mixins: [Ownable]`
- **THEN** ele passa a ser aceito como origem de `OWNED_BY` sem que a relação seja editada

### Requirement: Relações como elemento próprio
A linguagem SHALL declarar cada relação em `relationships`, com `name`, `from` e `to` (listas de tipos ou mixins), e opcionalmente `description`, `attributes`, `transitive`, `storage` e `proposal`. Um nó é aceito num lado da relação quando o tipo dele, um ancestral ou um mixin aplicado está na lista. Sem `storage`, a relação é aresta do grafo; com `storage: facts`, é o ID do alvo guardado no documento.

#### Scenario: Relação com vários tipos de origem
- **WHEN** `LOCATED_IN` declara `from: [Resource, Identity]` e `to: [Scope]`
- **THEN** uma aresta de `Bucket` para `Scope` é válida, e uma de `Image` para `Scope` não é

#### Scenario: Relação transitiva
- **WHEN** `CHILD_OF` declara `transitive: true`
- **THEN** as ferramentas de investigação podem segui-la repetidamente até o limite pedido

#### Scenario: Relação de fatos
- **WHEN** `AFFECTS` declara `storage: facts`
- **THEN** ela não é gravada como aresta no grafo

### Requirement: Restrições declaradas na relação
A linguagem SHALL permitir declarar em uma relação `required_from`, a lista de tipos cujos nós precisam ter pelo menos uma aresta vigente dessa relação, e `single_source: true`, que diz que um destino só pode ter uma origem ao mesmo tempo.

#### Scenario: Tipo que precisa ter a relação
- **WHEN** `LOCATED_IN` declara `required_from: [Resource]`
- **THEN** um nó de tipo descendente de `Resource` sem aresta `LOCATED_IN` vigente é um defeito

#### Scenario: Um destino, uma origem por vez
- **WHEN** `HAS_ADDRESS` declara `single_source: true` e dois recursos têm arestas para o mesmo endereço com períodos que se sobrepõem
- **THEN** a sobreposição é um defeito

#### Scenario: Mesma origem em períodos diferentes
- **WHEN** dois recursos têm arestas para o mesmo endereço e a primeira termina antes de a segunda começar
- **THEN** não há defeito

### Requirement: Regras condicionais
A linguagem SHALL permitir declarar `rules` em um tipo, em uma relação ou em `edge_properties`. Cada regra tem `description`, `preconditions` e `postconditions`, ambos com `slot_conditions`. As condições aceitas SHALL ser `equals_string`, `equals_number`, `required`, `minimum_value`, `maximum_value` e `range`.

#### Scenario: Ligação inferida exige confiança
- **WHEN** `edge_properties` declara a regra "se `source` é `inferred`, `confidence` é obrigatória"
- **THEN** uma aresta com `source: inferred` e sem `confidence` é um defeito, e uma com `source: cartography` e sem `confidence` não é

#### Scenario: Regra nova sem código
- **WHEN** uma pessoa acrescenta uma regra condicional ao arquivo usando as condições aceitas
- **THEN** a regra passa a ser conferida nos dados sem alteração de código

#### Scenario: Condição fora da lista
- **WHEN** uma regra usa uma condição que a linguagem não define
- **THEN** o arquivo é recusado com mensagem que lista as condições aceitas

### Requirement: Chaves únicas
A linguagem SHALL permitir declarar em um tipo `unique_keys`, cada uma com a lista de propriedades cujo conjunto de valores não pode se repetir entre nós desse tipo.

#### Scenario: Digest único
- **WHEN** `Image` declara uma chave única sobre `digest`
- **THEN** dois nós `Image` com o mesmo `digest` são um defeito

#### Scenario: Chave composta
- **WHEN** `NetworkAddress` declara uma chave única sobre `network` e `value`
- **THEN** dois endereços com o mesmo valor em redes diferentes não são defeito

### Requirement: Conteúdo do arquivo equivalente ao anterior
A ontologia convertida para a linguagem nova SHALL conter os mesmos tipos, a mesma hierarquia, as mesmas relações com os mesmos lados e os mesmos armazenamentos da versão anterior, com os nomes traduzidos por uma tabela de correspondência publicada.

#### Scenario: Nada se perde na conversão
- **WHEN** o arquivo antigo é convertido e os nomes são traduzidos de volta pela tabela
- **THEN** tipos, pais, tipos abstratos, armazenamentos, índices, chaves e pares origem-destino de cada relação são iguais aos do arquivo antigo

#### Scenario: Tabela de correspondência
- **WHEN** uma pessoa procura o nome novo de `EnderecoRede` ou de `TEM_ENDERECO`
- **THEN** encontra `NetworkAddress` e `HAS_ADDRESS` na tabela publicada junto do documento de referência

### Requirement: Campo do ID na relação de fatos
Uma relação com `storage: facts` SHALL poder declarar `field`, o campo do documento que guarda o ID da entidade do outro lado. Sem `field`, o campo é `context.target.id`. O validador MUST recusar `field` numa relação de grafo.

#### Scenario: Relação pelo ator
- **WHEN** `PERFORMED_BY` declara `storage: facts` e `field: context.actor.id`
- **THEN** a busca de fatos por essa relação filtra pelo ID da identidade guardado em `context.actor.id`

#### Scenario: Relação sem campo
- **WHEN** `AFFECTS` não declara `field`
- **THEN** a busca continua filtrando por `context.target.id`

#### Scenario: Campo numa relação de grafo
- **WHEN** `ACCESSES`, que é aresta do grafo, declara `field`
- **THEN** o validador falha e informa a relação

### Requirement: Janela no grupo de fatos do padrão
Um grupo de `facts` de um padrão SHALL poder declarar `within`, uma duração ISO 8601. Com `within` e um instante na investigação, só contam os fatos com `@timestamp` entre o instante menos a duração e o instante. Sem instante, a janela não se aplica. A relação do grupo SHALL decidir o campo do ID buscado.

#### Scenario: Grupo com janela
- **WHEN** um grupo declara `within: P1D` e a investigação roda às 03:12 de 2026-11-20
- **THEN** só vêm os fatos entre 03:12 de 2026-11-19 e 03:12 de 2026-11-20

#### Scenario: Duração inválida
- **WHEN** um grupo declara `within: um dia`
- **THEN** o validador falha e informa o padrão, o grupo e o valor
