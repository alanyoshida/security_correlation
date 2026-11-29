---
search:
  boost: 5.0
---

# Slot: nodes 

<div data-search-exclude markdown="1">



URI: [sec:nodes](https://example.org/security#nodes)
<!-- no inheritance hierarchy -->





## Applicable Classes

| Name | Description | Modifies Slot |
| --- | --- | --- |
| [Container](Container.md) | One export of the graph |  no  |






## Properties

### Type and Range

| Property | Value |
| --- | --- |
| Range | [Entity](Entity.md) |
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
| self | sec:nodes |
| native | sec:nodes |




## LinkML Source

<details>
```yaml
name: nodes
from_schema: https://example.org/security
rank: 1000
owner: Container
domain_of:
- Container
range: Entity
multivalued: true
inlined: true
inlined_as_list: true

```
</details></div>