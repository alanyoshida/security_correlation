---
search:
  boost: 10.0
---

# Class: Identidade (Identity) 

<div data-search-exclude markdown="1">


* __NOTE__: this is an abstract class and should not be instantiated directly


URI: [sec:Identity](https://example.org/security#Identity)





```mermaid
 classDiagram
    class Identity
    click Identity href "../Identity/"
      Entity <|-- Identity
        click Entity href "../Entity/"
      

      Identity <|-- HumanIdentity
        click HumanIdentity href "../HumanIdentity/"
      Identity <|-- WorkloadIdentity
        click WorkloadIdentity href "../WorkloadIdentity/"
      

      Identity : cloud_provider
        
      Identity : environment
        
      Identity : id
        
      Identity : name
        
      Identity : scope_name
        
      Identity : synthetic
        
      Identity : type
        
      
```





## Inheritance
* [Entity](Entity.md)
    * **Identity**
        * [HumanIdentity](HumanIdentity.md)
        * [WorkloadIdentity](WorkloadIdentity.md)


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
| [AuthenticatesAs](AuthenticatesAs.md) | [object](object.md) | range | [Identity](Identity.md) |
| [CanAssume](CanAssume.md) | [subject](subject.md) | range | [Identity](Identity.md) |
| [CanAssume](CanAssume.md) | [object](object.md) | range | [Identity](Identity.md) |
| [Accesses](Accesses.md) | [subject](subject.md) | range | [Identity](Identity.md) |
| [LocatedIn](LocatedIn.md) | [subject](subject.md) | any_of[range] | [Identity](Identity.md) |
| [UsesIdentity](UsesIdentity.md) | [object](object.md) | range | [Identity](Identity.md) |
| [Involves](Involves.md) | [object](object.md) | any_of[range] | [Identity](Identity.md) |












## Identifier and Mapping Information



### Annotations

| property | value |
| --- | --- |
| storage | Graph |
| key_description | id_provedor |




### Schema Source


* from schema: https://example.org/security




## Mappings

| Mapping Type | Mapped Value |
| ---  | ---  |
| self | sec:Identity |
| native | sec:Identity |






## LinkML Source

<!-- TODO: investigate https://stackoverflow.com/questions/37606292/how-to-create-tabbed-code-blocks-in-mkdocs-or-sphinx -->

### Direct

<details>
```yaml
name: Identity
annotations:
  storage:
    tag: storage
    value: Graph
  key_description:
    tag: key_description
    value: id_provedor
title: Identidade
from_schema: https://example.org/security
is_a: Entity
abstract: true

```
</details>

### Induced

<details>
```yaml
name: Identity
annotations:
  storage:
    tag: storage
    value: Graph
  key_description:
    tag: key_description
    value: id_provedor
title: Identidade
from_schema: https://example.org/security
is_a: Entity
abstract: true
attributes:
  id:
    name: id
    description: Canonical ID. For cloud resources, the provider's native ID.
    from_schema: https://example.org/security
    rank: 1000
    identifier: true
    owner: Identity
    domain_of:
    - Entity
    range: string
    required: true
  type:
    name: type
    from_schema: https://example.org/security
    rank: 1000
    designates_type: true
    owner: Identity
    domain_of:
    - Entity
    - Relationship
    range: string
  name:
    name: name
    from_schema: https://example.org/security
    rank: 1000
    owner: Identity
    domain_of:
    - Entity
    range: string
  environment:
    name: environment
    from_schema: https://example.org/security
    rank: 1000
    owner: Identity
    domain_of:
    - Entity
    range: string
  cloud_provider:
    name: cloud_provider
    from_schema: https://example.org/security
    rank: 1000
    owner: Identity
    domain_of:
    - Entity
    range: string
  scope_name:
    name: scope_name
    from_schema: https://example.org/security
    rank: 1000
    owner: Identity
    domain_of:
    - Entity
    range: string
  synthetic:
    name: synthetic
    from_schema: https://example.org/security
    rank: 1000
    owner: Identity
    domain_of:
    - Entity
    range: boolean

```
</details></div>