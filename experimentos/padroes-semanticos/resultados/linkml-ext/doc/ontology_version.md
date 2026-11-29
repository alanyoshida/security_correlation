---
search:
  boost: 5.0
---

# Slot: ontology_version 

<div data-search-exclude markdown="1">



URI: [sec:ontology_version](https://example.org/security#ontology_version)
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










## Identifier and Mapping Information





### Schema Source


* from schema: https://example.org/security




## Mappings

| Mapping Type | Mapped Value |
| ---  | ---  |
| self | sec:ontology_version |
| native | sec:ontology_version |




## LinkML Source

<details>
```yaml
name: ontology_version
from_schema: https://example.org/security
rank: 1000
domain_of:
- Relationship
range: string

```
</details></div>