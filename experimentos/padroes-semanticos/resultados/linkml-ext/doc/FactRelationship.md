---
search:
  boost: 10.0
---

# Class: FactRelationship 


_Stored as the target ID inside the Elasticsearch document._



<div data-search-exclude markdown="1">


* __NOTE__: this is an abstract class and should not be instantiated directly


URI: [sec:FactRelationship](https://example.org/security#FactRelationship)





```mermaid
 classDiagram
    class FactRelationship
    click FactRelationship href "../FactRelationship/"
      Relationship <|-- FactRelationship
        click Relationship href "../Relationship/"
      

      FactRelationship <|-- Affects
        click Affects href "../Affects/"
      FactRelationship <|-- Involves
        click Involves href "../Involves/"
      FactRelationship <|-- RefersTo
        click RefersTo href "../RefersTo/"
      

      FactRelationship : confidence
        
      FactRelationship : object
        
          
    
        
        
        FactRelationship --> "1" Entity : object
        click Entity href "../Entity/"
    

        
      FactRelationship : ontology_version
        
      FactRelationship : origin_level
        
          
    
        
        
        FactRelationship --> "0..1" OriginLevel : origin_level
        click OriginLevel href "../OriginLevel/"
    

        
      FactRelationship : pod
        
      FactRelationship : rule
        
      FactRelationship : since
        
      FactRelationship : source
        
      FactRelationship : subject
        
          
    
        
        
        FactRelationship --> "1" Entity : subject
        click Entity href "../Entity/"
    

        
      FactRelationship : type
        
      FactRelationship : until
        
      
```





## Inheritance
* [Relationship](Relationship.md)
    * **FactRelationship**
        * [Affects](Affects.md)
        * [Involves](Involves.md)
        * [RefersTo](RefersTo.md)


## Slots

| Name | Cardinality and Range | Description | Inheritance |
| ---  | --- | --- | --- |
| [type](type.md) | 0..1 <br/> [String](String.md) |  | [Relationship](Relationship.md) |
| [subject](subject.md) | 1 <br/> [Entity](Entity.md) |  | [Relationship](Relationship.md) |
| [object](object.md) | 1 <br/> [Entity](Entity.md) |  | [Relationship](Relationship.md) |
| [source](source.md) | 1 <br/> [String](String.md) | Sistema de origem (cartography, planilha, tenable_cs, inferido, humano) | [Relationship](Relationship.md) |
| [since](since.md) | 1 <br/> [Datetime](Datetime.md) | Início da validade | [Relationship](Relationship.md) |
| [until](until.md) | 0..1 <br/> [Datetime](Datetime.md) | Fim da validade | [Relationship](Relationship.md) |
| [confidence](confidence.md) | 0..1 <br/> [Float](Float.md) | De 0 a 1 | [Relationship](Relationship.md) |
| [origin_level](origin_level.md) | 0..1 <br/> [OriginLevel](OriginLevel.md) |  | [Relationship](Relationship.md) |
| [pod](pod.md) | 0..1 <br/> [String](String.md) |  | [Relationship](Relationship.md) |
| [rule](rule.md) | 0..1 <br/> [String](String.md) |  | [Relationship](Relationship.md) |
| [ontology_version](ontology_version.md) | 0..1 <br/> [String](String.md) |  | [Relationship](Relationship.md) |















## Identifier and Mapping Information





### Schema Source


* from schema: https://example.org/security




## Mappings

| Mapping Type | Mapped Value |
| ---  | ---  |
| self | sec:FactRelationship |
| native | sec:FactRelationship |






## LinkML Source

<!-- TODO: investigate https://stackoverflow.com/questions/37606292/how-to-create-tabbed-code-blocks-in-mkdocs-or-sphinx -->

### Direct

<details>
```yaml
name: FactRelationship
description: Stored as the target ID inside the Elasticsearch document.
from_schema: https://example.org/security
is_a: Relationship
abstract: true

```
</details>

### Induced

<details>
```yaml
name: FactRelationship
description: Stored as the target ID inside the Elasticsearch document.
from_schema: https://example.org/security
is_a: Relationship
abstract: true
attributes:
  type:
    name: type
    from_schema: https://example.org/security
    rank: 1000
    designates_type: true
    owner: FactRelationship
    domain_of:
    - Entity
    - Relationship
    range: string
  subject:
    name: subject
    from_schema: https://example.org/security
    rank: 1000
    owner: FactRelationship
    domain_of:
    - Relationship
    relational_role: SUBJECT
    range: Entity
    required: true
  object:
    name: object
    from_schema: https://example.org/security
    rank: 1000
    owner: FactRelationship
    domain_of:
    - Relationship
    relational_role: OBJECT
    range: Entity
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
    owner: FactRelationship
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
    owner: FactRelationship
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
    owner: FactRelationship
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
    owner: FactRelationship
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
    owner: FactRelationship
    domain_of:
    - Relationship
    range: OriginLevel
  pod:
    name: pod
    from_schema: https://example.org/security
    rank: 1000
    owner: FactRelationship
    domain_of:
    - Relationship
    range: string
  rule:
    name: rule
    from_schema: https://example.org/security
    rank: 1000
    owner: FactRelationship
    domain_of:
    - Relationship
    range: string
  ontology_version:
    name: ontology_version
    from_schema: https://example.org/security
    rank: 1000
    owner: FactRelationship
    domain_of:
    - Relationship
    range: string

```
</details></div>