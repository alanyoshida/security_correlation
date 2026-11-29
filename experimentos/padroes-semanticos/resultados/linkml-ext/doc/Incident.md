---
search:
  boost: 10.0
---

# Class: Incidente (Incident) 

<div data-search-exclude markdown="1">



URI: [sec:Incident](https://example.org/security#Incident)





```mermaid
 classDiagram
    class Incident
    click Incident href "../Incident/"
      
```




<!-- no inheritance hierarchy -->

## Slots

| Name | Cardinality and Range | Description | Inheritance |
| ---  | --- | --- | --- |





## Usages

| used by | used in | type | used |
| ---  | --- | --- | --- |
| [Involves](Involves.md) | [subject](subject.md) | range | [Incident](Incident.md) |












## Identifier and Mapping Information



### Annotations

| property | value |
| --- | --- |
| storage | Facts |
| key_description | id_do_incidente |
| index | incidentes |




### Schema Source


* from schema: https://example.org/security




## Mappings

| Mapping Type | Mapped Value |
| ---  | ---  |
| self | sec:Incident |
| native | sec:Incident |






## LinkML Source

<!-- TODO: investigate https://stackoverflow.com/questions/37606292/how-to-create-tabbed-code-blocks-in-mkdocs-or-sphinx -->

### Direct

<details>
```yaml
name: Incident
annotations:
  storage:
    tag: storage
    value: Facts
  key_description:
    tag: key_description
    value: id_do_incidente
  index:
    tag: index
    value: incidentes
title: Incidente
from_schema: https://example.org/security

```
</details>

### Induced

<details>
```yaml
name: Incident
annotations:
  storage:
    tag: storage
    value: Facts
  key_description:
    tag: key_description
    value: id_do_incidente
  index:
    tag: index
    value: incidentes
title: Incidente
from_schema: https://example.org/security

```
</details></div>