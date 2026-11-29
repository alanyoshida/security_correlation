---
search:
  boost: 10.0
---

# Class: BU (BusinessUnit) 


_Unidade de negócio._



<div data-search-exclude markdown="1">



URI: [sec:BusinessUnit](https://example.org/security#BusinessUnit)





```mermaid
 classDiagram
    class BusinessUnit
    click BusinessUnit href "../BusinessUnit/"
      Entity <|-- BusinessUnit
        click Entity href "../Entity/"
      
      BusinessUnit : cloud_provider
        
      BusinessUnit : environment
        
      BusinessUnit : id
        
      BusinessUnit : name
        
      BusinessUnit : scope_name
        
      BusinessUnit : synthetic
        
      BusinessUnit : type
        
      
```





## Inheritance
* [Entity](Entity.md)
    * **BusinessUnit**


## Slots

| Name | Cardinality and Range | Description | Inheritance |
| ---  | --- | --- | --- |
| [id](id.md) | 1 <br/> [String](String.md) | Canonical ID | [Entity](Entity.md) |
| [type](type.md) | 0..1 <br/> [String](String.md) |  | [Entity](Entity.md) |
| [name](name.md) | 0..1 <br/> [String](String.md) |  | [Entity](Entity.md) |
| [environment](environment.md) | 0..1 <br/> [String](String.md) |  | [Entity](Entity.md) |
| [cloud_provider](cloud_provider.md) | 0..1 <br/> [String](String.md) |  | [Entity](Entity.md) |
| [scope_name](scope_name.md) | 0..1 <br/> [String](String.md) |  | [Entity](Entity.md) |
| [synthetic](synthetic.md) | 0..1 <br/> [Boolean](Boolean.md) |  | [Entity](Entity.md) |





## Usages

| used by | used in | type | used |
| ---  | --- | --- | --- |
| [BelongsTo](BelongsTo.md) | [object](object.md) | range | [BusinessUnit](BusinessUnit.md) |
| [RefersTo](RefersTo.md) | [object](object.md) | any_of[range] | [BusinessUnit](BusinessUnit.md) |












## Identifier and Mapping Information



### Annotations

| property | value |
| --- | --- |
| storage | Graph |
| key_description | codigo_bu |




### Schema Source


* from schema: https://example.org/security




## Mappings

| Mapping Type | Mapped Value |
| ---  | ---  |
| self | sec:BusinessUnit |
| native | sec:BusinessUnit |






## LinkML Source

<!-- TODO: investigate https://stackoverflow.com/questions/37606292/how-to-create-tabbed-code-blocks-in-mkdocs-or-sphinx -->

### Direct

<details>
```yaml
name: BusinessUnit
annotations:
  storage:
    tag: storage
    value: Graph
  key_description:
    tag: key_description
    value: codigo_bu
description: Unidade de negócio.
title: BU
from_schema: https://example.org/security
is_a: Entity

```
</details>

### Induced

<details>
```yaml
name: BusinessUnit
annotations:
  storage:
    tag: storage
    value: Graph
  key_description:
    tag: key_description
    value: codigo_bu
description: Unidade de negócio.
title: BU
from_schema: https://example.org/security
is_a: Entity
attributes:
  id:
    name: id
    description: Canonical ID. For cloud resources, the provider's native ID.
    from_schema: https://example.org/security
    rank: 1000
    identifier: true
    owner: BusinessUnit
    domain_of:
    - Entity
    range: string
    required: true
  type:
    name: type
    from_schema: https://example.org/security
    rank: 1000
    designates_type: true
    owner: BusinessUnit
    domain_of:
    - Entity
    - Relationship
    range: string
  name:
    name: name
    from_schema: https://example.org/security
    rank: 1000
    owner: BusinessUnit
    domain_of:
    - Entity
    range: string
  environment:
    name: environment
    from_schema: https://example.org/security
    rank: 1000
    owner: BusinessUnit
    domain_of:
    - Entity
    range: string
  cloud_provider:
    name: cloud_provider
    from_schema: https://example.org/security
    rank: 1000
    owner: BusinessUnit
    domain_of:
    - Entity
    range: string
  scope_name:
    name: scope_name
    from_schema: https://example.org/security
    rank: 1000
    owner: BusinessUnit
    domain_of:
    - Entity
    range: string
  synthetic:
    name: synthetic
    from_schema: https://example.org/security
    rank: 1000
    owner: BusinessUnit
    domain_of:
    - Entity
    range: boolean

```
</details></div>