---
search:
  boost: 10.0
---

# Class: FILHO_DE (ChildOf) 

<div data-search-exclude markdown="1">



URI: [sec:ChildOf](https://example.org/security#ChildOf)





```mermaid
 classDiagram
    class ChildOf
    click ChildOf href "../ChildOf/"
      GraphRelationship <|-- ChildOf
        click GraphRelationship href "../GraphRelationship/"
      
      ChildOf : confidence
        
      ChildOf : object
        
          
    
        
        
        ChildOf --> "1" Scope : object
        click Scope href "../Scope/"
    

        
      ChildOf : ontology_version
        
      ChildOf : origin_level
        
          
    
        
        
        ChildOf --> "0..1" OriginLevel : origin_level
        click OriginLevel href "../OriginLevel/"
    

        
      ChildOf : pod
        
      ChildOf : rule
        
      ChildOf : since
        
      ChildOf : source
        
      ChildOf : subject
        
          
    
        
        
        ChildOf --> "1" Scope : subject
        click Scope href "../Scope/"
    

        
      ChildOf : type
        
      ChildOf : until
        
      
```





## Inheritance
* [Relationship](Relationship.md)
    * [GraphRelationship](GraphRelationship.md)
        * **ChildOf**


## Slots

| Name | Cardinality and Range | Description | Inheritance |
| ---  | --- | --- | --- |
| [type](type.md) | 0..1 <br/> [String](String.md) |  | [Relationship](Relationship.md) |
| [subject](subject.md) | 1 <br/> [Scope](Scope.md) |  | [Relationship](Relationship.md) |
| [object](object.md) | 1 <br/> [Scope](Scope.md) |  | [Relationship](Relationship.md) |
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
| transitive | True |




### Schema Source


* from schema: https://example.org/security




## Mappings

| Mapping Type | Mapped Value |
| ---  | ---  |
| self | sec:ChildOf |
| native | sec:ChildOf |






## LinkML Source

<!-- TODO: investigate https://stackoverflow.com/questions/37606292/how-to-create-tabbed-code-blocks-in-mkdocs-or-sphinx -->

### Direct

<details>
```yaml
name: ChildOf
annotations:
  storage:
    tag: storage
    value: Graph
  transitive:
    tag: transitive
    value: true
title: FILHO_DE
from_schema: https://example.org/security
is_a: GraphRelationship
slot_usage:
  subject:
    name: subject
    range: Scope
  object:
    name: object
    range: Scope

```
</details>

### Induced

<details>
```yaml
name: ChildOf
annotations:
  storage:
    tag: storage
    value: Graph
  transitive:
    tag: transitive
    value: true
title: FILHO_DE
from_schema: https://example.org/security
is_a: GraphRelationship
slot_usage:
  subject:
    name: subject
    range: Scope
  object:
    name: object
    range: Scope
attributes:
  type:
    name: type
    from_schema: https://example.org/security
    rank: 1000
    designates_type: true
    owner: ChildOf
    domain_of:
    - Entity
    - Relationship
    range: string
  subject:
    name: subject
    from_schema: https://example.org/security
    rank: 1000
    owner: ChildOf
    domain_of:
    - Relationship
    relational_role: SUBJECT
    range: Scope
    required: true
  object:
    name: object
    from_schema: https://example.org/security
    rank: 1000
    owner: ChildOf
    domain_of:
    - Relationship
    relational_role: OBJECT
    range: Scope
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
    owner: ChildOf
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
    owner: ChildOf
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
    owner: ChildOf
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
    owner: ChildOf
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
    owner: ChildOf
    domain_of:
    - Relationship
    range: OriginLevel
  pod:
    name: pod
    from_schema: https://example.org/security
    rank: 1000
    owner: ChildOf
    domain_of:
    - Relationship
    range: string
  rule:
    name: rule
    from_schema: https://example.org/security
    rank: 1000
    owner: ChildOf
    domain_of:
    - Relationship
    range: string
  ontology_version:
    name: ontology_version
    from_schema: https://example.org/security
    rank: 1000
    owner: ChildOf
    domain_of:
    - Relationship
    range: string

```
</details></div>