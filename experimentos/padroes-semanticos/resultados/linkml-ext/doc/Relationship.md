---
search:
  boost: 10.0
---

# Class: Relationship 


_A link between two entities. Nothing is deleted: what stops being true gets an end date._



<div data-search-exclude markdown="1">


* __NOTE__: this is an abstract class and should not be instantiated directly


URI: [sec:Relationship](https://example.org/security#Relationship)





```mermaid
 classDiagram
    class Relationship
    click Relationship href "../Relationship/"
      Relationship <|-- GraphRelationship
        click GraphRelationship href "../GraphRelationship/"
      Relationship <|-- FactRelationship
        click FactRelationship href "../FactRelationship/"
      
      Relationship : confidence
        
      Relationship : object
        
          
    
        
        
        Relationship --> "1" Entity : object
        click Entity href "../Entity/"
    

        
      Relationship : ontology_version
        
      Relationship : origin_level
        
          
    
        
        
        Relationship --> "0..1" OriginLevel : origin_level
        click OriginLevel href "../OriginLevel/"
    

        
      Relationship : pod
        
      Relationship : rule
        
      Relationship : since
        
      Relationship : source
        
      Relationship : subject
        
          
    
        
        
        Relationship --> "1" Entity : subject
        click Entity href "../Entity/"
    

        
      Relationship : type
        
      Relationship : until
        
      
```





## Inheritance
* **Relationship**
    * [GraphRelationship](GraphRelationship.md)
    * [FactRelationship](FactRelationship.md)


## Class Properties

| Property | Value |
| --- | --- |
| Represents Relationship | Yes |


## Slots

| Name | Cardinality and Range | Description | Inheritance |
| ---  | --- | --- | --- |
| [type](type.md) | 0..1 <br/> [String](String.md) |  | direct |
| [subject](subject.md) | 1 <br/> [Entity](Entity.md) |  | direct |
| [object](object.md) | 1 <br/> [Entity](Entity.md) |  | direct |
| [source](source.md) | 1 <br/> [String](String.md) | Sistema de origem (cartography, planilha, tenable_cs, inferido, humano) | direct |
| [since](since.md) | 1 <br/> [Datetime](Datetime.md) | Início da validade | direct |
| [until](until.md) | 0..1 <br/> [Datetime](Datetime.md) | Fim da validade | direct |
| [confidence](confidence.md) | 0..1 <br/> [Float](Float.md) | De 0 a 1 | direct |
| [origin_level](origin_level.md) | 0..1 <br/> [OriginLevel](OriginLevel.md) |  | direct |
| [pod](pod.md) | 0..1 <br/> [String](String.md) |  | direct |
| [rule](rule.md) | 0..1 <br/> [String](String.md) |  | direct |
| [ontology_version](ontology_version.md) | 0..1 <br/> [String](String.md) |  | direct |







## Rules


### 

| Rule Applied | Preconditions | Postconditions | Elseconditions |
|--------------|---------------|----------------|----------------|
| slot_conditions |```{'source': {'equals_string': 'inferido'}}``` |```{'confidence': {'required': True}}``` | |












## Identifier and Mapping Information





### Schema Source


* from schema: https://example.org/security




## Mappings

| Mapping Type | Mapped Value |
| ---  | ---  |
| self | sec:Relationship |
| native | sec:Relationship |






## LinkML Source

<!-- TODO: investigate https://stackoverflow.com/questions/37606292/how-to-create-tabbed-code-blocks-in-mkdocs-or-sphinx -->

### Direct

<details>
```yaml
name: Relationship
description: 'A link between two entities. Nothing is deleted: what stops being true
  gets an end date.'
from_schema: https://example.org/security
abstract: true
slots:
- type
- subject
- object
- source
- since
- until
- confidence
- origin_level
- pod
- rule
- ontology_version
rules:
- preconditions:
    slot_conditions:
      source:
        name: source
        equals_string: inferido
  postconditions:
    slot_conditions:
      confidence:
        name: confidence
        required: true
  description: An inferred relationship must say how confident it is.
represents_relationship: true

```
</details>

### Induced

<details>
```yaml
name: Relationship
description: 'A link between two entities. Nothing is deleted: what stops being true
  gets an end date.'
from_schema: https://example.org/security
abstract: true
attributes:
  type:
    name: type
    from_schema: https://example.org/security
    rank: 1000
    designates_type: true
    owner: Relationship
    domain_of:
    - Entity
    - Relationship
    range: string
  subject:
    name: subject
    from_schema: https://example.org/security
    rank: 1000
    owner: Relationship
    domain_of:
    - Relationship
    relational_role: SUBJECT
    range: Entity
    required: true
  object:
    name: object
    from_schema: https://example.org/security
    rank: 1000
    owner: Relationship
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
    owner: Relationship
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
    owner: Relationship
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
    owner: Relationship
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
    owner: Relationship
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
    owner: Relationship
    domain_of:
    - Relationship
    range: OriginLevel
  pod:
    name: pod
    from_schema: https://example.org/security
    rank: 1000
    owner: Relationship
    domain_of:
    - Relationship
    range: string
  rule:
    name: rule
    from_schema: https://example.org/security
    rank: 1000
    owner: Relationship
    domain_of:
    - Relationship
    range: string
  ontology_version:
    name: ontology_version
    from_schema: https://example.org/security
    rank: 1000
    owner: Relationship
    domain_of:
    - Relationship
    range: string
rules:
- preconditions:
    slot_conditions:
      source:
        name: source
        equals_string: inferido
  postconditions:
    slot_conditions:
      confidence:
        name: confidence
        required: true
  description: An inferred relationship must say how confident it is.
represents_relationship: true

```
</details></div>