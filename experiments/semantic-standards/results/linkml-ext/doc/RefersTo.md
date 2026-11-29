---
search:
  boost: 10.0
---

# Class: REFERE_SE_A (RefersTo) 

<div data-search-exclude markdown="1">



URI: [sec:RefersTo](https://example.org/security#RefersTo)





```mermaid
 classDiagram
    class RefersTo
    click RefersTo href "../RefersTo/"
      FactRelationship <|-- RefersTo
        click FactRelationship href "../FactRelationship/"
      
      RefersTo : confidence
        
      RefersTo : object
        
          
    
        
        
        RefersTo --> "1" Entity : object
        click Entity href "../Entity/"
    

        
      RefersTo : ontology_version
        
      RefersTo : origin_level
        
          
    
        
        
        RefersTo --> "0..1" OriginLevel : origin_level
        click OriginLevel href "../OriginLevel/"
    

        
      RefersTo : pod
        
      RefersTo : rule
        
      RefersTo : since
        
      RefersTo : source
        
      RefersTo : subject
        
          
    
        
        
        RefersTo --> "1" Risk : subject
        click Risk href "../Risk/"
    

        
      RefersTo : type
        
      RefersTo : until
        
      
```





## Inheritance
* [Relationship](Relationship.md)
    * [FactRelationship](FactRelationship.md)
        * **RefersTo**


## Slots

| Name | Cardinality and Range | Description | Inheritance |
| ---  | --- | --- | --- |
| [type](type.md) | 0..1 <br/> [String](String.md) |  | [Relationship](Relationship.md) |
| [subject](subject.md) | 1 <br/> [Risk](Risk.md) |  | [Relationship](Relationship.md) |
| [object](object.md) | 1 <br/> [Entity](Entity.md)&nbsp;or&nbsp;<br />[BusinessUnit](BusinessUnit.md)&nbsp;or&nbsp;<br />[Service](Service.md)&nbsp;or&nbsp;<br />[Resource](Resource.md) |  | [Relationship](Relationship.md) |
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
| storage | Facts |




### Schema Source


* from schema: https://example.org/security




## Mappings

| Mapping Type | Mapped Value |
| ---  | ---  |
| self | sec:RefersTo |
| native | sec:RefersTo |






## LinkML Source

<!-- TODO: investigate https://stackoverflow.com/questions/37606292/how-to-create-tabbed-code-blocks-in-mkdocs-or-sphinx -->

### Direct

<details>
```yaml
name: RefersTo
annotations:
  storage:
    tag: storage
    value: Facts
title: REFERE_SE_A
from_schema: https://example.org/security
is_a: FactRelationship
slot_usage:
  subject:
    name: subject
    range: Risk
  object:
    name: object
    any_of:
    - range: BusinessUnit
    - range: Service
    - range: Resource

```
</details>

### Induced

<details>
```yaml
name: RefersTo
annotations:
  storage:
    tag: storage
    value: Facts
title: REFERE_SE_A
from_schema: https://example.org/security
is_a: FactRelationship
slot_usage:
  subject:
    name: subject
    range: Risk
  object:
    name: object
    any_of:
    - range: BusinessUnit
    - range: Service
    - range: Resource
attributes:
  type:
    name: type
    from_schema: https://example.org/security
    rank: 1000
    designates_type: true
    owner: RefersTo
    domain_of:
    - Entity
    - Relationship
    range: string
  subject:
    name: subject
    from_schema: https://example.org/security
    rank: 1000
    owner: RefersTo
    domain_of:
    - Relationship
    relational_role: SUBJECT
    range: Risk
    required: true
  object:
    name: object
    from_schema: https://example.org/security
    rank: 1000
    owner: RefersTo
    domain_of:
    - Relationship
    relational_role: OBJECT
    range: Entity
    required: true
    any_of:
    - range: BusinessUnit
    - range: Service
    - range: Resource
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
    owner: RefersTo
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
    owner: RefersTo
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
    owner: RefersTo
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
    owner: RefersTo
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
    owner: RefersTo
    domain_of:
    - Relationship
    range: OriginLevel
  pod:
    name: pod
    from_schema: https://example.org/security
    rank: 1000
    owner: RefersTo
    domain_of:
    - Relationship
    range: string
  rule:
    name: rule
    from_schema: https://example.org/security
    rank: 1000
    owner: RefersTo
    domain_of:
    - Relationship
    range: string
  ontology_version:
    name: ontology_version
    from_schema: https://example.org/security
    rank: 1000
    owner: RefersTo
    domain_of:
    - Relationship
    range: string

```
</details></div>