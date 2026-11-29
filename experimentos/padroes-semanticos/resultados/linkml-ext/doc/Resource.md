---
search:
  boost: 10.0
---

# Class: Recurso (Resource) 


_Qualquer coisa provisionada em cloud. A chave é o ID nativo do provedor (ARN na AWS, nome completo de recurso no GCP, resource ID no Azure), sempre junto de cloud.provider._

__



<div data-search-exclude markdown="1">


* __NOTE__: this is an abstract class and should not be instantiated directly


URI: [sec:Resource](https://example.org/security#Resource)





```mermaid
 classDiagram
    class Resource
    click Resource href "../Resource/"
      Entity <|-- Resource
        click Entity href "../Entity/"
      

      Resource <|-- Compute
        click Compute href "../Compute/"
      Resource <|-- DataStore
        click DataStore href "../DataStore/"
      Resource <|-- Network
        click Network href "../Network/"
      

      Resource : cloud_provider
        
      Resource : environment
        
      Resource : id
        
      Resource : name
        
      Resource : scope_name
        
      Resource : synthetic
        
      Resource : type
        
      
```





## Inheritance
* [Entity](Entity.md)
    * **Resource**
        * [Compute](Compute.md)
        * [DataStore](DataStore.md)
        * [Network](Network.md)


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
| [Accesses](Accesses.md) | [object](object.md) | range | [Resource](Resource.md) |
| [LocatedIn](LocatedIn.md) | [subject](subject.md) | any_of[range] | [Resource](Resource.md) |
| [BelongsTo](BelongsTo.md) | [subject](subject.md) | any_of[range] | [Resource](Resource.md) |
| [OwnedBy](OwnedBy.md) | [subject](subject.md) | any_of[range] | [Resource](Resource.md) |
| [PartOf](PartOf.md) | [subject](subject.md) | any_of[range] | [Resource](Resource.md) |
| [HasAddress](HasAddress.md) | [subject](subject.md) | range | [Resource](Resource.md) |
| [Affects](Affects.md) | [object](object.md) | any_of[range] | [Resource](Resource.md) |
| [Involves](Involves.md) | [object](object.md) | any_of[range] | [Resource](Resource.md) |
| [RefersTo](RefersTo.md) | [object](object.md) | any_of[range] | [Resource](Resource.md) |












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
| self | sec:Resource |
| native | sec:Resource |






## LinkML Source

<!-- TODO: investigate https://stackoverflow.com/questions/37606292/how-to-create-tabbed-code-blocks-in-mkdocs-or-sphinx -->

### Direct

<details>
```yaml
name: Resource
annotations:
  storage:
    tag: storage
    value: Graph
  key_description:
    tag: key_description
    value: id_provedor
description: 'Qualquer coisa provisionada em cloud. A chave é o ID nativo do provedor
  (ARN na AWS, nome completo de recurso no GCP, resource ID no Azure), sempre junto
  de cloud.provider.

  '
title: Recurso
from_schema: https://example.org/security
is_a: Entity
abstract: true

```
</details>

### Induced

<details>
```yaml
name: Resource
annotations:
  storage:
    tag: storage
    value: Graph
  key_description:
    tag: key_description
    value: id_provedor
description: 'Qualquer coisa provisionada em cloud. A chave é o ID nativo do provedor
  (ARN na AWS, nome completo de recurso no GCP, resource ID no Azure), sempre junto
  de cloud.provider.

  '
title: Recurso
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
    owner: Resource
    domain_of:
    - Entity
    range: string
    required: true
  type:
    name: type
    from_schema: https://example.org/security
    rank: 1000
    designates_type: true
    owner: Resource
    domain_of:
    - Entity
    - Relationship
    range: string
  name:
    name: name
    from_schema: https://example.org/security
    rank: 1000
    owner: Resource
    domain_of:
    - Entity
    range: string
  environment:
    name: environment
    from_schema: https://example.org/security
    rank: 1000
    owner: Resource
    domain_of:
    - Entity
    range: string
  cloud_provider:
    name: cloud_provider
    from_schema: https://example.org/security
    rank: 1000
    owner: Resource
    domain_of:
    - Entity
    range: string
  scope_name:
    name: scope_name
    from_schema: https://example.org/security
    rank: 1000
    owner: Resource
    domain_of:
    - Entity
    range: string
  synthetic:
    name: synthetic
    from_schema: https://example.org/security
    rank: 1000
    owner: Resource
    domain_of:
    - Entity
    range: boolean

```
</details></div>