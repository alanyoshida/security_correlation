---
search:
  boost: 5.0
---

# Slot: ate (until) 


_Fim da validade. Vazio enquanto valer._



<div data-search-exclude markdown="1">



URI: [sec:until](https://example.org/security#until)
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
| Range | [Datetime](Datetime.md) |
| Domain Of | [Relationship](Relationship.md) |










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
| self | sec:until |
| native | sec:until |




## LinkML Source

<details>
```yaml
name: until
annotations:
  every_edge:
    tag: every_edge
    value: true
description: Fim da validade. Vazio enquanto valer.
title: ate
from_schema: https://example.org/security
rank: 1000
domain_of:
- Relationship
range: datetime

```
</details></div>