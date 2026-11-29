---
search:
  boost: 10.0
---

# Class: IdentidadeHumana (HumanIdentity) 

<div data-search-exclude markdown="1">



URI: [sec:HumanIdentity](https://example.org/security#HumanIdentity)





```mermaid
 classDiagram
    class HumanIdentity
    click HumanIdentity href "../HumanIdentity/"
      Identity <|-- HumanIdentity
        click Identity href "../Identity/"
      
      HumanIdentity : cloud_provider
        
      HumanIdentity : environment
        
      HumanIdentity : id
        
      HumanIdentity : name
        
      HumanIdentity : scope_name
        
      HumanIdentity : synthetic
        
      HumanIdentity : type
        
      
```





## Inheritance
* [Entity](Entity.md)
    * [Identity](Identity.md)
        * **HumanIdentity**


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















## Identifier and Mapping Information





### Schema Source


* from schema: https://example.org/security




## Mappings

| Mapping Type | Mapped Value |
| ---  | ---  |
| self | sec:HumanIdentity |
| native | sec:HumanIdentity |






## LinkML Source

<!-- TODO: investigate https://stackoverflow.com/questions/37606292/how-to-create-tabbed-code-blocks-in-mkdocs-or-sphinx -->

### Direct

<details>
```yaml
name: HumanIdentity
title: IdentidadeHumana
from_schema: https://example.org/security
is_a: Identity

```
</details>

### Induced

<details>
```yaml
name: HumanIdentity
title: IdentidadeHumana
from_schema: https://example.org/security
is_a: Identity
attributes:
  id:
    name: id
    description: Canonical ID. For cloud resources, the provider's native ID.
    from_schema: https://example.org/security
    rank: 1000
    identifier: true
    owner: HumanIdentity
    domain_of:
    - Entity
    range: string
    required: true
  type:
    name: type
    from_schema: https://example.org/security
    rank: 1000
    designates_type: true
    owner: HumanIdentity
    domain_of:
    - Entity
    - Relationship
    range: string
  name:
    name: name
    from_schema: https://example.org/security
    rank: 1000
    owner: HumanIdentity
    domain_of:
    - Entity
    range: string
  environment:
    name: environment
    from_schema: https://example.org/security
    rank: 1000
    owner: HumanIdentity
    domain_of:
    - Entity
    range: string
  cloud_provider:
    name: cloud_provider
    from_schema: https://example.org/security
    rank: 1000
    owner: HumanIdentity
    domain_of:
    - Entity
    range: string
  scope_name:
    name: scope_name
    from_schema: https://example.org/security
    rank: 1000
    owner: HumanIdentity
    domain_of:
    - Entity
    range: string
  synthetic:
    name: synthetic
    from_schema: https://example.org/security
    rank: 1000
    owner: HumanIdentity
    domain_of:
    - Entity
    range: boolean

```
</details></div>