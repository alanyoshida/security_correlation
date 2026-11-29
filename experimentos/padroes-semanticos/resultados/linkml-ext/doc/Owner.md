---
search:
  boost: 10.0
---

# Class: Responsavel (Owner) 


_Pessoa ou time dono de algo._



<div data-search-exclude markdown="1">



URI: [sec:Owner](https://example.org/security#Owner)





```mermaid
 classDiagram
    class Owner
    click Owner href "../Owner/"
      Entity <|-- Owner
        click Entity href "../Entity/"
      
      Owner : cloud_provider
        
      Owner : environment
        
      Owner : id
        
      Owner : name
        
      Owner : scope_name
        
      Owner : synthetic
        
      Owner : type
        
      
```





## Inheritance
* [Entity](Entity.md)
    * **Owner**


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
| [OwnedBy](OwnedBy.md) | [object](object.md) | range | [Owner](Owner.md) |












## Identifier and Mapping Information



### Annotations

| property | value |
| --- | --- |
| storage | Graph |
| key_description | email_ou_id_do_time |




### Schema Source


* from schema: https://example.org/security




## Mappings

| Mapping Type | Mapped Value |
| ---  | ---  |
| self | sec:Owner |
| native | sec:Owner |






## LinkML Source

<!-- TODO: investigate https://stackoverflow.com/questions/37606292/how-to-create-tabbed-code-blocks-in-mkdocs-or-sphinx -->

### Direct

<details>
```yaml
name: Owner
annotations:
  storage:
    tag: storage
    value: Graph
  key_description:
    tag: key_description
    value: email_ou_id_do_time
description: Pessoa ou time dono de algo.
title: Responsavel
from_schema: https://example.org/security
is_a: Entity

```
</details>

### Induced

<details>
```yaml
name: Owner
annotations:
  storage:
    tag: storage
    value: Graph
  key_description:
    tag: key_description
    value: email_ou_id_do_time
description: Pessoa ou time dono de algo.
title: Responsavel
from_schema: https://example.org/security
is_a: Entity
attributes:
  id:
    name: id
    description: Canonical ID. For cloud resources, the provider's native ID.
    from_schema: https://example.org/security
    rank: 1000
    identifier: true
    owner: Owner
    domain_of:
    - Entity
    range: string
    required: true
  type:
    name: type
    from_schema: https://example.org/security
    rank: 1000
    designates_type: true
    owner: Owner
    domain_of:
    - Entity
    - Relationship
    range: string
  name:
    name: name
    from_schema: https://example.org/security
    rank: 1000
    owner: Owner
    domain_of:
    - Entity
    range: string
  environment:
    name: environment
    from_schema: https://example.org/security
    rank: 1000
    owner: Owner
    domain_of:
    - Entity
    range: string
  cloud_provider:
    name: cloud_provider
    from_schema: https://example.org/security
    rank: 1000
    owner: Owner
    domain_of:
    - Entity
    range: string
  scope_name:
    name: scope_name
    from_schema: https://example.org/security
    rank: 1000
    owner: Owner
    domain_of:
    - Entity
    range: string
  synthetic:
    name: synthetic
    from_schema: https://example.org/security
    rank: 1000
    owner: Owner
    domain_of:
    - Entity
    range: boolean

```
</details></div>