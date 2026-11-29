---
search:
  boost: 10.0
---

# Class: Achado (Finding) 

<div data-search-exclude markdown="1">


* __NOTE__: this is an abstract class and should not be instantiated directly


URI: [sec:Finding](https://example.org/security#Finding)





```mermaid
 classDiagram
    class Finding
    click Finding href "../Finding/"
      Finding <|-- CodeFinding
        click CodeFinding href "../CodeFinding/"
      Finding <|-- PostureFinding
        click PostureFinding href "../PostureFinding/"
      Finding <|-- InfraVulnerability
        click InfraVulnerability href "../InfraVulnerability/"
      
      
```





## Inheritance
* **Finding**
    * [CodeFinding](CodeFinding.md)
    * [PostureFinding](PostureFinding.md)
    * [InfraVulnerability](InfraVulnerability.md)


## Slots

| Name | Cardinality and Range | Description | Inheritance |
| ---  | --- | --- | --- |





## Usages

| used by | used in | type | used |
| ---  | --- | --- | --- |
| [Affects](Affects.md) | [subject](subject.md) | range | [Finding](Finding.md) |












## Identifier and Mapping Information



### Annotations

| property | value |
| --- | --- |
| storage | Facts |
| key_description | id_na_fonte |
| index | achados |




### Schema Source


* from schema: https://example.org/security




## Mappings

| Mapping Type | Mapped Value |
| ---  | ---  |
| self | sec:Finding |
| native | sec:Finding |






## LinkML Source

<!-- TODO: investigate https://stackoverflow.com/questions/37606292/how-to-create-tabbed-code-blocks-in-mkdocs-or-sphinx -->

### Direct

<details>
```yaml
name: Finding
annotations:
  storage:
    tag: storage
    value: Facts
  key_description:
    tag: key_description
    value: id_na_fonte
  index:
    tag: index
    value: achados
title: Achado
from_schema: https://example.org/security
abstract: true

```
</details>

### Induced

<details>
```yaml
name: Finding
annotations:
  storage:
    tag: storage
    value: Facts
  key_description:
    tag: key_description
    value: id_na_fonte
  index:
    tag: index
    value: achados
title: Achado
from_schema: https://example.org/security
abstract: true

```
</details></div>