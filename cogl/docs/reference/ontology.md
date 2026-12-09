# Referência: ontologia

<!-- Gerada por `python -m cogl.refdocs` a partir de `cogl/src/cogl/grammar/ontology.schema.yaml` e `keywords.yaml`. Não edite à mão. -->

Palavras do arquivo `ontology.yaml`. A descrição de cada uma vem da gramática (`ontology.schema.yaml`), em inglês, como aparece no editor. Os caminhos usam `[]` para "cada item da lista" e `<...>` para um nome escolhido por quem escreve.

[`abstract`](#abstract) · [`attributes`](#attributes) · [`correlation_ladder`](#correlation_ladder) · [`definitions`](#definitions) · [`description`](#description) · [`edge_properties`](#edge_properties) · [`enums`](#enums) · [`equals_number`](#equals_number) · [`equals_string`](#equals_string) · [`events`](#events) · [`facts`](#facts) · [`field`](#field) · [`from`](#from) · [`graph`](#graph) · [`index`](#index) · [`inheritable_attributes`](#inheritable_attributes) · [`is_a`](#is_a) · [`key`](#key) · [`language`](#language) · [`maximum_value`](#maximum_value) · [`minimum_value`](#minimum_value) · [`mixin`](#mixin) · [`mixins`](#mixins) · [`multivalued`](#multivalued) · [`name`](#name) · [`notes`](#notes) · [`origin_levels`](#origin_levels) · [`permissible_values`](#permissible_values) · [`postconditions`](#postconditions) · [`preconditions`](#preconditions) · [`proposal`](#proposal) · [`range`](#range) · [`relationships`](#relationships) · [`required`](#required) · [`required_from`](#required_from) · [`rules`](#rules) · [`single_source`](#single_source) · [`slot_conditions`](#slot_conditions) · [`storage`](#storage) · [`stores`](#stores) · [`to`](#to) · [`transitive`](#transitive) · [`types`](#types) · [`unique_keys`](#unique_keys) · [`version`](#version)

## `abstract` { #abstract }

**Origem:** LinkML

**Onde aparece:** `types.<Type>.abstract`

- **Descrição:** The type has no nodes of its own, only through its descendants.
- **Valor:** booleano
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
types:
  Compute: {is_a: Resource, abstract: true}
```

## `attributes` { #attributes }

**Origem:** LinkML

**Onde aparece:** `edge_properties.attributes`, `types.<Type>.attributes`, `relationships[].attributes`

- **Descrição:** Properties, by name.
- **Valor:** mapa
- **Valores aceitos:** nomes seguem `^[a-z][a-z0-9_]*$`
- **Obrigatória:** não

**Onde aparece:** `inheritable_attributes.attributes`

- **Descrição:** Names of the attributes resolved in cascade.
- **Valor:** lista de textos
- **Valores aceitos:** sem itens repetidos; cada item: segue `^[a-z][a-z0-9_]*$`
- **Obrigatória:** não

**Exemplo:**

```yaml
types:
  Owner:
    attributes:
      name: {required: true}
      email: {description: Contact address.}
```

## `correlation_ladder` { #correlation_ladder }

**Origem:** COGL (própria)

**Onde aparece:** `correlation_ladder`

- **Descrição:** How an observable value becomes an entity, one step at a time, in this order.
- **Valor:** lista de textos
- **Valores aceitos:** sem itens repetidos; cada item: segue `^[a-z][a-z0-9_]*$`
- **Obrigatória:** não

**Exemplo:**

```yaml
correlation_ladder: [exact_id, normalized_name, human_confirmation]
```

## `definitions` { #definitions }

**Origem:** COGL (própria)

**Onde aparece:** `definitions`

- **Descrição:** Semantic layer. Each business term is defined once.
- **Valor:** mapa
- **Valores aceitos:** nomes seguem `^[a-z][a-z0-9_]*$`
- **Obrigatória:** não

**Exemplo:**

```yaml
definitions:
  critical_finding: An open finding with severity critical on a production resource.
```

## `description` { #description }

**Origem:** LinkML

**Onde aparece:** `description`

- **Descrição:** What the ontology is for.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** não

**Onde aparece:** `enums.<Enum>.description`

- **Descrição:** What the list is for.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** não

**Onde aparece:** `enums.<Enum>.permissible_values.<value>.description`

- **Descrição:** What the value means.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** não

**Onde aparece:** `edge_properties.attributes.<property>.description`, `types.<Type>.attributes.<property>.description`, `relationships[].attributes.<property>.description`

- **Descrição:** What the property means.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** não

**Onde aparece:** `edge_properties.rules[].description`, `types.<Type>.rules[].description`, `relationships[].rules[].description`

- **Descrição:** What the rule demands, in words. Shown when the rule is broken.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** sim

**Onde aparece:** `types.<Type>.description`

- **Descrição:** What the type means.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** não

**Onde aparece:** `relationships[].description`

- **Descrição:** What the relationship means.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
types:
  Function: {is_a: Compute, description: Serverless.}
```

## `edge_properties` { #edge_properties }

**Origem:** COGL (própria)

**Onde aparece:** `edge_properties`

- **Descrição:** Properties every relationship carries, and the rules about them.
- **Valor:** mapa
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
edge_properties:
  attributes:
    source: {required: true}
    since: {range: datetime, required: true}
```

## `enums` { #enums }

**Origem:** LinkML

**Onde aparece:** `enums`

- **Descrição:** Value lists. The name of a list can be used as the range of a property.
- **Valor:** mapa
- **Valores aceitos:** nomes seguem `^[A-Z][A-Za-z0-9]*$`
- **Obrigatória:** não

**Exemplo:**

```yaml
enums:
  AccessLevel:
    permissible_values: {read: {}, write: {}, admin: {}}
```

## `equals_number` { #equals_number }

**Origem:** LinkML

**Onde aparece:** `edge_properties.rules[].preconditions.slot_conditions.<property>.equals_number`, `edge_properties.rules[].postconditions.slot_conditions.<property>.equals_number`, `types.<Type>.rules[].preconditions.slot_conditions.<property>.equals_number`, `types.<Type>.rules[].postconditions.slot_conditions.<property>.equals_number`, `relationships[].rules[].preconditions.slot_conditions.<property>.equals_number`, `relationships[].rules[].postconditions.slot_conditions.<property>.equals_number`

- **Descrição:** The value is this number.
- **Valor:** número
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
preconditions: {slot_conditions: {port: {equals_number: 22}}}
```

## `equals_string` { #equals_string }

**Origem:** LinkML

**Onde aparece:** `edge_properties.rules[].preconditions.slot_conditions.<property>.equals_string`, `edge_properties.rules[].postconditions.slot_conditions.<property>.equals_string`, `types.<Type>.rules[].preconditions.slot_conditions.<property>.equals_string`, `types.<Type>.rules[].postconditions.slot_conditions.<property>.equals_string`, `relationships[].rules[].preconditions.slot_conditions.<property>.equals_string`, `relationships[].rules[].postconditions.slot_conditions.<property>.equals_string`

- **Descrição:** The value is this text.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
preconditions: {slot_conditions: {source: {equals_string: inferred}}}
```

## `events` { #events }

**Origem:** COGL (própria)

**Onde aparece:** `stores.events`

- **Descrição:** The event platform queried live (Google SecOps).
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
stores:
  events: Google SecOps. Queried live, never copied.
```

## `facts` { #facts }

**Origem:** COGL (própria)

**Onde aparece:** `stores.facts`

- **Descrição:** The document store (Elasticsearch).
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
stores:
  facts: Elastic. High-volume documents, linked to the graph by the canonical ID.
```

## `field` { #field }

**Origem:** COGL (própria)

**Onde aparece:** `relationships[].field`

- **Descrição:** Field of the fact document that keeps the ID of the entity on the 'to' side, for a relationship with storage facts. Without it, context.target.id.
- **Valor:** texto
- **Valores aceitos:** segue `^[A-Za-z_@][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*$`
- **Obrigatória:** não

**Exemplo:**

```yaml
relationships:
  - name: PERFORMED_BY
    from: [DataAccess]
    to: [Identity]
    storage: facts
    field: context.actor.id
```

## `from` { #from }

**Origem:** COGL (própria)

**Onde aparece:** `relationships[].from`

- **Descrição:** Types or mixins accepted at the origin. Descendants are accepted too.
- **Valor:** lista de textos
- **Valores aceitos:** não pode ser vazio; sem itens repetidos; cada item: segue `^[A-Z][A-Za-z0-9]*$`
- **Obrigatória:** sim

**Exemplo:**

```yaml
relationships:
  - name: RUNS_IMAGE
    from: [Compute]
    to: [Image]
```

## `graph` { #graph }

**Origem:** COGL (própria)

**Onde aparece:** `stores.graph`

- **Descrição:** The graph database (Neo4j).
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
stores:
  graph: Neo4j. Entities and the relationships between them.
```

## `index` { #index }

**Origem:** COGL (própria)

**Onde aparece:** `types.<Type>.index`

- **Descrição:** Elasticsearch index. Required on a root whose storage is facts.
- **Valor:** texto
- **Valores aceitos:** segue `^[a-z][a-z0-9_-]*$`
- **Obrigatória:** não

**Exemplo:**

```yaml
types:
  Incident: {storage: facts, index: incidents, key: incident_id}
```

## `inheritable_attributes` { #inheritable_attributes }

**Origem:** COGL (própria)

**Onde aparece:** `inheritable_attributes`

- **Descrição:** Attributes resolved in cascade (resource, scope, group, organization), and how.
- **Valor:** mapa
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
inheritable_attributes:
  origin_levels: [direct, scope, group, organization]
  attributes: [owner, business_unit]
  notes: [The most specific wins.]
```

## `is_a` { #is_a }

**Origem:** LinkML

**Onde aparece:** `types.<Type>.is_a`

- **Descrição:** Parent type. A type has at most one. A type without parent is a root.
- **Valor:** texto
- **Valores aceitos:** segue `^[A-Z][A-Za-z0-9]*$`
- **Obrigatória:** não

**Exemplo:**

```yaml
types:
  VirtualMachine: {is_a: Compute}
```

## `key` { #key }

**Origem:** COGL (própria)

**Onde aparece:** `types.<Type>.key`

- **Descrição:** What the canonical ID of this type is. Only on a root.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
types:
  Image: {storage: graph, key: digest}
```

## `language` { #language }

**Origem:** COGL (própria)

**Onde aparece:** `language`

- **Descrição:** Version of this language the file is written in. Readers refuse a version they do not know.
- **Valor:** texto
- **Valores aceitos:** segue `^[0-9]+\.[0-9]+$`
- **Obrigatória:** sim

**Exemplo:**

```yaml
language: "1.0"
```

## `maximum_value` { #maximum_value }

**Origem:** LinkML

**Onde aparece:** `edge_properties.attributes.<property>.maximum_value`, `types.<Type>.attributes.<property>.maximum_value`, `relationships[].attributes.<property>.maximum_value`

- **Descrição:** Largest accepted number.
- **Valor:** número
- **Valores aceitos:** —
- **Obrigatória:** não

**Onde aparece:** `edge_properties.rules[].preconditions.slot_conditions.<property>.maximum_value`, `edge_properties.rules[].postconditions.slot_conditions.<property>.maximum_value`, `types.<Type>.rules[].preconditions.slot_conditions.<property>.maximum_value`, `types.<Type>.rules[].postconditions.slot_conditions.<property>.maximum_value`, `relationships[].rules[].preconditions.slot_conditions.<property>.maximum_value`, `relationships[].rules[].postconditions.slot_conditions.<property>.maximum_value`

- **Descrição:** The value is at most this number.
- **Valor:** número
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
confidence: {range: float, minimum_value: 0, maximum_value: 1}
```

## `minimum_value` { #minimum_value }

**Origem:** LinkML

**Onde aparece:** `edge_properties.attributes.<property>.minimum_value`, `types.<Type>.attributes.<property>.minimum_value`, `relationships[].attributes.<property>.minimum_value`

- **Descrição:** Smallest accepted number.
- **Valor:** número
- **Valores aceitos:** —
- **Obrigatória:** não

**Onde aparece:** `edge_properties.rules[].preconditions.slot_conditions.<property>.minimum_value`, `edge_properties.rules[].postconditions.slot_conditions.<property>.minimum_value`, `types.<Type>.rules[].preconditions.slot_conditions.<property>.minimum_value`, `types.<Type>.rules[].postconditions.slot_conditions.<property>.minimum_value`, `relationships[].rules[].preconditions.slot_conditions.<property>.minimum_value`, `relationships[].rules[].postconditions.slot_conditions.<property>.minimum_value`

- **Descrição:** The value is at least this number.
- **Valor:** número
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
confidence: {range: float, minimum_value: 0, maximum_value: 1}
```

## `mixin` { #mixin }

**Origem:** LinkML

**Onde aparece:** `types.<Type>.mixin`

- **Descrição:** The type is a mixin. It gives properties to other types and can be a side of a relationship.
- **Valor:** booleano
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
types:
  Ownable:
    mixin: true
    attributes:
      owner_email: {}
```

## `mixins` { #mixins }

**Origem:** LinkML

**Onde aparece:** `types.<Type>.mixins`

- **Descrição:** Mixins applied to this type.
- **Valor:** lista de textos
- **Valores aceitos:** não pode ser vazio; sem itens repetidos; cada item: segue `^[A-Z][A-Za-z0-9]*$`
- **Obrigatória:** não

**Diferença em relação ao LinkML:** As in LinkML, and a mixin can also be a side of a relationship.

**Exemplo:**

```yaml
types:
  Bucket: {is_a: DataStore, mixins: [Ownable]}
```

## `multivalued` { #multivalued }

**Origem:** LinkML

**Onde aparece:** `edge_properties.attributes.<property>.multivalued`, `types.<Type>.attributes.<property>.multivalued`, `relationships[].attributes.<property>.multivalued`

- **Descrição:** The value is a list.
- **Valor:** booleano
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
attributes:
  tags: {multivalued: true}
```

## `name` { #name }

**Origem:** COGL (própria)

**Onde aparece:** `relationships[].name`

- **Descrição:** Name of the relationship, in UPPER_SNAKE_CASE. It is the edge type in Neo4j.
- **Valor:** texto
- **Valores aceitos:** segue `^[A-Z][A-Z0-9_]{2,}$`
- **Obrigatória:** sim

**Exemplo:**

```yaml
relationships:
  - name: HAS_ADDRESS
    from: [Resource]
    to: [NetworkAddress]
```

## `notes` { #notes }

**Origem:** COGL (própria)

**Onde aparece:** `inheritable_attributes.notes`

- **Descrição:** How the cascade resolves values, in plain text. Implemented in code.
- **Valor:** lista de textos
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
inheritable_attributes:
  notes:
    - The most specific wins.
    - Each attribute climbs the hierarchy on its own.
```

## `origin_levels` { #origin_levels }

**Origem:** COGL (própria)

**Onde aparece:** `inheritable_attributes.origin_levels`

- **Descrição:** Levels an inherited value can come from, from the most specific.
- **Valor:** lista de textos
- **Valores aceitos:** sem itens repetidos; cada item: segue `^[a-z][a-z0-9_]*$`
- **Obrigatória:** não

**Exemplo:**

```yaml
inheritable_attributes:
  origin_levels: [direct, scope, group, organization, execution]
```

## `permissible_values` { #permissible_values }

**Origem:** LinkML

**Onde aparece:** `enums.<Enum>.permissible_values`

- **Descrição:** Accepted values, each with an optional description.
- **Valor:** mapa
- **Valores aceitos:** não pode ser vazio; nomes seguem `^[a-z0-9][a-z0-9_:.-]*$`
- **Obrigatória:** sim

**Exemplo:**

```yaml
enums:
  ScopeLevel:
    permissible_values:
      organization: {}
      scope: {description: Account, project or subscription.}
```

## `postconditions` { #postconditions }

**Origem:** LinkML

**Onde aparece:** `edge_properties.rules[].postconditions`, `types.<Type>.rules[].postconditions`, `relationships[].rules[].postconditions`

- **Descrição:** Conditions on properties of the same node or edge.
- **Valor:** mapa
- **Valores aceitos:** —
- **Obrigatória:** sim

**Exemplo:**

```yaml
rules:
  - description: An inferred relationship must say how confident it is.
    preconditions: {slot_conditions: {source: {equals_string: inferred}}}
    postconditions: {slot_conditions: {confidence: {required: true}}}
```

## `preconditions` { #preconditions }

**Origem:** LinkML

**Onde aparece:** `edge_properties.rules[].preconditions`, `types.<Type>.rules[].preconditions`, `relationships[].rules[].preconditions`

- **Descrição:** Conditions on properties of the same node or edge.
- **Valor:** mapa
- **Valores aceitos:** —
- **Obrigatória:** sim

**Exemplo:**

```yaml
rules:
  - description: An inferred relationship must say how confident it is.
    preconditions: {slot_conditions: {source: {equals_string: inferred}}}
    postconditions: {slot_conditions: {confidence: {required: true}}}
```

## `proposal` { #proposal }

**Origem:** COGL (própria)

**Onde aparece:** `relationships[].proposal`

- **Descrição:** ID of the discovery proposal that added this relationship.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
relationships:
  - name: DEPLOYS_TO
    from: [Repository]
    to: [Cluster]
    proposal: rel-ci_deploy-repository-cluster
```

## `range` { #range }

**Origem:** LinkML

**Onde aparece:** `edge_properties.attributes.<property>.range`, `types.<Type>.attributes.<property>.range`, `relationships[].attributes.<property>.range`

- **Descrição:** Kind of value. string (default), integer, float, boolean, datetime, or the name of an enum.
- **Valor:** texto
- **Valores aceitos:** segue `^([A-Z][A-Za-z0-9]*|string|integer|float|boolean|datetime)$`
- **Obrigatória:** não

**Onde aparece:** `edge_properties.rules[].preconditions.slot_conditions.<property>.range`, `edge_properties.rules[].postconditions.slot_conditions.<property>.range`, `types.<Type>.rules[].preconditions.slot_conditions.<property>.range`, `types.<Type>.rules[].postconditions.slot_conditions.<property>.range`, `relationships[].rules[].preconditions.slot_conditions.<property>.range`, `relationships[].rules[].postconditions.slot_conditions.<property>.range`

- **Descrição:** The value is of this kind or in this enum.
- **Valor:** texto
- **Valores aceitos:** segue `^([A-Z][A-Za-z0-9]*|string|integer|float|boolean|datetime)$`
- **Obrigatória:** não

**Exemplo:**

```yaml
attributes:
  since: {range: datetime}
  level: {range: AccessLevel}
```

## `relationships` { #relationships }

**Origem:** COGL (própria)

**Onde aparece:** `relationships`

- **Descrição:** Relationships between types. A relationship without storage is a graph edge.
- **Valor:** lista de mapas
- **Valores aceitos:** —
- **Obrigatória:** sim

**Exemplo:**

```yaml
relationships:
  - name: CAN_ASSUME
    from: [Identity]
    to: [Identity]
    description: Role assumption, impersonation, delegation.
```

## `required` { #required }

**Origem:** LinkML

**Onde aparece:** `edge_properties.attributes.<property>.required`, `types.<Type>.attributes.<property>.required`, `relationships[].attributes.<property>.required`

- **Descrição:** Every node or edge must have this property.
- **Valor:** booleano
- **Valores aceitos:** —
- **Obrigatória:** não

**Onde aparece:** `edge_properties.rules[].preconditions.slot_conditions.<property>.required`, `edge_properties.rules[].postconditions.slot_conditions.<property>.required`, `types.<Type>.rules[].preconditions.slot_conditions.<property>.required`, `types.<Type>.rules[].postconditions.slot_conditions.<property>.required`, `relationships[].rules[].preconditions.slot_conditions.<property>.required`, `relationships[].rules[].postconditions.slot_conditions.<property>.required`

- **Descrição:** true means the property is present; false means it is absent.
- **Valor:** booleano
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
attributes:
  name: {required: true}
```

## `required_from` { #required_from }

**Origem:** COGL (própria)

**Onde aparece:** `relationships[].required_from`

- **Descrição:** Types whose nodes must have at least one current edge of this relationship.
- **Valor:** lista de textos
- **Valores aceitos:** não pode ser vazio; sem itens repetidos; cada item: segue `^[A-Z][A-Za-z0-9]*$`
- **Obrigatória:** não

**Exemplo:**

```yaml
relationships:
  - name: LOCATED_IN
    from: [Resource, Identity]
    to: [Scope]
    required_from: [Resource]
```

## `rules` { #rules }

**Origem:** LinkML

**Onde aparece:** `edge_properties.rules`, `types.<Type>.rules`, `relationships[].rules`

- **Descrição:** Conditional rules about the data.
- **Valor:** lista de mapas
- **Valores aceitos:** —
- **Obrigatória:** não

**Diferença em relação ao LinkML:** Only six conditions: equals_string, equals_number, required, minimum_value, maximum_value and range.

**Exemplo:**

```yaml
rules:
  - description: A production resource must say how critical it is.
    preconditions: {slot_conditions: {environment: {equals_string: production}}}
    postconditions: {slot_conditions: {criticality: {required: true}}}
```

## `single_source` { #single_source }

**Origem:** COGL (própria)

**Onde aparece:** `relationships[].single_source`

- **Descrição:** A target can have only one origin at a time (periods may not overlap).
- **Valor:** booleano
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
relationships:
  - name: HAS_ADDRESS
    from: [Resource]
    to: [NetworkAddress]
    single_source: true
```

## `slot_conditions` { #slot_conditions }

**Origem:** LinkML

**Onde aparece:** `edge_properties.rules[].preconditions.slot_conditions`, `edge_properties.rules[].postconditions.slot_conditions`, `types.<Type>.rules[].preconditions.slot_conditions`, `types.<Type>.rules[].postconditions.slot_conditions`, `relationships[].rules[].preconditions.slot_conditions`, `relationships[].rules[].postconditions.slot_conditions`

- **Descrição:** Condition per property name.
- **Valor:** mapa
- **Valores aceitos:** não pode ser vazio; nomes seguem `^[a-z][a-z0-9_]*$`
- **Obrigatória:** sim

**Exemplo:**

```yaml
postconditions:
  slot_conditions:
    confidence: {required: true, minimum_value: 0.5}
```

## `storage` { #storage }

**Origem:** COGL (própria)

**Onde aparece:** `types.<Type>.storage`

- **Descrição:** Where nodes of this type live. Only on a root; descendants inherit it.
- **Valor:** texto
- **Valores aceitos:** um de `graph`, `facts`, `events`
- **Obrigatória:** não

**Onde aparece:** `relationships[].storage`

- **Descrição:** facts means the target ID is kept inside the Elasticsearch document, not as an edge.
- **Valor:** texto
- **Valores aceitos:** um de `graph`, `facts`
- **Obrigatória:** não

**Exemplo:**

```yaml
types:
  Resource: {abstract: true, storage: graph, key: provider_id}
relationships:
  - {name: AFFECTS, from: [Finding], to: [Resource], storage: facts}
```

## `stores` { #stores }

**Origem:** COGL (própria)

**Onde aparece:** `stores`

- **Descrição:** Where each kind of data lives, by storage name.
- **Valor:** mapa
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
stores:
  graph: Neo4j.
  facts: Elastic.
  events: Google SecOps.
```

## `to` { #to }

**Origem:** COGL (própria)

**Onde aparece:** `relationships[].to`

- **Descrição:** Types or mixins accepted at the target. Descendants are accepted too.
- **Valor:** lista de textos
- **Valores aceitos:** não pode ser vazio; sem itens repetidos; cada item: segue `^[A-Z][A-Za-z0-9]*$`
- **Obrigatória:** sim

**Exemplo:**

```yaml
relationships:
  - name: RUNS_ON
    from: [Workload]
    to: [Cluster]
```

## `transitive` { #transitive }

**Origem:** COGL (própria)

**Onde aparece:** `relationships[].transitive`

- **Descrição:** The relationship may be followed repeatedly, up to the depth a pattern asks.
- **Valor:** booleano
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
relationships:
  - name: CHILD_OF
    from: [Scope]
    to: [Scope]
    transitive: true
```

## `types` { #types }

**Origem:** COGL (própria)

**Onde aparece:** `types`

- **Descrição:** Entity and fact types, by name.
- **Valor:** mapa
- **Valores aceitos:** não pode ser vazio; nomes seguem `^[A-Z][A-Za-z0-9]*$`
- **Obrigatória:** sim

**Exemplo:**

```yaml
types:
  Owner:
    storage: graph
    key: email_or_team_id
    attributes:
      name: {required: true}
```

## `unique_keys` { #unique_keys }

**Origem:** LinkML

**Onde aparece:** `types.<Type>.unique_keys`

- **Descrição:** Named sets of properties whose values cannot repeat among nodes of this type.
- **Valor:** mapa
- **Valores aceitos:** nomes seguem `^[a-z][a-z0-9_]*$`
- **Obrigatória:** não

**Diferença em relação ao LinkML:** In LinkML each key is an object with unique_key_slots; here it is a map from a name to a list of properties.

**Exemplo:**

```yaml
types:
  NetworkAddress:
    unique_keys: {network_value: [network, value]}
```

## `version` { #version }

**Origem:** LinkML

**Onde aparece:** `version`

- **Descrição:** Version of the ontology content. The minor part goes up on every approved proposal.
- **Valor:** texto
- **Valores aceitos:** segue `^[0-9]+\.[0-9]+\.[0-9]+$`
- **Obrigatória:** sim

**Exemplo:**

```yaml
version: 0.2.0
```
