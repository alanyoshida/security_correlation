---
search:
  boost: 5.0
---

# Slot: credential_type 

<div data-search-exclude markdown="1">



URI: [sec:credential_type](https://example.org/security#credential_type)
<!-- no inheritance hierarchy -->





## Applicable Classes

| Name | Description | Modifies Slot |
| --- | --- | --- |
| [Credential](Credential.md) | Chave de acesso, chave de service account, segredo de cliente |  no  |






## Properties

### Type and Range

| Property | Value |
| --- | --- |
| Range | [String](String.md) |
| Domain Of | [Credential](Credential.md) |
### Slot Characteristics

| Property | Value |
| --- | --- |
| Owner | [Credential](Credential.md) |












## Identifier and Mapping Information





### Schema Source


* from schema: https://example.org/security




## Mappings

| Mapping Type | Mapped Value |
| ---  | ---  |
| self | sec:credential_type |
| native | sec:credential_type |




## LinkML Source

<details>
```yaml
name: credential_type
from_schema: https://example.org/security
rank: 1000
owner: Credential
domain_of:
- Credential
range: string

```
</details></div>