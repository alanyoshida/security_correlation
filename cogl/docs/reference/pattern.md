# Referência: padrão de investigação

<!-- Gerada por `python -m cogl.refdocs` a partir de `cogl/src/cogl/grammar/pattern.schema.yaml` e `keywords.yaml`. Não edite à mão. -->

Palavras do arquivo `patterns/<técnica>.yaml`. A descrição de cada uma vem da gramática (`pattern.schema.yaml`), em inglês, como aparece no editor. Os caminhos usam `[]` para "cada item da lista" e `<...>` para um nome escolhido por quem escreve.

[`accepted_observables`](#accepted_observables) · [`activity`](#activity) · [`direction`](#direction) · [`expected_output`](#expected_output) · [`facts`](#facts) · [`from`](#from) · [`hops`](#hops) · [`id`](#id) · [`max_depth`](#max_depth) · [`name`](#name) · [`observed_within`](#observed_within) · [`question`](#question) · [`relationship`](#relationship) · [`scenario`](#scenario) · [`start_type`](#start_type) · [`starts_from`](#starts_from) · [`target`](#target) · [`technique`](#technique) · [`to`](#to) · [`within`](#within)

## `accepted_observables` { #accepted_observables }

**Origem:** COGL (própria)

**Onde aparece:** `accepted_observables`

- **Descrição:** Kinds of observable an alert can bring to start the pattern.
- **Valor:** lista de textos
- **Valores aceitos:** cada item: segue `^[a-z][a-z0-9_]*$`
- **Obrigatória:** não

**Exemplo:**

```yaml
accepted_observables: [ip_with_time, network_or_alert_scope]
```

## `activity` { #activity }

**Origem:** COGL (própria)

**Onde aparece:** `activity`

- **Descrição:** What to look for in the events, in words.
- **Valor:** lista de textos
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
activity:
  - First connection to the suspicious destination and the volume since then.
```

## `direction` { #direction }

**Origem:** COGL (própria)

**Onde aparece:** `hops[].direction`

- **Descrição:** forward (default) goes from 'from' to 'to'; reverse goes the other way.
- **Valor:** texto
- **Valores aceitos:** um de `forward`, `reverse`
- **Obrigatória:** não

**Exemplo:**

```yaml
hops:
  - {id: resource, starts_from: start, from: Resource, relationship: HAS_ADDRESS, to: NetworkAddress,
     direction: reverse}
```

## `expected_output` { #expected_output }

**Origem:** COGL (própria)

**Onde aparece:** `expected_output`

- **Descrição:** What the investigation must answer, in words.
- **Valor:** lista de textos
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
expected_output:
  - Which resource it is, who owns it and where it is.
```

## `facts` { #facts }

**Origem:** COGL (própria)

**Onde aparece:** `facts`

- **Descrição:** Facts looked up for the entities a hop reached.
- **Valor:** lista de mapas
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
facts:
  - {id: resource_findings, target: resource, from: Finding, relationship: AFFECTS, to: Resource}
```

## `from` { #from }

**Origem:** COGL (própria)

**Onde aparece:** `hops[].from`

- **Descrição:** Type at the origin of the relationship, as in the ontology.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** sim

**Onde aparece:** `facts[].from`

- **Descrição:** Fact type, as in the ontology.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** sim

**Exemplo:**

```yaml
hops:
  - {id: scope, starts_from: resource, from: Resource, relationship: LOCATED_IN, to: Scope}
```

## `hops` { #hops }

**Origem:** COGL (própria)

**Onde aparece:** `hops`

- **Descrição:** Graph hops, in order. A hop can only start from an earlier one.
- **Valor:** lista de mapas
- **Valores aceitos:** não pode ser vazio
- **Obrigatória:** sim

**Exemplo:**

```yaml
hops:
  - id: scope
    starts_from: resource
    from: Resource
    relationship: LOCATED_IN
    to: Scope
    question: Which account or project?
```

## `id` { #id }

**Origem:** COGL (própria)

**Onde aparece:** `hops[].id`

- **Descrição:** Name of the hop, unique in the pattern.
- **Valor:** texto
- **Valores aceitos:** segue `^[a-z][a-z0-9_]*$`
- **Obrigatória:** sim

**Onde aparece:** `facts[].id`

- **Descrição:** Name of the lookup, unique in the pattern.
- **Valor:** texto
- **Valores aceitos:** segue `^[a-z][a-z0-9_]*$`
- **Obrigatória:** sim

**Exemplo:**

```yaml
hops:
  - {id: owner, starts_from: resource, from: Resource, relationship: OWNED_BY, to: Owner}
```

## `max_depth` { #max_depth }

**Origem:** COGL (própria)

**Onde aparece:** `hops[].max_depth`

- **Descrição:** Maximum depth when the relationship repeats.
- **Valor:** número inteiro
- **Valores aceitos:** a partir de 1
- **Obrigatória:** não

**Exemplo:**

```yaml
hops:
  - {id: hierarchy, starts_from: scope, from: Scope, relationship: CHILD_OF, to: Scope, max_depth: 5}
```

## `name` { #name }

**Origem:** COGL (própria)

**Onde aparece:** `name`

- **Descrição:** Name of the technique.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** sim

**Exemplo:**

```yaml
name: Application layer protocol
```

## `observed_within` { #observed_within }

**Origem:** COGL (própria)

**Onde aparece:** `hops[].observed_within`

- **Descrição:** Observation window, as an ISO 8601 duration in days, hours and minutes (P30D, PT12H). The edge counts when it was seen in the window that ends at the asked time (since at or before that time, until after its start), not only when it is in force at that exact time. For relationships that record observations, such as CONNECTS_TO.
- **Valor:** texto
- **Valores aceitos:** segue `^P(?!$)(\d+D)?(T(?=\d)(\d+H)?(\d+M)?)?$`
- **Obrigatória:** não

**Exemplo:**

```yaml
hops:
  - {id: lateral, starts_from: routed, from: Compute, relationship: CONNECTS_TO, to: Compute,
     observed_within: P30D}
```

## `question` { #question }

**Origem:** COGL (própria)

**Onde aparece:** `hops[].question`

- **Descrição:** The question the hop answers, in words.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
hops:
  - {id: owner, starts_from: resource, from: Resource, relationship: OWNED_BY, to: Owner,
     question: "Who must be told?"}
```

## `relationship` { #relationship }

**Origem:** COGL (própria)

**Onde aparece:** `hops[].relationship`

- **Descrição:** Ontology relationship walked.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** sim

**Onde aparece:** `facts[].relationship`

- **Descrição:** Facts relationship of the ontology.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** sim

**Exemplo:**

```yaml
hops:
  - {id: image, starts_from: resource, from: Compute, relationship: RUNS_IMAGE, to: Image}
```

## `scenario` { #scenario }

**Origem:** COGL (própria)

**Onde aparece:** `scenario`

- **Descrição:** The situation the pattern answers.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** não

**Exemplo:**

```yaml
scenario: An internal address talks to a suspicious destination.
```

## `start_type` { #start_type }

**Origem:** COGL (própria)

**Onde aparece:** `start_type`

- **Descrição:** Ontology type the investigation starts from.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** sim

**Exemplo:**

```yaml
start_type: NetworkAddress
```

## `starts_from` { #starts_from }

**Origem:** COGL (própria)

**Onde aparece:** `hops[].starts_from`

- **Descrição:** "start", the id of an earlier hop, or a list of ids of earlier hops.
- **Valor:** texto ou lista de textos
- **Valores aceitos:** segue `^[a-z][a-z0-9_]*$`; não pode ser vazio; cada item: segue `^[a-z][a-z0-9_]*$`
- **Obrigatória:** sim

**Exemplo:**

```yaml
hops:
  - {id: reach, starts_from: [identity, assumable_identities], from: Identity, relationship: ACCESSES,
     to: Resource}
```

## `target` { #target }

**Origem:** COGL (própria)

**Onde aparece:** `facts[].target`

- **Descrição:** Hop whose entities the facts are about.
- **Valor:** texto
- **Valores aceitos:** segue `^[a-z][a-z0-9_]*$`
- **Obrigatória:** sim

**Exemplo:**

```yaml
facts:
  - {id: image_findings, target: image, from: Finding, relationship: AFFECTS, to: Image}
```

## `technique` { #technique }

**Origem:** COGL (própria)

**Onde aparece:** `technique`

- **Descrição:** ID of the pattern, the same as the file name. An ATT&CK technique (T1071, T1078.004) or a local ID for what ATT&CK does not cover, such as a triage before the attack is known (TRIAGEM-IP). Uppercase letters and digits, groups joined by "." or "-".
- **Valor:** texto
- **Valores aceitos:** segue `^[A-Z][A-Z0-9]*(?:[.-][A-Z0-9]+)*$`
- **Obrigatória:** sim

**Exemplo:**

```yaml
technique: T1071
```

## `to` { #to }

**Origem:** COGL (própria)

**Onde aparece:** `hops[].to`

- **Descrição:** Type at the target of the relationship, as in the ontology.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** sim

**Onde aparece:** `facts[].to`

- **Descrição:** Type of the entities, as in the ontology.
- **Valor:** texto
- **Valores aceitos:** —
- **Obrigatória:** sim

**Exemplo:**

```yaml
hops:
  - {id: cluster, starts_from: resource, from: Workload, relationship: RUNS_ON, to: Cluster}
```

## `within` { #within }

**Origem:** COGL (própria)

**Onde aparece:** `facts[].within`

- **Descrição:** Time window, as an ISO 8601 duration in days, hours and minutes (P1D, PT12H). With an investigation time, only the facts whose @timestamp falls between that time minus the duration and that time count. Without a time, the window does not apply.
- **Valor:** texto
- **Valores aceitos:** segue `^P(?!$)(\d+D)?(T(?=\d)(\d+H)?(\d+M)?)?$`
- **Obrigatória:** não

**Exemplo:**

```yaml
facts:
  - {id: data_access, target: start, from: DataAccess, relationship: TOUCHES, to: DataStore, within: P1D}
```
