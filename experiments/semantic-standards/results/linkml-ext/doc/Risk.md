---
search:
  boost: 10.0
---

# Class: Risco (Risk) 

<div data-search-exclude markdown="1">



URI: [sec:Risk](https://example.org/security#Risk)





```mermaid
 classDiagram
    class Risk
    click Risk href "../Risk/"
      
```




<!-- no inheritance hierarchy -->

## Slots

| Name | Cardinality and Range | Description | Inheritance |
| ---  | --- | --- | --- |





## Usages

| used by | used in | type | used |
| ---  | --- | --- | --- |
| [RefersTo](RefersTo.md) | [subject](subject.md) | range | [Risk](Risk.md) |












## Identifier and Mapping Information



### Annotations

| property | value |
| --- | --- |
| storage | Facts |
| key_description | id_do_risco |
| index | riscos |




### Schema Source


* from schema: https://example.org/security




## Mappings

| Mapping Type | Mapped Value |
| ---  | ---  |
| self | sec:Risk |
| native | sec:Risk |






## LinkML Source

<!-- TODO: investigate https://stackoverflow.com/questions/37606292/how-to-create-tabbed-code-blocks-in-mkdocs-or-sphinx -->

### Direct

<details>
```yaml
name: Risk
annotations:
  storage:
    tag: storage
    value: Facts
  key_description:
    tag: key_description
    value: id_do_risco
  index:
    tag: index
    value: riscos
title: Risco
from_schema: https://example.org/security

```
</details>

### Induced

<details>
```yaml
name: Risk
annotations:
  storage:
    tag: storage
    value: Facts
  key_description:
    tag: key_description
    value: id_do_risco
  index:
    tag: index
    value: riscos
title: Risco
from_schema: https://example.org/security

```
</details></div>