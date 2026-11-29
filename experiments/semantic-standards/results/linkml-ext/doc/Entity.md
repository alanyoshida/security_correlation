---
search:
  boost: 10.0
---

# Class: Entity 


_Anything stored as a node of the graph._



<div data-search-exclude markdown="1">


* __NOTE__: this is an abstract class and should not be instantiated directly


URI: [sec:Entity](https://example.org/security#Entity)





```mermaid
 classDiagram
    class Entity
    click Entity href "../Entity/"
      Entity <|-- Resource
        click Resource href "../Resource/"
      Entity <|-- Identity
        click Identity href "../Identity/"
      Entity <|-- Credential
        click Credential href "../Credential/"
      Entity <|-- Scope
        click Scope href "../Scope/"
      Entity <|-- BusinessUnit
        click BusinessUnit href "../BusinessUnit/"
      Entity <|-- Owner
        click Owner href "../Owner/"
      Entity <|-- Repository
        click Repository href "../Repository/"
      Entity <|-- Image
        click Image href "../Image/"
      Entity <|-- Service
        click Service href "../Service/"
      Entity <|-- NetworkAddress
        click NetworkAddress href "../NetworkAddress/"
      
      Entity : cloud_provider
        
      Entity : environment
        
      Entity : id
        
      Entity : name
        
      Entity : scope_name
        
      Entity : synthetic
        
      Entity : type
        
      
```





## Inheritance
* **Entity**
    * [Resource](Resource.md)
    * [Identity](Identity.md)
    * [Credential](Credential.md)
    * [Scope](Scope.md)
    * [BusinessUnit](BusinessUnit.md)
    * [Owner](Owner.md)
    * [Repository](Repository.md)
    * [Image](Image.md)
    * [Service](Service.md)
    * [NetworkAddress](NetworkAddress.md)


## Slots

| Name | Cardinality and Range | Description | Inheritance |
| ---  | --- | --- | --- |
| [id](id.md) | 1 <br/> [String](String.md) | Canonical ID | direct |
| [type](type.md) | 0..1 <br/> [String](String.md) |  | direct |
| [name](name.md) | 0..1 <br/> [String](String.md) |  | direct |
| [environment](environment.md) | 0..1 <br/> [String](String.md) |  | direct |
| [cloud_provider](cloud_provider.md) | 0..1 <br/> [String](String.md) |  | direct |
| [scope_name](scope_name.md) | 0..1 <br/> [String](String.md) |  | direct |
| [synthetic](synthetic.md) | 0..1 <br/> [Boolean](Boolean.md) |  | direct |





## Usages

| used by | used in | type | used |
| ---  | --- | --- | --- |
| [Relationship](Relationship.md) | [subject](subject.md) | range | [Entity](Entity.md) |
| [Relationship](Relationship.md) | [object](object.md) | range | [Entity](Entity.md) |
| [GraphRelationship](GraphRelationship.md) | [subject](subject.md) | range | [Entity](Entity.md) |
| [GraphRelationship](GraphRelationship.md) | [object](object.md) | range | [Entity](Entity.md) |
| [FactRelationship](FactRelationship.md) | [subject](subject.md) | range | [Entity](Entity.md) |
| [FactRelationship](FactRelationship.md) | [object](object.md) | range | [Entity](Entity.md) |
| [LocatedIn](LocatedIn.md) | [subject](subject.md) | range | [Entity](Entity.md) |
| [BelongsTo](BelongsTo.md) | [subject](subject.md) | range | [Entity](Entity.md) |
| [OwnedBy](OwnedBy.md) | [subject](subject.md) | range | [Entity](Entity.md) |
| [PartOf](PartOf.md) | [subject](subject.md) | range | [Entity](Entity.md) |
| [Affects](Affects.md) | [object](object.md) | range | [Entity](Entity.md) |
| [Involves](Involves.md) | [object](object.md) | range | [Entity](Entity.md) |
| [RefersTo](RefersTo.md) | [object](object.md) | range | [Entity](Entity.md) |
| [Container](Container.md) | [nodes](nodes.md) | range | [Entity](Entity.md) |












## Identifier and Mapping Information





### Schema Source


* from schema: https://example.org/security




## Mappings

| Mapping Type | Mapped Value |
| ---  | ---  |
| self | sec:Entity |
| native | sec:Entity |






## LinkML Source

<!-- TODO: investigate https://stackoverflow.com/questions/37606292/how-to-create-tabbed-code-blocks-in-mkdocs-or-sphinx -->

### Direct

<details>
```yaml
name: Entity
description: Anything stored as a node of the graph.
from_schema: https://example.org/security
abstract: true
slots:
- id
- type
- name
- environment
- cloud_provider
- scope_name
- synthetic

```
</details>

### Induced

<details>
```yaml
name: Entity
description: Anything stored as a node of the graph.
from_schema: https://example.org/security
abstract: true
attributes:
  id:
    name: id
    description: Canonical ID. For cloud resources, the provider's native ID.
    from_schema: https://example.org/security
    rank: 1000
    identifier: true
    owner: Entity
    domain_of:
    - Entity
    range: string
    required: true
  type:
    name: type
    from_schema: https://example.org/security
    rank: 1000
    designates_type: true
    owner: Entity
    domain_of:
    - Entity
    - Relationship
    range: string
  name:
    name: name
    from_schema: https://example.org/security
    rank: 1000
    owner: Entity
    domain_of:
    - Entity
    range: string
  environment:
    name: environment
    from_schema: https://example.org/security
    rank: 1000
    owner: Entity
    domain_of:
    - Entity
    range: string
  cloud_provider:
    name: cloud_provider
    from_schema: https://example.org/security
    rank: 1000
    owner: Entity
    domain_of:
    - Entity
    range: string
  scope_name:
    name: scope_name
    from_schema: https://example.org/security
    rank: 1000
    owner: Entity
    domain_of:
    - Entity
    range: string
  synthetic:
    name: synthetic
    from_schema: https://example.org/security
    rank: 1000
    owner: Entity
    domain_of:
    - Entity
    range: boolean

```
</details></div>