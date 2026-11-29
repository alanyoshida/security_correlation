---
search:
  boost: 5.0
---

# Slot: subject 

<div data-search-exclude markdown="1">



URI: [sec:subject](https://example.org/security#subject)
<!-- no inheritance hierarchy -->





## Applicable Classes

| Name | Description | Modifies Slot |
| --- | --- | --- |
| [Relationship](Relationship.md) | A link between two entities |  no  |
| [GraphRelationship](GraphRelationship.md) | Stored as an edge in Neo4j |  no  |
| [FactRelationship](FactRelationship.md) | Stored as the target ID inside the Elasticsearch document |  no  |
| [AuthenticatesAs](AuthenticatesAs.md) | A credencial pertence a esta identidade |  yes  |
| [CanAssume](CanAssume.md) | Assunção de role, impersonation, delegação |  yes  |
| [Accesses](Accesses.md) | Permissão efetiva |  yes  |
| [LocatedIn](LocatedIn.md) |  |  yes  |
| [ChildOf](ChildOf.md) |  |  yes  |
| [BelongsTo](BelongsTo.md) |  |  yes  |
| [OwnedBy](OwnedBy.md) |  |  yes  |
| [RunsImage](RunsImage.md) |  |  yes  |
| [RunsOn](RunsOn.md) |  |  yes  |
| [UsesIdentity](UsesIdentity.md) | Identidade com que a computação age (instance profile, service account do wor... |  yes  |
| [BuiltFrom](BuiltFrom.md) | Vem das labels OCI de origem gravadas pelo pipeline |  yes  |
| [PartOf](PartOf.md) |  |  yes  |
| [HasAddress](HasAddress.md) | Sempre com desde e ate |  yes  |
| [Affects](Affects.md) |  |  yes  |
| [Involves](Involves.md) |  |  yes  |
| [RefersTo](RefersTo.md) |  |  yes  |






## Properties

### Type and Range

| Property | Value |
| --- | --- |
| Range | [Entity](Entity.md) |
| Domain Of | [Relationship](Relationship.md) |
### Cardinality and Requirements

| Property | Value |
| --- | --- |
| Required | Yes |


<details>
<summary>Relationship Properties</summary>

| Property | Value |
| --- | --- |
| Relational Role | SUBJECT |

</details>











## Identifier and Mapping Information





### Schema Source


* from schema: https://example.org/security




## Mappings

| Mapping Type | Mapped Value |
| ---  | ---  |
| self | sec:subject |
| native | sec:subject |




## LinkML Source

<details>
```yaml
name: subject
from_schema: https://example.org/security
rank: 1000
domain_of:
- Relationship
relational_role: SUBJECT
range: Entity
required: true

```
</details></div>