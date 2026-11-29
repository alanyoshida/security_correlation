---
search:
  boost: 5.0
---

# Slot: relationships 

<div data-search-exclude markdown="1">



URI: [sec:relationships](https://example.org/security#relationships)
<!-- no inheritance hierarchy -->





## Applicable Classes

| Name | Description | Modifies Slot |
| --- | --- | --- |
| [Container](Container.md) | One export of the graph |  no  |






## Properties

### Type and Range

| Property | Value |
| --- | --- |
| Range | [GraphRelationship](GraphRelationship.md) |
| Domain Of | [Container](Container.md) |
### Cardinality and Requirements

| Property | Value |
| --- | --- |
| Multivalued | Yes |


### Slot Characteristics

| Property | Value |
| --- | --- |
| Owner | [Container](Container.md) |












## Identifier and Mapping Information





### Schema Source


* from schema: https://example.org/security




## Mappings

| Mapping Type | Mapped Value |
| ---  | ---  |
| self | sec:relationships |
| native | sec:relationships |




## LinkML Source

<details>
```yaml
name: relationships
from_schema: https://example.org/security
rank: 1000
owner: Container
domain_of:
- Container
range: GraphRelationship
multivalued: true
inlined: true
inlined_as_list: true

```
</details></div>