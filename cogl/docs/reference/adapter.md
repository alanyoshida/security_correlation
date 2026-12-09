# Referência: adaptador de fonte

<!-- Gerada por `python -m cogl.refdocs` a partir de `cogl/src/cogl/grammar/adapter.schema.yaml` e `keywords.yaml`. Não edite à mão. -->

Palavras do arquivo `adapters/<fonte>.yaml`. A descrição de cada uma vem da gramática (`adapter.schema.yaml`), em inglês, como aparece no editor. Os caminhos usam `[]` para "cada item da lista" e `<...>` para um nome escolhido por quem escreve.

[`actor`](#actor) · [`description`](#description) · [`entities`](#entities) · [`fact`](#fact) · [`field`](#field) · [`fields`](#fields) · [`fixed`](#fixed) · [`from`](#from) · [`id`](#id) · [`index`](#index) · [`key`](#key) · [`normalization`](#normalization) · [`proposal`](#proposal) · [`relationship`](#relationship) · [`relationships`](#relationships) · [`scope`](#scope) · [`since`](#since) · [`source`](#source) · [`target`](#target) · [`to`](#to) · [`type`](#type) · [`value`](#value) · [`values`](#values)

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

- **Descrição:** Raw field that holds the value, with dots for nesting.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** sim

**Onde aparece:** `entities.<local_name>.scope.field`

- **Descrição:** Raw field that holds the account or project, with dots for nesting.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** sim

**Onde aparece:** `fact.fields.<field>.field`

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

**Onde aparece:** `fact.fixed`

- **Descrição:** Fields with the same value in every fact of the source.
- **Valor:** mapa
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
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

## `normalization` { #normalization }

**Origem:** COGL (própria)

**Onde aparece:** `entities.<local_name>.normalization`

- **Descrição:** How the raw value and the entity are turned into comparable keys.
- **Valor:** mapa
- **Valores aceitos:** —
- **Obrigatória:** sim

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
