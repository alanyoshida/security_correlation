---
search:
  boost: 10.0
---

# Class: ACESSA (Accesses) 


_Permissão efetiva. É o raio de impacto de uma identidade._



<div data-search-exclude markdown="1">



URI: [sec:Accesses](https://example.org/security#Accesses)





```mermaid
 classDiagram
    class Accesses
    click Accesses href "../Accesses/"
      GraphRelationship <|-- Accesses
        click GraphRelationship href "../GraphRelationship/"
      
      Accesses : confidence
        
      Accesses : level
        
          
    
        
        
        Accesses --> "1" AccessLevel : level
        click AccessLevel href "../AccessLevel/"
    

        
      Accesses : object
        
          
    
        
        
        Accesses --> "1" Resource : object
        click Resource href "../Resource/"
    

        
      Accesses : ontology_version
        
      Accesses : origin_level
        
          
    
        
        
        Accesses --> "0..1" OriginLevel : origin_level
        click OriginLevel href "../OriginLevel/"
    

        
      Accesses : pod
        
      Accesses : rule
        
      Accesses : since
        
      Accesses : source
        
      Accesses : subject
        
          
    
        
        
        Accesses --> "1" Identity : subject
        click Identity href "../Identity/"
    

        
      Accesses : type
        
      Accesses : until
        
      
```





## Inheritance
* [Relationship](Relationship.md)
    * [GraphRelationship](GraphRelationship.md)
        * **Accesses**


## Slots

| Name | Cardinality and Range | Description | Inheritance |
| ---  | --- | --- | --- |
| [level](level.md) | 1 <br/> [AccessLevel](AccessLevel.md) |  | direct |
| [type](type.md) | 0..1 <br/> [String](String.md) |  | [Relationship](Relationship.md) |
| [subject](subject.md) | 1 <br/> [Identity](Identity.md) |  | [Relationship](Relationship.md) |
| [object](object.md) | 1 <br/> [Resource](Resource.md) |  | [Relationship](Relationship.md) |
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
| self | sec:Accesses |
| native | sec:Accesses |






## LinkML Source

<!-- TODO: investigate https://stackoverflow.com/questions/37606292/how-to-create-tabbed-code-blocks-in-mkdocs-or-sphinx -->

### Direct

<details>
```yaml
name: Accesses
annotations:
  storage:
    tag: storage
    value: Graph
description: Permissão efetiva. É o raio de impacto de uma identidade.
title: ACESSA
from_schema: https://example.org/security
is_a: GraphRelationship
slot_usage:
  subject:
    name: subject
    range: Identity
  object:
    name: object
    range: Resource
attributes:
  level:
    name: level
    title: nivel
    from_schema: https://example.org/security
    domain_of:
    - Scope
    - Accesses
    range: AccessLevel
    required: true

```
</details>

### Induced

<details>
```yaml
name: Accesses
annotations:
  storage:
    tag: storage
    value: Graph
description: Permissão efetiva. É o raio de impacto de uma identidade.
title: ACESSA
from_schema: https://example.org/security
is_a: GraphRelationship
slot_usage:
  subject:
    name: subject
    range: Identity
  object:
    name: object
    range: Resource
attributes:
  level:
    name: level
    title: nivel
    from_schema: https://example.org/security
    owner: Accesses
    domain_of:
    - Scope
    - Accesses
    range: AccessLevel
    required: true
  type:
    name: type
    from_schema: https://example.org/security
    rank: 1000
    designates_type: true
    owner: Accesses
    domain_of:
    - Entity
    - Relationship
    range: string
  subject:
    name: subject
    from_schema: https://example.org/security
    rank: 1000
    owner: Accesses
    domain_of:
    - Relationship
    relational_role: SUBJECT
    range: Identity
    required: true
  object:
    name: object
    from_schema: https://example.org/security
    rank: 1000
    owner: Accesses
    domain_of:
    - Relationship
    relational_role: OBJECT
    range: Resource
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
    owner: Accesses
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
    owner: Accesses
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
    owner: Accesses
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
    owner: Accesses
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
    owner: Accesses
    domain_of:
    - Relationship
    range: OriginLevel
  pod:
    name: pod
    from_schema: https://example.org/security
    rank: 1000
    owner: Accesses
    domain_of:
    - Relationship
    range: string
  rule:
    name: rule
    from_schema: https://example.org/security
    rank: 1000
    owner: Accesses
    domain_of:
    - Relationship
    range: string
  ontology_version:
    name: ontology_version
    from_schema: https://example.org/security
    rank: 1000
    owner: Accesses
    domain_of:
    - Relationship
    range: string

```
</details></div>