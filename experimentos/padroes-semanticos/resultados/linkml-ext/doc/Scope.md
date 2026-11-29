---
search:
  boost: 10.0
---

# Class: Escopo (Scope) 


_Contêiner da hierarquia do provedor. O atributo "nivel" diz qual: organizacao, agrupador (pasta, OU, grupo de gestão) ou escopo (conta, projeto, assinatura)._

__



<div data-search-exclude markdown="1">



URI: [sec:Scope](https://example.org/security#Scope)





```mermaid
 classDiagram
    class Scope
    click Scope href "../Scope/"
      Entity <|-- Scope
        click Entity href "../Entity/"
      
      Scope : cloud_provider
        
      Scope : environment
        
      Scope : id
        
      Scope : level
        
          
    
        
        
        Scope --> "1" ScopeLevel : level
        click ScopeLevel href "../ScopeLevel/"
    

        
      Scope : name
        
      Scope : scope_name
        
      Scope : synthetic
        
      Scope : type
        
      
```





## Inheritance
* [Entity](Entity.md)
    * **Scope**


## Slots

| Name | Cardinality and Range | Description | Inheritance |
| ---  | --- | --- | --- |
| [level](level.md) | 1 <br/> [ScopeLevel](ScopeLevel.md) |  | direct |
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
| [LocatedIn](LocatedIn.md) | [object](object.md) | range | [Scope](Scope.md) |
| [ChildOf](ChildOf.md) | [subject](subject.md) | range | [Scope](Scope.md) |
| [ChildOf](ChildOf.md) | [object](object.md) | range | [Scope](Scope.md) |
| [BelongsTo](BelongsTo.md) | [subject](subject.md) | any_of[range] | [Scope](Scope.md) |
| [OwnedBy](OwnedBy.md) | [subject](subject.md) | any_of[range] | [Scope](Scope.md) |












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
| self | sec:Scope |
| native | sec:Scope |






## LinkML Source

<!-- TODO: investigate https://stackoverflow.com/questions/37606292/how-to-create-tabbed-code-blocks-in-mkdocs-or-sphinx -->

### Direct

<details>
```yaml
name: Scope
annotations:
  storage:
    tag: storage
    value: Graph
  key_description:
    tag: key_description
    value: id_provedor
description: 'Contêiner da hierarquia do provedor. O atributo "nivel" diz qual: organizacao,
  agrupador (pasta, OU, grupo de gestão) ou escopo (conta, projeto, assinatura).

  '
title: Escopo
from_schema: https://example.org/security
is_a: Entity
attributes:
  level:
    name: level
    from_schema: https://example.org/security
    rank: 1000
    domain_of:
    - Scope
    - Accesses
    range: ScopeLevel
    required: true

```
</details>

### Induced

<details>
```yaml
name: Scope
annotations:
  storage:
    tag: storage
    value: Graph
  key_description:
    tag: key_description
    value: id_provedor
description: 'Contêiner da hierarquia do provedor. O atributo "nivel" diz qual: organizacao,
  agrupador (pasta, OU, grupo de gestão) ou escopo (conta, projeto, assinatura).

  '
title: Escopo
from_schema: https://example.org/security
is_a: Entity
attributes:
  level:
    name: level
    from_schema: https://example.org/security
    rank: 1000
    owner: Scope
    domain_of:
    - Scope
    - Accesses
    range: ScopeLevel
    required: true
  id:
    name: id
    description: Canonical ID. For cloud resources, the provider's native ID.
    from_schema: https://example.org/security
    rank: 1000
    identifier: true
    owner: Scope
    domain_of:
    - Entity
    range: string
    required: true
  type:
    name: type
    from_schema: https://example.org/security
    rank: 1000
    designates_type: true
    owner: Scope
    domain_of:
    - Entity
    - Relationship
    range: string
  name:
    name: name
    from_schema: https://example.org/security
    rank: 1000
    owner: Scope
    domain_of:
    - Entity
    range: string
  environment:
    name: environment
    from_schema: https://example.org/security
    rank: 1000
    owner: Scope
    domain_of:
    - Entity
    range: string
  cloud_provider:
    name: cloud_provider
    from_schema: https://example.org/security
    rank: 1000
    owner: Scope
    domain_of:
    - Entity
    range: string
  scope_name:
    name: scope_name
    from_schema: https://example.org/security
    rank: 1000
    owner: Scope
    domain_of:
    - Entity
    range: string
  synthetic:
    name: synthetic
    from_schema: https://example.org/security
    rank: 1000
    owner: Scope
    domain_of:
    - Entity
    range: boolean

```
</details></div>