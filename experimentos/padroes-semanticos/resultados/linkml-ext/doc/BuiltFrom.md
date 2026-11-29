---
search:
  boost: 10.0
---

# Class: CONSTRUIDA_DE (BuiltFrom) 


_Vem das labels OCI de origem gravadas pelo pipeline._



<div data-search-exclude markdown="1">



URI: [sec:BuiltFrom](https://example.org/security#BuiltFrom)





```mermaid
 classDiagram
    class BuiltFrom
    click BuiltFrom href "../BuiltFrom/"
      GraphRelationship <|-- BuiltFrom
        click GraphRelationship href "../GraphRelationship/"
      
      BuiltFrom : confidence
        
      BuiltFrom : object
        
          
    
        
        
        BuiltFrom --> "1" Repository : object
        click Repository href "../Repository/"
    

        
      BuiltFrom : ontology_version
        
      BuiltFrom : origin_level
        
          
    
        
        
        BuiltFrom --> "0..1" OriginLevel : origin_level
        click OriginLevel href "../OriginLevel/"
    

        
      BuiltFrom : pod
        
      BuiltFrom : rule
        
      BuiltFrom : since
        
      BuiltFrom : source
        
      BuiltFrom : subject
        
          
    
        
        
        BuiltFrom --> "1" Image : subject
        click Image href "../Image/"
    

        
      BuiltFrom : type
        
      BuiltFrom : until
        
      
```





## Inheritance
* [Relationship](Relationship.md)
    * [GraphRelationship](GraphRelationship.md)
        * **BuiltFrom**


## Slots

| Name | Cardinality and Range | Description | Inheritance |
| ---  | --- | --- | --- |
| [type](type.md) | 0..1 <br/> [String](String.md) |  | [Relationship](Relationship.md) |
| [subject](subject.md) | 1 <br/> [Image](Image.md) |  | [Relationship](Relationship.md) |
| [object](object.md) | 1 <br/> [Repository](Repository.md) |  | [Relationship](Relationship.md) |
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
| self | sec:BuiltFrom |
| native | sec:BuiltFrom |






## LinkML Source

<!-- TODO: investigate https://stackoverflow.com/questions/37606292/how-to-create-tabbed-code-blocks-in-mkdocs-or-sphinx -->

### Direct

<details>
```yaml
name: BuiltFrom
annotations:
  storage:
    tag: storage
    value: Graph
description: Vem das labels OCI de origem gravadas pelo pipeline.
title: CONSTRUIDA_DE
from_schema: https://example.org/security
is_a: GraphRelationship
slot_usage:
  subject:
    name: subject
    range: Image
  object:
    name: object
    range: Repository

```
</details>

### Induced

<details>
```yaml
name: BuiltFrom
annotations:
  storage:
    tag: storage
    value: Graph
description: Vem das labels OCI de origem gravadas pelo pipeline.
title: CONSTRUIDA_DE
from_schema: https://example.org/security
is_a: GraphRelationship
slot_usage:
  subject:
    name: subject
    range: Image
  object:
    name: object
    range: Repository
attributes:
  type:
    name: type
    from_schema: https://example.org/security
    rank: 1000
    designates_type: true
    owner: BuiltFrom
    domain_of:
    - Entity
    - Relationship
    range: string
  subject:
    name: subject
    from_schema: https://example.org/security
    rank: 1000
    owner: BuiltFrom
    domain_of:
    - Relationship
    relational_role: SUBJECT
    range: Image
    required: true
  object:
    name: object
    from_schema: https://example.org/security
    rank: 1000
    owner: BuiltFrom
    domain_of:
    - Relationship
    relational_role: OBJECT
    range: Repository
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
    owner: BuiltFrom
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
    owner: BuiltFrom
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
    owner: BuiltFrom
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
    owner: BuiltFrom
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
    owner: BuiltFrom
    domain_of:
    - Relationship
    range: OriginLevel
  pod:
    name: pod
    from_schema: https://example.org/security
    rank: 1000
    owner: BuiltFrom
    domain_of:
    - Relationship
    range: string
  rule:
    name: rule
    from_schema: https://example.org/security
    rank: 1000
    owner: BuiltFrom
    domain_of:
    - Relationship
    range: string
  ontology_version:
    name: ontology_version
    from_schema: https://example.org/security
    rank: 1000
    owner: BuiltFrom
    domain_of:
    - Relationship
    range: string

```
</details></div>