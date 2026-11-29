---
search:
  boost: 10.0
---

# Class: Computacao (Compute) 

<div data-search-exclude markdown="1">


* __NOTE__: this is an abstract class and should not be instantiated directly


URI: [sec:Compute](https://example.org/security#Compute)





```mermaid
 classDiagram
    class Compute
    click Compute href "../Compute/"
      Resource <|-- Compute
        click Resource href "../Resource/"
      

      Compute <|-- VirtualMachine
        click VirtualMachine href "../VirtualMachine/"
      Compute <|-- Workload
        click Workload href "../Workload/"
      Compute <|-- Function
        click Function href "../Function/"
      Compute <|-- Cluster
        click Cluster href "../Cluster/"
      

      Compute : cloud_provider
        
      Compute : environment
        
      Compute : id
        
      Compute : name
        
      Compute : scope_name
        
      Compute : synthetic
        
      Compute : type
        
      
```





## Inheritance
* [Entity](Entity.md)
    * [Resource](Resource.md)
        * **Compute**
            * [VirtualMachine](VirtualMachine.md)
            * [Workload](Workload.md)
            * [Function](Function.md)
            * [Cluster](Cluster.md)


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
| [RunsImage](RunsImage.md) | [subject](subject.md) | range | [Compute](Compute.md) |
| [UsesIdentity](UsesIdentity.md) | [subject](subject.md) | range | [Compute](Compute.md) |












## Identifier and Mapping Information





### Schema Source


* from schema: https://example.org/security




## Mappings

| Mapping Type | Mapped Value |
| ---  | ---  |
| self | sec:Compute |
| native | sec:Compute |






## LinkML Source

<!-- TODO: investigate https://stackoverflow.com/questions/37606292/how-to-create-tabbed-code-blocks-in-mkdocs-or-sphinx -->

### Direct

<details>
```yaml
name: Compute
title: Computacao
from_schema: https://example.org/security
is_a: Resource
abstract: true

```
</details>

### Induced

<details>
```yaml
name: Compute
title: Computacao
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
    owner: Compute
    domain_of:
    - Entity
    range: string
    required: true
  type:
    name: type
    from_schema: https://example.org/security
    rank: 1000
    designates_type: true
    owner: Compute
    domain_of:
    - Entity
    - Relationship
    range: string
  name:
    name: name
    from_schema: https://example.org/security
    rank: 1000
    owner: Compute
    domain_of:
    - Entity
    range: string
  environment:
    name: environment
    from_schema: https://example.org/security
    rank: 1000
    owner: Compute
    domain_of:
    - Entity
    range: string
  cloud_provider:
    name: cloud_provider
    from_schema: https://example.org/security
    rank: 1000
    owner: Compute
    domain_of:
    - Entity
    range: string
  scope_name:
    name: scope_name
    from_schema: https://example.org/security
    rank: 1000
    owner: Compute
    domain_of:
    - Entity
    range: string
  synthetic:
    name: synthetic
    from_schema: https://example.org/security
    rank: 1000
    owner: Compute
    domain_of:
    - Entity
    range: boolean

```
</details></div>