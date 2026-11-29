---
search:
  boost: 10.0
---

# Class: Servico (Service) 


_Agrupamento lógico de recursos e repositórios._



<div data-search-exclude markdown="1">



URI: [sec:Service](https://example.org/security#Service)





```mermaid
 classDiagram
    class Service
    click Service href "../Service/"
      Entity <|-- Service
        click Entity href "../Entity/"
      
      Service : cloud_provider
        
      Service : environment
        
      Service : id
        
      Service : name
        
      Service : scope_name
        
      Service : synthetic
        
      Service : type
        
      
```





## Inheritance
* [Entity](Entity.md)
    * **Service**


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
| [OwnedBy](OwnedBy.md) | [subject](subject.md) | any_of[range] | [Service](Service.md) |
| [PartOf](PartOf.md) | [object](object.md) | range | [Service](Service.md) |
| [RefersTo](RefersTo.md) | [object](object.md) | any_of[range] | [Service](Service.md) |












## Identifier and Mapping Information



### Annotations

| property | value |
| --- | --- |
| storage | Graph |
| key_description | nome_do_servico |




### Schema Source


* from schema: https://example.org/security




## Mappings

| Mapping Type | Mapped Value |
| ---  | ---  |
| self | sec:Service |
| native | sec:Service |






## LinkML Source

<!-- TODO: investigate https://stackoverflow.com/questions/37606292/how-to-create-tabbed-code-blocks-in-mkdocs-or-sphinx -->

### Direct

<details>
```yaml
name: Service
annotations:
  storage:
    tag: storage
    value: Graph
  key_description:
    tag: key_description
    value: nome_do_servico
description: Agrupamento lógico de recursos e repositórios.
title: Servico
from_schema: https://example.org/security
is_a: Entity

```
</details>

### Induced

<details>
```yaml
name: Service
annotations:
  storage:
    tag: storage
    value: Graph
  key_description:
    tag: key_description
    value: nome_do_servico
description: Agrupamento lógico de recursos e repositórios.
title: Servico
from_schema: https://example.org/security
is_a: Entity
attributes:
  id:
    name: id
    description: Canonical ID. For cloud resources, the provider's native ID.
    from_schema: https://example.org/security
    rank: 1000
    identifier: true
    owner: Service
    domain_of:
    - Entity
    range: string
    required: true
  type:
    name: type
    from_schema: https://example.org/security
    rank: 1000
    designates_type: true
    owner: Service
    domain_of:
    - Entity
    - Relationship
    range: string
  name:
    name: name
    from_schema: https://example.org/security
    rank: 1000
    owner: Service
    domain_of:
    - Entity
    range: string
  environment:
    name: environment
    from_schema: https://example.org/security
    rank: 1000
    owner: Service
    domain_of:
    - Entity
    range: string
  cloud_provider:
    name: cloud_provider
    from_schema: https://example.org/security
    rank: 1000
    owner: Service
    domain_of:
    - Entity
    range: string
  scope_name:
    name: scope_name
    from_schema: https://example.org/security
    rank: 1000
    owner: Service
    domain_of:
    - Entity
    range: string
  synthetic:
    name: synthetic
    from_schema: https://example.org/security
    rank: 1000
    owner: Service
    domain_of:
    - Entity
    range: boolean

```
</details></div>