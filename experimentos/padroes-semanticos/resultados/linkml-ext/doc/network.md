---
search:
  boost: 5.0
---

# Slot: network 

<div data-search-exclude markdown="1">



URI: [sec:network](https://example.org/security#network)
<!-- no inheritance hierarchy -->





## Applicable Classes

| Name | Description | Modifies Slot |
| --- | --- | --- |
| [NetworkAddress](NetworkAddress.md) | IP ou hostname dentro de uma rede (VPC, VNet) |  no  |






## Properties

### Type and Range

| Property | Value |
| --- | --- |
| Range | [String](String.md) |
| Domain Of | [NetworkAddress](NetworkAddress.md) |
### Cardinality and Requirements

| Property | Value |
| --- | --- |
| Required | Yes |


### Slot Characteristics

| Property | Value |
| --- | --- |
| Owner | [NetworkAddress](NetworkAddress.md) |












## Identifier and Mapping Information





### Schema Source


* from schema: https://example.org/security




## Mappings

| Mapping Type | Mapped Value |
| ---  | ---  |
| self | sec:network |
| native | sec:network |




## LinkML Source

<details>
```yaml
name: network
from_schema: https://example.org/security
rank: 1000
owner: NetworkAddress
domain_of:
- NetworkAddress
range: string
required: true

```
</details></div>