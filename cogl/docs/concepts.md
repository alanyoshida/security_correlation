# Conceitos

A ontologia (`ontology.yaml`) diz que coisas existem no grafo, como se ligam e onde cada uma mora. Esta página explica as peças; a lista completa das palavras, com tudo o que cada uma aceita, está na [referência da ontologia](reference/ontology.md). Os exemplos são trechos da ontologia do projeto (`ontology/ontology.yaml`).

## O arquivo

Um arquivo de ontologia tem quatro partes obrigatórias e algumas opcionais:

| Parte | Para quê |
|---|---|
| [`language`](reference/ontology.md#language) | Versão da COGL em que o arquivo foi escrito. Ver [Versões](versions.md). |
| [`version`](reference/ontology.md#version) | Versão do conteúdo da ontologia. |
| [`types`](reference/ontology.md#types) | Os tipos de entidade e de fato. |
| [`relationships`](reference/ontology.md#relationships) | As relações entre tipos. |
| [`enums`](reference/ontology.md#enums) | Listas de valores (opcional). |
| [`edge_properties`](reference/ontology.md#edge_properties) | Propriedades e regras de toda aresta (opcional). |
| [`stores`](reference/ontology.md#stores) | O que cada armazenamento guarda, em texto (opcional). |
| [`correlation_ladder`](reference/ontology.md#correlation_ladder), [`inheritable_attributes`](reference/ontology.md#inheritable_attributes), [`definitions`](reference/ontology.md#definitions) | Decisões do grafo de contexto registradas junto da ontologia (opcional). |

Toda parte que guarda texto livre aceita `description`. A descrição não muda a validação, mas aparece no editor e o `cogl validate --lint` avisa quando falta.

## Tipos

Um tipo é uma espécie de coisa: um recurso de nuvem, uma identidade, um achado. O nome vai em CamelCase. Um tipo sem `is_a` é um **tipo raiz**, e um tipo raiz diz duas coisas que valem para toda a sua descendência:

- [`storage`](reference/ontology.md#storage): onde os nós moram (ver [Armazenamentos](#armazenamentos));
- [`key`](reference/ontology.md#key): o que é o ID canônico, em texto. É a regra que adaptadores e carga seguem para montar o ID.

<!-- check: ontology -->
```yaml
types:
  Owner:
    storage: graph
    key: email_or_team_id
    description: Person or team that owns something.
    attributes:
      name: {required: true}
```

Um tipo [`abstract`](reference/ontology.md#abstract) não tem nós próprios, só pelos descendentes: não existe um nó `Resource`, existe `VirtualMachine`, `Bucket` e os outros. O verificador do grafo acusa um nó de tipo abstrato (defeito D02).

## Herança

[`is_a`](reference/ontology.md#is_a) aponta o tipo pai. Um tipo tem no máximo um pai, e a hierarquia não pode ter ciclo. O filho herda do pai, e do avô, e assim até a raiz:

- o armazenamento, a chave e o índice da raiz; por isso só a raiz os declara, e um subtipo que os repete é erro;
- as propriedades (`attributes`), com as do tipo mais específico valendo sobre as do mais geral;
- as chaves únicas (`unique_keys`) e as regras (`rules`).

E o filho é aceito em toda relação que aceita o pai. Em

<!-- check: ontology -->
```yaml
types:
  Compute: {is_a: Resource, abstract: true}
  VirtualMachine: {is_a: Compute}
relationships:
  - name: USES_IDENTITY
    from: [Compute]
    to: [Identity]
```

uma `VirtualMachine` herda `name`, `environment` e as outras propriedades de `Resource`, mora no grafo com a chave `provider_id` e pode ser origem de `USES_IDENTITY`, porque é um `Compute`.

## Mixins

Um [`mixin`](reference/ontology.md#mixin) é um tipo que só dá propriedades a outros: não tem nós, nem armazenamento, nem chave, e só pode descender de outro mixin. Quem o aplica, em [`mixins`](reference/ontology.md#mixins), herda as propriedades dele e passa a ser aceito onde ele é aceito. Diferente do LinkML, um mixin pode ser lado de uma relação:

<!-- check: ontology -->
```yaml
types:
  Ownable:
    mixin: true
    description: Something a person or team answers for.
    attributes:
      owner_email: {}
  Repository: {mixins: [Ownable]}
  Image: {mixins: [Ownable]}
relationships:
  - name: ANSWERED_BY
    from: [Ownable]
    to: [Owner]
    description: Who answers for the code and its images.
```

`from: [Ownable]` aceita `Repository` e `Image`, e qualquer tipo que aplicar o mixin depois, sem mexer na relação.

## Propriedades

[`attributes`](reference/ontology.md#attributes) declara as propriedades de um tipo, de uma relação ou de toda aresta (`edge_properties`). Cada propriedade aceita:

| Palavra | O quê |
|---|---|
| [`range`](reference/ontology.md#range) | Tipo do valor: `string` (o padrão), `integer`, `float`, `boolean`, `datetime` ou o nome de uma lista de valores. |
| [`required`](reference/ontology.md#required) | Todo nó ou aresta tem de ter a propriedade (defeito D11; D06 e D07 para `source` e `since` das arestas). |
| [`multivalued`](reference/ontology.md#multivalued) | O valor é uma lista; cada item é conferido. |
| [`minimum_value`](reference/ontology.md#minimum_value), [`maximum_value`](reference/ontology.md#maximum_value) | Limites de um número (defeito D14). |
| [`description`](reference/ontology.md#description) | O que a propriedade quer dizer. |

Uma propriedade sem nada a declarar é escrita `{}`. Um valor do tipo errado, como uma data que não é data, é o defeito D09.

[`unique_keys`](reference/ontology.md#unique_keys) dá nome a conjuntos de propriedades cujos valores não se repetem entre os nós do tipo (defeito D12):

<!-- check: ontology -->
```yaml
types:
  NetworkAddress:
    unique_keys: {network_value: [network, value]}
```

## Listas de valores

[`enums`](reference/ontology.md#enums) declara listas fechadas. O nome de uma lista, em CamelCase, vai no `range` de uma propriedade; um valor fora da lista é o defeito D16. Cada valor aceita uma `description` opcional:

<!-- check: ontology -->
```yaml
enums:
  ScopeLevel:
    description: Which container of the provider hierarchy a scope is.
    permissible_values:
      organization: {}
      group: {description: "Folder, OU or management group."}
      scope: {description: "Account, project or subscription."}
types:
  Scope:
    attributes:
      level: {range: ScopeLevel, required: true}
```

## Relações

Uma relação liga tipos, e cada uma é escrita em quatro linhas: [`name`](reference/ontology.md#name), em MAIÚSCULAS_COM_SUBLINHADO, que é o tipo da aresta no Neo4j; [`from`](reference/ontology.md#from) e [`to`](reference/ontology.md#to), as listas de tipos ou mixins aceitos em cada ponta (descendentes também são aceitos); e a [`description`](reference/ontology.md#description).

<!-- check: ontology -->
```yaml
relationships:
  - name: ACCESSES
    from: [Identity]
    to: [Resource]
    attributes:
      level: {range: AccessLevel, required: true}
    description: Effective permission. It is the blast radius of an identity.
```

Outras palavras de uma relação:

- [`attributes`](reference/ontology.md#attributes): propriedades próprias da aresta, além das de `edge_properties`;
- [`transitive`](reference/ontology.md#transitive): a relação pode ser seguida repetidas vezes, até a profundidade que o padrão pedir (`CHILD_OF` entre escopos);
- [`storage`](reference/ontology.md#storage): `facts` quer dizer que a relação não é aresta; o ID do alvo fica dentro do documento do fato, no Elasticsearch. Uma relação de fatos gravada como aresta é o defeito D15;
- [`proposal`](reference/ontology.md#proposal): a proposta da descoberta que acrescentou a relação.

### Restrições de relação

Duas restrições nomeadas cobrem o que uma regra sobre um só nó não consegue dizer:

- [`required_from`](reference/ontology.md#required_from): os nós desses tipos precisam ter pelo menos uma aresta vigente (sem `until` no passado) desta relação. Falta é o defeito D17. Os tipos têm de ser aceitos em `from`.
- [`single_source`](reference/ontology.md#single_source): um alvo só tem uma origem por vez; os períodos (`since` a `until`) de origens diferentes não podem se sobrepor. Sobreposição é o defeito D18.

<!-- check: ontology -->
```yaml
relationships:
  - name: LOCATED_IN
    from: [Resource, Identity]
    to: [Scope]
    required_from: [Resource]
  - name: HAS_ADDRESS
    from: [Resource]
    to: [NetworkAddress]
    single_source: true
```

As duas valem só para relações do grafo.

### As propriedades de toda aresta

[`edge_properties`](reference/ontology.md#edge_properties) declara as propriedades e regras que toda aresta carrega. No projeto, nada é apagado: o que deixa de ser verdade ganha `until`.

<!-- check: ontology -->
```yaml
edge_properties:
  attributes:
    source: {required: true, description: System of origin.}
    since: {range: datetime, required: true, description: Start of validity.}
    until: {range: datetime, description: End of validity. Empty while it holds.}
    confidence: {range: float, minimum_value: 0, maximum_value: 1, description: From 0 to 1.}
```

Sem declarar nada, o verificador também acusa aresta que termina antes de começar (`until` anterior a `since`, defeito D08).

## Regras

[`rules`](reference/ontology.md#rules), num tipo, numa relação ou em `edge_properties`, diz: se todas as [`preconditions`](reference/ontology.md#preconditions) valem, todas as [`postconditions`](reference/ontology.md#postconditions) têm de valer. Cada uma é um [`slot_conditions`](reference/ontology.md#slot_conditions), com uma condição por propriedade do próprio nó ou da própria aresta. Uma regra quebrada é o defeito D13, e a `description` é a mensagem.

<!-- check: ontology -->
```yaml
edge_properties:
  rules:
    - description: An inferred relationship must say how confident it is.
      preconditions: {slot_conditions: {source: {equals_string: inferred}}}
      postconditions: {slot_conditions: {confidence: {required: true}}}
```

Uma condição aceita só seis palavras, e todas as dadas têm de valer:

| Palavra | Vale quando |
|---|---|
| [`equals_string`](reference/ontology.md#equals_string) | o valor é este texto |
| [`equals_number`](reference/ontology.md#equals_number) | o valor é este número |
| [`required`](reference/ontology.md#required) | `true`: a propriedade existe; `false`: não existe |
| [`minimum_value`](reference/ontology.md#minimum_value) | o valor é um número de pelo menos este |
| [`maximum_value`](reference/ontology.md#maximum_value) | o valor é um número de no máximo este |
| [`range`](reference/ontology.md#range) | o valor é deste tipo ou está nesta lista |

Comparar duas propriedades, olhar vizinhos ou contar não cabe numa regra: fica com as restrições nomeadas (`unique_keys`, `required_from`, `single_source`) ou com as checagens fixas do verificador. O que não couber vira palavra nova da linguagem, com versão, documentação e teste; não há expressão livre nem código dentro do YAML.

## Armazenamentos

Cada tipo raiz diz em `storage` onde moram os seus nós:

| `storage` | Onde | O quê |
|---|---|---|
| `graph` | Neo4j | Entidades e as relações entre elas: a topologia. |
| `facts` | Elasticsearch | Documentos de alto volume (achados, incidentes, riscos), ligados ao grafo pelo ID canônico. Um tipo raiz de fatos declara também o [`index`](reference/ontology.md#index). |
| `events` | Google SecOps | Eventos consultados ao vivo, nunca copiados. |

<!-- check: ontology -->
```yaml
stores:
  graph: Neo4j. Topology, that is, entities and the relationships between them.
  facts: Elastic. High-volume documents, linked to the graph by the canonical ID.
  events: Google SecOps. Queried live, never copied.
types:
  Incident: {storage: facts, index: incidents, key: incident_id}
```

Uma relação com um lado de fatos, como `AFFECTS` de `Finding` para `Resource`, leva `storage: facts`.

Por padrão, o documento guarda o ID da entidade em `context.target.id`. Quando o fato tem uma segunda entidade, como a identidade que fez um acesso, a relação diz em qual campo está o ID dela com [`field`](reference/ontology.md#field):

<!-- check: ontology -->
```yaml
stores:
  graph: Neo4j. Topology, that is, entities and the relationships between them.
  facts: Elastic. High-volume documents, linked to the graph by the canonical ID.
types:
  Identity: {storage: graph, key: id}
  DataAccess: {storage: facts, index: data_access, key: access_id}
relationships:
  - name: PERFORMED_BY
    from: [DataAccess]
    to: [Identity]
    storage: facts
    field: context.actor.id
```

## Outras partes da ontologia

- [`correlation_ladder`](reference/ontology.md#correlation_ladder): os degraus, em ordem, pelos quais um valor observado vira entidade (ID exato, nome normalizado, similaridade de texto no mesmo escopo, candidatos por embedding, confirmação humana).
- [`inheritable_attributes`](reference/ontology.md#inheritable_attributes): os atributos resolvidos em cascata (recurso, escopo, agrupador, organização), com os níveis de origem em [`origin_levels`](reference/ontology.md#origin_levels) e as regras da cascata, em texto, em [`notes`](reference/ontology.md#notes). A cascata em si está no código do projeto.
- [`definitions`](reference/ontology.md#definitions): a camada semântica, em que cada termo de negócio é definido uma vez.

## Adaptadores e padrões

Os outros dois tipos de arquivo usam a ontologia:

- um **adaptador de fonte** diz qual campo bruto de uma fonte traz o ID de qual tipo, com qual normalização (ou, para um IP, por qual rede e instante), que fato cada documento vira e quais pares de entidades viram arestas. Ver [Escrever um adaptador](guides/adapter.md);
- um **padrão de investigação** diz de qual tipo uma investigação parte e quais saltos ela percorre no grafo, cada um por uma relação da ontologia. Ver [Escrever um padrão](guides/pattern.md).

A validação de uma pasta (`cogl validate`) confere os três juntos: um adaptador que cita um tipo que não existe, ou um salto por uma relação que não aceita aquele tipo, é erro.
