# Referência: adaptador de fonte

<!-- Gerada por `python -m cogl.refdocs` a partir de `cogl/src/cogl/grammar/adapter.schema.yaml` e `keywords.yaml`. Não edite à mão. -->

Palavras do arquivo `adapters/<fonte>.yaml`. A descrição de cada uma vem da gramática (`adapter.schema.yaml`), em inglês, como aparece no editor. Os caminhos usam `[]` para "cada item da lista" e `<...>` para um nome escolhido por quem escreve.

[`actor`](#actor) · [`address`](#address) · [`at`](#at) · [`attributes`](#attributes) · [`by`](#by) · [`count`](#count) · [`create`](#create) · [`description`](#description) · [`entities`](#entities) · [`external`](#external) · [`fact`](#fact) · [`field`](#field) · [`fields`](#fields) · [`fixed`](#fixed) · [`from`](#from) · [`id`](#id) · [`index`](#index) · [`key`](#key) · [`links`](#links) · [`network`](#network) · [`normalization`](#normalization) · [`proposal`](#proposal) · [`relationship`](#relationship) · [`relationships`](#relationships) · [`scope`](#scope) · [`since`](#since) · [`source`](#source) · [`sum`](#sum) · [`summary`](#summary) · [`target`](#target) · [`title`](#title) · [`to`](#to) · [`type`](#type) · [`until`](#until) · [`value`](#value) · [`values`](#values)

## `actor` { #actor }

**Origem:** COGL (própria)

**Onde aparece:** `fact.actor`

- **Descrição:** Local name of the entity that acted (for example, the identity of an access), kept in context.actor next to the target. An adapter with an actor is a log of events and declares no relationships.
- **Valor:** texto
- **Valores aceitos:** segue `^[a-z][a-z0-9_]*$`
- **Obrigatória:** não

**Exemplo:**

```yaml
fact: {type: DataAccess, id: event_id, target: [bucket], actor: identity}
```

## `address` { #address }

**Origem:** COGL (própria)

**Onde aparece:** `entities.<local_name>.address`

- **Descrição:** The raw value is an IP address: the entity is the resource that held <network>/<ip> at the instant of the document (HAS_ADDRESS in force), never who held it before or after. Used instead of normalization. An address nobody held then is pending as no_holder (known or internal address) or unmatched.
- **Valor:** mapa
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
entities:
  source:
    field: src_ip
    type: Resource
    address: {network: network, at: start}
```

## `at` { #at }

**Origem:** COGL (própria)

**Onde aparece:** `entities.<local_name>.address.at`

- **Descrição:** Raw field with the instant the address is resolved at.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** sim

**Exemplo:**

```yaml
entities:
  source:
    field: src_ip
    type: Resource
    address: {network: network, at: start}
```

## `attributes` { #attributes }

**Origem:** COGL (própria)

**Onde aparece:** `entities.<local_name>.create.attributes`

- **Descrição:** Each attribute of the node, from a raw field or from a raw field with a value map. A required attribute that is missing, or a value outside the map, leaves the entity pending as missing_attribute.
- **Valor:** mapa
- **Valores aceitos:** —
- **Obrigatória:** sim

**Onde aparece:** `relationships[].attributes`

- **Descrição:** Attributes of the edge from raw fields (attribute name to raw field). Each must be an attribute of the relationship in the ontology; source, since, until, rule, proposal and ontology_version are reserved.
- **Valor:** mapa
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
create:
  attributes:
    name: load_balancer.name
    kind: {field: load_balancer.type, values: {application: load_balancer}}
relationships:
  - id: internet_exposes
    from: internet
    relationship: EXPOSES
    to: entry_point
    attributes: {port: from_port, protocol: ip_protocol, opened_by: group_id}
```

## `by` { #by }

**Origem:** COGL (própria)

**Onde aparece:** `relationships[].summary.by`

- **Descrição:** Properties of the edge that separate the groups (property name to raw field), kept as text.
- **Valor:** mapa
- **Valores aceitos:** não pode ser vazio
- **Obrigatória:** sim

**Exemplo:**

```yaml
relationships:
  - id: flow_connection
    from: source
    relationship: CONNECTS_TO
    to: destination
    since: start
    summary:
      until: end
      by: {port: dst_port, protocol: protocol}
      count: flows
      sum: {bytes: bytes}
```

## `count` { #count }

**Origem:** COGL (própria)

**Onde aparece:** `relationships[].summary.count`

- **Descrição:** Property of the edge with the number of documents of the group.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** sim

**Exemplo:**

```yaml
relationships:
  - id: flow_connection
    from: source
    relationship: CONNECTS_TO
    to: destination
    since: start
    summary:
      until: end
      by: {port: dst_port, protocol: protocol}
      count: flows
      sum: {bytes: bytes}
```

## `create` { #create }

**Origem:** COGL (própria)

**Onde aparece:** `entities.<local_name>.create`

- **Descrição:** The entity is a node only the source knows (such as a load balancer): its ID is the value of the field, and the load creates it with the source and the attributes read from the document. A node that already exists with that ID is used as it is. When the source is loaded again, its nodes that no document brought are deleted.
- **Valor:** mapa
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
entities:
  entry_point:
    field: load_balancer.arn
    type: EntryPoint
    create:
      attributes:
        name: load_balancer.name
        kind: {field: load_balancer.type, values: {application: load_balancer}}
```

## `description` { #description }

**Origem:** COGL (própria)

**Onde aparece:** `description`

- **Descrição:** What the source is.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
description: Host and image vulnerabilities from Tenable Vulnerability Management.
```

## `entities` { #entities }

**Origem:** COGL (própria)

**Onde aparece:** `entities`

- **Descrição:** Entities found in each document, by local name.
- **Valor:** mapa
- **Valores aceitos:** nomes seguem `^[a-z][a-z0-9_]*$`
- **Obrigatória:** sim

**Exemplo:**

```yaml
entities:
  machine:
    field: asset.cloud.instance_id
    type: VirtualMachine
    normalization: {value: identity, key: last_segment}
```

## `external` { #external }

**Origem:** COGL (própria)

**Onde aparece:** `entities.<local_name>.address.external`

- **Descrição:** Graph type of the node created for an address outside the internal space that no known resource holds (ID external:<ip>). The node stays in the graph only while some edge reaches it.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
entities:
  destination:
    field: dst_ip
    type: Resource
    address: {network: network, at: start, external: ExternalEndpoint}
```

## `fact` { #fact }

**Origem:** COGL (própria)

**Onde aparece:** `fact`

- **Descrição:** The fact each document becomes, when it becomes one.
- **Valor:** mapa
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
fact:
  type: InfraVulnerability
  id: finding_id
  target: [machine]
```

## `field` { #field }

**Origem:** COGL (própria)

**Onde aparece:** `entities.<local_name>.field`

- **Descrição:** Raw field that holds the value, with dots for nesting. Required except with fixed.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** não

**Onde aparece:** `entities.<local_name>.scope.field`

- **Descrição:** Raw field that holds the account or project, with dots for nesting.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** sim

**Onde aparece:** `entities.<local_name>.create.attributes.<property>.field`, `fact.fields.<field>.field`

- **Descrição:** Raw field.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** sim

**Exemplo:**

```yaml
entities:
  image:
    field: asset.image.digest
    type: Image
    normalization: {value: strip_digest_prefix, key: id}
```

## `fields` { #fields }

**Origem:** COGL (própria)

**Onde aparece:** `fact.fields`

- **Descrição:** Fields of the fact document, each from a raw field or from a raw field with a value map.
- **Valor:** mapa
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
fields:
  title: plugin.name
  context.state: {field: state, values: {open: open, fixed: fixed}}
```

## `fixed` { #fixed }

**Origem:** COGL (própria)

**Onde aparece:** `entities.<local_name>.fixed`

- **Descrição:** ID of the node the entity always is, in every document, instead of a raw field (such as internet). The type must have the fixed key (fixed_id); the load creates the node when it does not exist.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** não

**Onde aparece:** `fact.fixed`

- **Descrição:** Fields with the same value in every fact of the source.
- **Valor:** mapa
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
entities:
  internet: {type: Internet, fixed: internet}
fact:
  fixed:
    context.synthetic: true
```

## `from` { #from }

**Origem:** COGL (própria)

**Onde aparece:** `relationships[].from`

- **Descrição:** Local name of the origin entity.
- **Valor:** texto
- **Valores aceitos:** segue `^[a-z][a-z0-9_]*$`
- **Obrigatória:** sim

**Exemplo:**

```yaml
relationships:
  - {id: workload_image, from: workload, relationship: RUNS_IMAGE, to: image, since: null}
```

## `id` { #id }

**Origem:** COGL (própria)

**Onde aparece:** `fact.id`

- **Descrição:** Raw field with the ID of the fact in the source.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** sim

**Onde aparece:** `relationships[].id`

- **Descrição:** Name of the rule, unique in the adapter.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** sim

**Exemplo:**

```yaml
fact: {type: InfraVulnerability, id: finding_id, target: machine}
```

## `index` { #index }

**Origem:** COGL (própria)

**Onde aparece:** `index`

- **Descrição:** Elasticsearch index with the raw documents of the source.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** sim

**Exemplo:**

```yaml
index: raw-tenable_vm
```

## `key` { #key }

**Origem:** COGL (própria)

**Onde aparece:** `entities.<local_name>.normalization.key`

- **Descrição:** Key of the entity it is compared with.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** sim

**Onde aparece:** `entities.<local_name>.scope.key`

- **Descrição:** Key of the scope it is compared with.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** sim

**Exemplo:**

```yaml
normalization: {value: lowercase, key: lowercase_id}
```

## `links` { #links }

**Origem:** COGL (própria)

**Onde aparece:** `fact.links`

- **Descrição:** Fields of the fact that receive an entity resolved in the document, with its ID and type (field of the fact: local name). Nothing is written when the entity did not resolve.
- **Valor:** mapa
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
fact:
  type: NetworkFlow
  id: flow_id
  target: source
  links: {destination: destination}
```

## `network` { #network }

**Origem:** COGL (própria)

**Onde aparece:** `entities.<local_name>.address.network`

- **Descrição:** Raw field with the network of the address.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** sim

**Exemplo:**

```yaml
entities:
  source:
    field: src_ip
    type: Resource
    address: {network: network, at: start}
```

## `normalization` { #normalization }

**Origem:** COGL (própria)

**Onde aparece:** `entities.<local_name>.normalization`

- **Descrição:** How the raw value and the entity are turned into comparable keys. Each entity declares exactly one of normalization, address, fixed or create.
- **Valor:** mapa
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
normalization: {value: repo_url, key: id}
```

## `proposal` { #proposal }

**Origem:** COGL (própria)

**Onde aparece:** `entities.<local_name>.proposal`

- **Descrição:** Discovery proposal that added this entity, or null.
- **Valor:** texto ou `null`
- **Valores aceitos:** —
- **Obrigatória:** não

**Onde aparece:** `relationships[].proposal`

- **Descrição:** Discovery proposal that added this rule, or null.
- **Valor:** texto ou `null`
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
entities:
  repository:
    field: project.repo
    type: Repository
    normalization: {value: repo_url, key: id}
    proposal: map-snyk-project.repo-repository
```

## `relationship` { #relationship }

**Origem:** COGL (própria)

**Onde aparece:** `relationships[].relationship`

- **Descrição:** Ontology relationship of the edge. Must be a graph relationship.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** sim

**Exemplo:**

```yaml
relationships:
  - {id: workload_image, from: workload, relationship: RUNS_IMAGE, to: image, since: null}
```

## `relationships` { #relationships }

**Origem:** COGL (própria)

**Onde aparece:** `relationships`

- **Descrição:** Pairs of entities of the same document that become graph edges. Must be empty in a log of events (an adapter whose fact has an actor): the pair of each event stays in the fact.
- **Valor:** lista de mapas
- **Valores aceitos:** —
- **Obrigatória:** sim

**Exemplo:**

```yaml
relationships:
  - id: workload_image
    from: workload
    relationship: RUNS_IMAGE
    to: image
    since: scan_time
```

## `scope` { #scope }

**Origem:** COGL (própria)

**Onde aparece:** `entities.<local_name>.scope`

- **Descrição:** Account or project the entity must be located in (LOCATED_IN), read from the document. When the document has this field, only the candidates in a scope whose key matches its value count; a single candidate in another scope is left pending as out_of_scope. Without the field, nothing changes.
- **Valor:** mapa
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
entities:
  machine:
    field: asset.cloud.instance_id
    type: VirtualMachine
    normalization: {value: identity, key: last_segment}
    scope: {field: cloud.account.id, value: identity, key: last_segment}
```

## `since` { #since }

**Origem:** COGL (própria)

**Onde aparece:** `relationships[].since`

- **Descrição:** Raw field with the start of validity, or null for the load time.
- **Valor:** texto ou `null`
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
relationships:
  - {id: workload_image, from: workload, relationship: RUNS_IMAGE, to: image, since: scan_time}
```

## `source` { #source }

**Origem:** COGL (própria)

**Onde aparece:** `source`

- **Descrição:** Name of the source, the same as the file name.
- **Valor:** texto
- **Valores aceitos:** segue `^[a-z][a-z0-9_]*$`
- **Obrigatória:** sim

**Exemplo:**

```yaml
source: tenable_vm
```

## `sum` { #sum }

**Origem:** COGL (própria)

**Onde aparece:** `relationships[].summary.sum`

- **Descrição:** Properties of the edge with the sum of a numeric raw field (property name to raw field).
- **Valor:** mapa
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
relationships:
  - id: flow_connection
    from: source
    relationship: CONNECTS_TO
    to: destination
    since: start
    summary:
      until: end
      by: {port: dst_port, protocol: protocol}
      count: flows
      sum: {bytes: bytes}
```

## `summary` { #summary }

**Origem:** COGL (própria)

**Onde aparece:** `relationships[].summary`

- **Descrição:** One edge per group of origin, target and values of by, instead of one per document. The edge keeps the earliest since, the latest until, the count of documents and the sums.
- **Valor:** mapa
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
relationships:
  - id: flow_connection
    from: source
    relationship: CONNECTS_TO
    to: destination
    since: start
    summary:
      until: end
      by: {port: dst_port, protocol: protocol}
      count: flows
      sum: {bytes: bytes}
```

## `target` { #target }

**Origem:** COGL (própria)

**Onde aparece:** `fact.target`

- **Descrição:** Local name, or list of local names, of the entities the fact is about (an empty list while none is mapped).
- **Valor:** texto ou lista de textos
- **Valores aceitos:** segue `^[a-z][a-z0-9_]*$`; cada item: segue `^[a-z][a-z0-9_]*$`
- **Obrigatória:** sim

**Exemplo:**

```yaml
fact: {type: InfraVulnerability, id: finding_id, target: [machine, image]}
```

## `title` { #title }

**Origem:** COGL (própria)

**Onde aparece:** `fact.title`

- **Descrição:** Title of the fact built from raw fields between braces, with dots for nesting, such as "{src_ip} → {dst_ip}". A missing field becomes empty text.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
fact:
  type: NetworkFlow
  id: flow_id
  target: source
  title: "{src_ip} → {dst_ip}:{dst_port}/{protocol}"
```

## `to` { #to }

**Origem:** COGL (própria)

**Onde aparece:** `relationships[].to`

- **Descrição:** Local name of the target entity.
- **Valor:** texto
- **Valores aceitos:** segue `^[a-z][a-z0-9_]*$`
- **Obrigatória:** sim

**Exemplo:**

```yaml
relationships:
  - {id: workload_image, from: workload, relationship: RUNS_IMAGE, to: image, since: null}
```

## `type` { #type }

**Origem:** COGL (própria)

**Onde aparece:** `entities.<local_name>.type`

- **Descrição:** Ontology type of the entity. Must be stored in the graph.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** sim

**Onde aparece:** `fact.type`

- **Descrição:** Ontology type of the fact. Must be stored in facts.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** sim

**Exemplo:**

```yaml
entities:
  machine: {field: instance_id, type: VirtualMachine, normalization: {value: identity, key: last_segment}}
```

## `until` { #until }

**Origem:** COGL (própria)

**Onde aparece:** `relationships[].until`

- **Descrição:** Raw field with the end of validity. A document without it, or with it empty, makes an edge in force. Not with summary, whose until rules.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** não

**Onde aparece:** `relationships[].summary.until`

- **Descrição:** Raw field whose latest value becomes the until of the edge.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
relationships:
  - id: internet_exposes
    from: internet
    relationship: EXPOSES
    to: entry_point
    since: rule_added_at
    until: rule_removed_at
  - id: flow_connection
    from: source
    relationship: CONNECTS_TO
    to: destination
    since: start
    summary:
      until: end
      by: {port: dst_port, protocol: protocol}
      count: flows
      sum: {bytes: bytes}
```

## `value` { #value }

**Origem:** COGL (própria)

**Onde aparece:** `entities.<local_name>.normalization.value`, `entities.<local_name>.scope.value`

- **Descrição:** Normalization of the raw value (see ontology/normalizations.py).
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** sim

**Exemplo:**

```yaml
normalization: {value: strip_digest_prefix, key: id}
```

## `values` { #values }

**Origem:** COGL (própria)

**Onde aparece:** `entities.<local_name>.create.attributes.<property>.values`

- **Descrição:** Raw value to the value stored in the node.
- **Valor:** mapa
- **Valores aceitos:** —
- **Obrigatória:** sim

**Onde aparece:** `fact.fields.<field>.values`

- **Descrição:** Raw value to the value stored in the fact.
- **Valor:** mapa
- **Valores aceitos:** —
- **Obrigatória:** sim

**Exemplo:**

```yaml
fields:
  context.state: {field: state, values: {open: open, fixed: fixed}}
```
