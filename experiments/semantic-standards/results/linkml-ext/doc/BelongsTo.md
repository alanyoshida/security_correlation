---
search:
  boost: 10.0
---

# Class: PERTENCE_A (BelongsTo) 

<div data-search-exclude markdown="1">



URI: [sec:BelongsTo](https://example.org/security#BelongsTo)





```mermaid
 classDiagram
    class BelongsTo
    click BelongsTo href "../BelongsTo/"
      GraphRelationship <|-- BelongsTo
        click GraphRelationship href "../GraphRelationship/"
      
      BelongsTo : confidence
        
      BelongsTo : object
        
          
    
        
        
        BelongsTo --> "1" BusinessUnit : object
        click BusinessUnit href "../BusinessUnit/"
    

        
      BelongsTo : ontology_version
        
      BelongsTo : origin_level
        
          
    
        
        
        BelongsTo --> "1" OriginLevel : origin_level
        click OriginLevel href "../OriginLevel/"
    

        
      BelongsTo : pod
        
      BelongsTo : rule
        
      BelongsTo : since
        
      BelongsTo : source
        
      BelongsTo : subject
        
          
    
        
        
        BelongsTo --> "1" Entity : subject
        click Entity href "../Entity/"
    

        
      BelongsTo : type
        
      BelongsTo : until
        
      
```





## Inheritance
* [Relationship](Relationship.md)
    * [GraphRelationship](GraphRelationship.md)
        * **BelongsTo**


## Slots

| Name | Cardinality and Range | Description | Inheritance |
| ---  | --- | --- | --- |
| [type](type.md) | 0..1 <br/> [String](String.md) |  | [Relationship](Relationship.md) |
| [subject](subject.md) | 1 <br/> [Entity](Entity.md)&nbsp;or&nbsp;<br />[Resource](Resource.md)&nbsp;or&nbsp;<br />[Scope](Scope.md)&nbsp;or&nbsp;<br />[Image](Image.md)&nbsp;or&nbsp;<br />[Repository](Repository.md) |  | [Relationship](Relationship.md) |
| [object](object.md) | 1 <br/> [BusinessUnit](BusinessUnit.md) |  | [Relationship](Relationship.md) |
| [source](source.md) | 1 <br/> [String](String.md) | Sistema de origem (cartography, planilha, tenable_cs, inferido, humano) | [Relationship](Relationship.md) |
| [since](since.md) | 1 <br/> [Datetime](Datetime.md) | Início da validade | [Relationship](Relationship.md) |
| [until](until.md) | 0..1 <br/> [Datetime](Datetime.md) | Fim da validade | [Relationship](Relationship.md) |
| [confidence](confidence.md) | 0..1 <br/> [Float](Float.md) | De 0 a 1 | [Relationship](Relationship.md) |
| [origin_level](origin_level.md) | 1 <br/> [OriginLevel](OriginLevel.md) |  | [Relationship](Relationship.md) |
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
| self | sec:BelongsTo |
| native | sec:BelongsTo |






## LinkML Source

<!-- TODO: investigate https://stackoverflow.com/questions/37606292/how-to-create-tabbed-code-blocks-in-mkdocs-or-sphinx -->

### Direct

<details>
```yaml
name: BelongsTo
annotations:
  storage:
    tag: storage
    value: Graph
title: PERTENCE_A
from_schema: https://example.org/security
is_a: GraphRelationship
slot_usage:
  subject:
    name: subject
    any_of:
    - range: Resource
    - range: Scope
    - range: Image
    - range: Repository
  object:
    name: object
    range: BusinessUnit
  origin_level:
    name: origin_level
    required: true

```
</details>

### Induced

<details>
```yaml
name: BelongsTo
annotations:
  storage:
    tag: storage
    value: Graph
title: PERTENCE_A
from_schema: https://example.org/security
is_a: GraphRelationship
slot_usage:
  subject:
    name: subject
    any_of:
    - range: Resource
    - range: Scope
    - range: Image
    - range: Repository
  object:
    name: object
    range: BusinessUnit
  origin_level:
    name: origin_level
    required: true
attributes:
  type:
    name: type
    from_schema: https://example.org/security
    rank: 1000
    designates_type: true
    owner: BelongsTo
    domain_of:
    - Entity
    - Relationship
    range: string
  subject:
    name: subject
    from_schema: https://example.org/security
    rank: 1000
    owner: BelongsTo
    domain_of:
    - Relationship
    relational_role: SUBJECT
    range: Entity
    required: true
    any_of:
    - range: Resource
    - range: Scope
    - range: Image
    - range: Repository
  object:
    name: object
    from_schema: https://example.org/security
    rank: 1000
    owner: BelongsTo
    domain_of:
    - Relationship
    relational_role: OBJECT
    range: BusinessUnit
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
    owner: BelongsTo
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
    owner: BelongsTo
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
    owner: BelongsTo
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
    owner: BelongsTo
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
    owner: BelongsTo
    domain_of:
    - Relationship
    range: OriginLevel
    required: true
  pod:
    name: pod
    from_schema: https://example.org/security
    rank: 1000
    owner: BelongsTo
    domain_of:
    - Relationship
    range: string
  rule:
    name: rule
    from_schema: https://example.org/security
    rank: 1000
    owner: BelongsTo
    domain_of:
    - Relationship
    range: string
  ontology_version:
    name: ontology_version
    from_schema: https://example.org/security
    rank: 1000
    owner: BelongsTo
    domain_of:
    - Relationship
    range: string

```
</details></div>