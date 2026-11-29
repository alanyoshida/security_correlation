---
search:
  boost: 5.0
---

# Slot: fonte (source) 


_Sistema de origem (cartography, planilha, tenable_cs, inferido, humano)._



<div data-search-exclude markdown="1">



URI: [sec:source](https://example.org/security#source)
<!-- no inheritance hierarchy -->





## Applicable Classes

| Name | Description | Modifies Slot |
| --- | --- | --- |
| [Relationship](Relationship.md) | A link between two entities |  no  |
| [GraphRelationship](GraphRelationship.md) | Stored as an edge in Neo4j |  no  |
| [FactRelationship](FactRelationship.md) | Stored as the target ID inside the Elasticsearch document |  no  |
| [AuthenticatesAs](AuthenticatesAs.md) | A credencial pertence a esta identidade |  no  |
| [CanAssume](CanAssume.md) | Assunção de role, impersonation, delegação |  no  |
| [Accesses](Accesses.md) | Permissão efetiva |  no  |
| [LocatedIn](LocatedIn.md) |  |  no  |
| [ChildOf](ChildOf.md) |  |  no  |
| [BelongsTo](BelongsTo.md) |  |  no  |
| [OwnedBy](OwnedBy.md) |  |  no  |
| [RunsImage](RunsImage.md) |  |  no  |
| [RunsOn](RunsOn.md) |  |  no  |
| [UsesIdentity](UsesIdentity.md) | Identidade com que a computação age (instance profile, service account do wor... |  no  |
| [BuiltFrom](BuiltFrom.md) | Vem das labels OCI de origem gravadas pelo pipeline |  no  |
| [PartOf](PartOf.md) |  |  no  |
| [HasAddress](HasAddress.md) | Sempre com desde e ate |  no  |
| [Affects](Affects.md) |  |  no  |
| [Involves](Involves.md) |  |  no  |
| [RefersTo](RefersTo.md) |  |  no  |






## Properties

### Type and Range

| Property | Value |
| --- | --- |
| Range | [String](String.md) |
| Domain Of | [Relationship](Relationship.md) |
### Cardinality and Requirements

| Property | Value |
| --- | --- |
| Required | Yes |












## Identifier and Mapping Information



### Annotations

| property | value |
| --- | --- |
| every_edge | True |




### Schema Source


* from schema: https://example.org/security




## Mappings

| Mapping Type | Mapped Value |
| ---  | ---  |
| self | sec:source |
| native | sec:source |




## LinkML Source

<details>
```yaml
name: source
annotations:
  every_edge:
    tag: every_edge
    value: true
description: Sistema de origem (cartography, planilha, tenable_cs, inferido, humano).
title: fonte
from_schema: https://example.org/security
rank: 1000
domain_of:
- Relationship
range: string
required: true

```
</details></div>