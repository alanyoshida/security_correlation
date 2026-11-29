---
search:
  boost: 10.0
---

# Class: PODE_ASSUMIR (CanAssume) 


_Assunção de role, impersonation, delegação._



<div data-search-exclude markdown="1">



URI: [sec:CanAssume](https://example.org/security#CanAssume)





```mermaid
 classDiagram
    class CanAssume
    click CanAssume href "../CanAssume/"
      GraphRelationship <|-- CanAssume
        click GraphRelationship href "../GraphRelationship/"
      
      CanAssume : confidence
        
      CanAssume : object
        
          
    
        
        
        CanAssume --> "1" Identity : object
        click Identity href "../Identity/"
    

        
      CanAssume : ontology_version
        
      CanAssume : origin_level
        
          
    
        
        
        CanAssume --> "0..1" OriginLevel : origin_level
        click OriginLevel href "../OriginLevel/"
    

        
      CanAssume : pod
        
      CanAssume : rule
        
      CanAssume : since
        
      CanAssume : source
        
      CanAssume : subject
        
          
    
        
        
        CanAssume --> "1" Identity : subject
        click Identity href "../Identity/"
    

        
      CanAssume : type
        
      CanAssume : until
        
      
```





## Inheritance
* [Relationship](Relationship.md)
    * [GraphRelationship](GraphRelationship.md)
        * **CanAssume**


## Slots

| Name | Cardinality and Range | Description | Inheritance |
| ---  | --- | --- | --- |
| [type](type.md) | 0..1 <br/> [String](String.md) |  | [Relationship](Relationship.md) |
| [subject](subject.md) | 1 <br/> [Identity](Identity.md) |  | [Relationship](Relationship.md) |
| [object](object.md) | 1 <br/> [Identity](Identity.md) |  | [Relationship](Relationship.md) |
| [source](source.md) | 1 <br/> [String](String.md) | Sistema de origem (cartography, planilha, tenable_cs, inferido, humano) | [Relationship](Relationship.md) |
| [since](since.md) | 1 <br/> [Datetime](Datetime.md) | Início da validade | [Relationship](Relationship.md) |
| [until](until.md) | 0..1 <br/> [Datetime](Datetime.md) | Fim da validade | [Relationship](Relationship.md) |
| [confidence](confidence.md) | 0..1 <br/> [Float](Float.md) | De 0 a 1 | [Relationship](Relationship.md) |
| [origin_level](origin_level.md) | 0..1 <br/> [OriginLevel](OriginLevel.md) |  | [Relationship](Relationship.md) |
| [pod](pod.md) | 0..1 <br/> [String](String.md) |  | [Relationship](Relationship.md) |
| [rule](rule.md) | 0..1 <br/> [String](String.md) |  | [Relationship](Relationship.md) |
| [ontology_version](ontology_version.md) | 0..1 <br/> [String](String.md) |  | [Relationship](Relationship.md) |















## Identifier and Mapping Information



### Annotations

| property | value |
| --- | --- |
| storage | Graph |




### Schema Source


* from schema: https://example.org/security




## Mappings

| Mapping Type | Mapped Value |
| ---  | ---  |
| self | sec:CanAssume |
| native | sec:CanAssume |






## LinkML Source

<!-- TODO: investigate https://stackoverflow.com/questions/37606292/how-to-create-tabbed-code-blocks-in-mkdocs-or-sphinx -->

### Direct

<details>
```yaml
name: CanAssume
annotations:
  storage:
    tag: storage
    value: Graph
description: Assunção de role, impersonation, delegação.
title: PODE_ASSUMIR
from_schema: https://example.org/security
is_a: GraphRelationship
slot_usage:
  subject:
    name: subject
    range: Identity
  object:
    name: object
    range: Identity

```
</details>

### Induced

<details>
```yaml
name: CanAssume
annotations:
  storage:
    tag: storage
    value: Graph
description: Assunção de role, impersonation, delegação.
title: PODE_ASSUMIR
from_schema: https://example.org/security
is_a: GraphRelationship
slot_usage:
  subject:
    name: subject
    range: Identity
  object:
    name: object
    range: Identity
attributes:
  type:
    name: type
    from_schema: https://example.org/security
    rank: 1000
    designates_type: true
    owner: CanAssume
    domain_of:
    - Entity
    - Relationship
    range: string
  subject:
    name: subject
    from_schema: https://example.org/security
    rank: 1000
    owner: CanAssume
    domain_of:
    - Relationship
    relational_role: SUBJECT
    range: Identity
    required: true
  object:
    name: object
    from_schema: https://example.org/security
    rank: 1000
    owner: CanAssume
    domain_of:
    - Relationship
    relational_role: OBJECT
    range: Identity
    required: true
  source:
    name: source
    annotations:
      every_edge:
        tag: every_edge
        value: true
    description: Sistema de origem (cartography, planilha, tenable_cs, inferido, humano).
    title: fonte
    from_schema: https://example.org/security
    rank: 1000
    owner: CanAssume
    domain_of:
    - Relationship
    range: string
    required: true
  since:
    name: since
    annotations:
      every_edge:
        tag: every_edge
        value: true
    description: Início da validade.
    title: desde
    from_schema: https://example.org/security
    rank: 1000
    owner: CanAssume
    domain_of:
    - Relationship
    range: datetime
    required: true
  until:
    name: until
    annotations:
      every_edge:
        tag: every_edge
        value: true
    description: Fim da validade. Vazio enquanto valer.
    title: ate
    from_schema: https://example.org/security
    rank: 1000
    owner: CanAssume
    domain_of:
    - Relationship
    range: datetime
  confidence:
    name: confidence
    annotations:
      every_edge:
        tag: every_edge
        value: true
    description: De 0 a 1. Obrigatória quando a fonte é "inferido".
    title: confianca
    from_schema: https://example.org/security
    rank: 1000
    owner: CanAssume
    domain_of:
    - Relationship
    range: float
    minimum_value: 0
    maximum_value: 1
  origin_level:
    name: origin_level
    title: nivel_de_origem
    from_schema: https://example.org/security
    rank: 1000
    owner: CanAssume
    domain_of:
    - Relationship
    range: OriginLevel
  pod:
    name: pod
    from_schema: https://example.org/security
    rank: 1000
    owner: CanAssume
    domain_of:
    - Relationship
    range: string
  rule:
    name: rule
    from_schema: https://example.org/security
    rank: 1000
    owner: CanAssume
    domain_of:
    - Relationship
    range: string
  ontology_version:
    name: ontology_version
    from_schema: https://example.org/security
    rank: 1000
    owner: CanAssume
    domain_of:
    - Relationship
    range: string

```
</details></div>