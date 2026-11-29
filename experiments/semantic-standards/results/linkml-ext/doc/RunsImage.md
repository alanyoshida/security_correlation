---
search:
  boost: 10.0
---

# Class: EXECUTA (RunsImage) 

<div data-search-exclude markdown="1">



URI: [sec:RunsImage](https://example.org/security#RunsImage)





```mermaid
 classDiagram
    class RunsImage
    click RunsImage href "../RunsImage/"
      GraphRelationship <|-- RunsImage
        click GraphRelationship href "../GraphRelationship/"
      
      RunsImage : confidence
        
      RunsImage : object
        
          
    
        
        
        RunsImage --> "1" Image : object
        click Image href "../Image/"
    

        
      RunsImage : ontology_version
        
      RunsImage : origin_level
        
          
    
        
        
        RunsImage --> "0..1" OriginLevel : origin_level
        click OriginLevel href "../OriginLevel/"
    

        
      RunsImage : pod
        
      RunsImage : rule
        
      RunsImage : since
        
      RunsImage : source
        
      RunsImage : subject
        
          
    
        
        
        RunsImage --> "1" Compute : subject
        click Compute href "../Compute/"
    

        
      RunsImage : type
        
      RunsImage : until
        
      
```





## Inheritance
* [Relationship](Relationship.md)
    * [GraphRelationship](GraphRelationship.md)
        * **RunsImage**


## Slots

| Name | Cardinality and Range | Description | Inheritance |
| ---  | --- | --- | --- |
| [type](type.md) | 0..1 <br/> [String](String.md) |  | [Relationship](Relationship.md) |
| [subject](subject.md) | 1 <br/> [Compute](Compute.md) |  | [Relationship](Relationship.md) |
| [object](object.md) | 1 <br/> [Image](Image.md) |  | [Relationship](Relationship.md) |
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
| self | sec:RunsImage |
| native | sec:RunsImage |






## LinkML Source

<!-- TODO: investigate https://stackoverflow.com/questions/37606292/how-to-create-tabbed-code-blocks-in-mkdocs-or-sphinx -->

### Direct

<details>
```yaml
name: RunsImage
annotations:
  storage:
    tag: storage
    value: Graph
title: EXECUTA
from_schema: https://example.org/security
is_a: GraphRelationship
slot_usage:
  subject:
    name: subject
    range: Compute
  object:
    name: object
    range: Image

```
</details>

### Induced

<details>
```yaml
name: RunsImage
annotations:
  storage:
    tag: storage
    value: Graph
title: EXECUTA
from_schema: https://example.org/security
is_a: GraphRelationship
slot_usage:
  subject:
    name: subject
    range: Compute
  object:
    name: object
    range: Image
attributes:
  type:
    name: type
    from_schema: https://example.org/security
    rank: 1000
    designates_type: true
    owner: RunsImage
    domain_of:
    - Entity
    - Relationship
    range: string
  subject:
    name: subject
    from_schema: https://example.org/security
    rank: 1000
    owner: RunsImage
    domain_of:
    - Relationship
    relational_role: SUBJECT
    range: Compute
    required: true
  object:
    name: object
    from_schema: https://example.org/security
    rank: 1000
    owner: RunsImage
    domain_of:
    - Relationship
    relational_role: OBJECT
    range: Image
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
    owner: RunsImage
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
    owner: RunsImage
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
    owner: RunsImage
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
    owner: RunsImage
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
    owner: RunsImage
    domain_of:
    - Relationship
    range: OriginLevel
  pod:
    name: pod
    from_schema: https://example.org/security
    rank: 1000
    owner: RunsImage
    domain_of:
    - Relationship
    range: string
  rule:
    name: rule
    from_schema: https://example.org/security
    rank: 1000
    owner: RunsImage
    domain_of:
    - Relationship
    range: string
  ontology_version:
    name: ontology_version
    from_schema: https://example.org/security
    rank: 1000
    owner: RunsImage
    domain_of:
    - Relationship
    range: string

```
</details></div>