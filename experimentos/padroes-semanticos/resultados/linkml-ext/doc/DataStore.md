---
search:
  boost: 10.0
---

# Class: Dados (DataStore) 

<div data-search-exclude markdown="1">


* __NOTE__: this is an abstract class and should not be instantiated directly


URI: [sec:DataStore](https://example.org/security#DataStore)





```mermaid
 classDiagram
    class DataStore
    click DataStore href "../DataStore/"
      Resource <|-- DataStore
        click Resource href "../Resource/"
      

      DataStore <|-- Database
        click Database href "../Database/"
      DataStore <|-- Bucket
        click Bucket href "../Bucket/"
      

      DataStore : cloud_provider
        
      DataStore : environment
        
      DataStore : id
        
      DataStore : name
        
      DataStore : scope_name
        
      DataStore : synthetic
        
      DataStore : type
        
      
```





## Inheritance
* [Entity](Entity.md)
    * [Resource](Resource.md)
        * **DataStore**
            * [Database](Database.md)
            * [Bucket](Bucket.md)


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
| self | sec:DataStore |
| native | sec:DataStore |






## LinkML Source

<!-- TODO: investigate https://stackoverflow.com/questions/37606292/how-to-create-tabbed-code-blocks-in-mkdocs-or-sphinx -->

### Direct

<details>
```yaml
name: DataStore
title: Dados
from_schema: https://example.org/security
is_a: Resource
abstract: true

```
</details>

### Induced

<details>
```yaml
name: DataStore
title: Dados
from_schema: https://example.org/security
is_a: Resource
abstract: true
attributes:
  id:
    name: id
    description: Canonical ID. For cloud resources, the provider's native ID.
    from_schema: https://example.org/security
    rank: 1000
    identifier: true
    owner: DataStore
    domain_of:
    - Entity
    range: string
    required: true
  type:
    name: type
    from_schema: https://example.org/security
    rank: 1000
    designates_type: true
    owner: DataStore
    domain_of:
    - Entity
    - Relationship
    range: string
  name:
    name: name
    from_schema: https://example.org/security
    rank: 1000
    owner: DataStore
    domain_of:
    - Entity
    range: string
  environment:
    name: environment
    from_schema: https://example.org/security
    rank: 1000
    owner: DataStore
    domain_of:
    - Entity
    range: string
  cloud_provider:
    name: cloud_provider
    from_schema: https://example.org/security
    rank: 1000
    owner: DataStore
    domain_of:
    - Entity
    range: string
  scope_name:
    name: scope_name
    from_schema: https://example.org/security
    rank: 1000
    owner: DataStore
    domain_of:
    - Entity
    range: string
  synthetic:
    name: synthetic
    from_schema: https://example.org/security
    rank: 1000
    owner: DataStore
    domain_of:
    - Entity
    range: boolean

```
</details></div>