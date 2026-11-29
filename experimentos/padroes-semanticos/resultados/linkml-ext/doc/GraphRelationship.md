---
search:
  boost: 10.0
---

# Class: GraphRelationship 


_Stored as an edge in Neo4j._



<div data-search-exclude markdown="1">


* __NOTE__: this is an abstract class and should not be instantiated directly


URI: [sec:GraphRelationship](https://example.org/security#GraphRelationship)





```mermaid
 classDiagram
    class GraphRelationship
    click GraphRelationship href "../GraphRelationship/"
      Relationship <|-- GraphRelationship
        click Relationship href "../Relationship/"
      

      GraphRelationship <|-- AuthenticatesAs
        click AuthenticatesAs href "../AuthenticatesAs/"
      GraphRelationship <|-- CanAssume
        click CanAssume href "../CanAssume/"
      GraphRelationship <|-- Accesses
        click Accesses href "../Accesses/"
      GraphRelationship <|-- LocatedIn
        click LocatedIn href "../LocatedIn/"
      GraphRelationship <|-- ChildOf
        click ChildOf href "../ChildOf/"
      GraphRelationship <|-- BelongsTo
        click BelongsTo href "../BelongsTo/"
      GraphRelationship <|-- OwnedBy
        click OwnedBy href "../OwnedBy/"
      GraphRelationship <|-- RunsImage
        click RunsImage href "../RunsImage/"
      GraphRelationship <|-- RunsOn
        click RunsOn href "../RunsOn/"
      GraphRelationship <|-- UsesIdentity
        click UsesIdentity href "../UsesIdentity/"
      GraphRelationship <|-- BuiltFrom
        click BuiltFrom href "../BuiltFrom/"
      GraphRelationship <|-- PartOf
        click PartOf href "../PartOf/"
      GraphRelationship <|-- HasAddress
        click HasAddress href "../HasAddress/"
      

      GraphRelationship : confidence
        
      GraphRelationship : object
        
          
    
        
        
        GraphRelationship --> "1" Entity : object
        click Entity href "../Entity/"
    

        
      GraphRelationship : ontology_version
        
      GraphRelationship : origin_level
        
          
    
        
        
        GraphRelationship --> "0..1" OriginLevel : origin_level
        click OriginLevel href "../OriginLevel/"
    

        
      GraphRelationship : pod
        
      GraphRelationship : rule
        
      GraphRelationship : since
        
      GraphRelationship : source
        
      GraphRelationship : subject
        
          
    
        
        
        GraphRelationship --> "1" Entity : subject
        click Entity href "../Entity/"
    

        
      GraphRelationship : type
        
      GraphRelationship : until
        
      
```





## Inheritance
* [Relationship](Relationship.md)
    * **GraphRelationship**
        * [AuthenticatesAs](AuthenticatesAs.md)
        * [CanAssume](CanAssume.md)
        * [Accesses](Accesses.md)
        * [LocatedIn](LocatedIn.md)
        * [ChildOf](ChildOf.md)
        * [BelongsTo](BelongsTo.md)
        * [OwnedBy](OwnedBy.md)
        * [RunsImage](RunsImage.md)
        * [RunsOn](RunsOn.md)
        * [UsesIdentity](UsesIdentity.md)
        * [BuiltFrom](BuiltFrom.md)
        * [PartOf](PartOf.md)
        * [HasAddress](HasAddress.md)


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





## Usages

| used by | used in | type | used |
| ---  | --- | --- | --- |
| [Container](Container.md) | [relationships](relationships.md) | range | [GraphRelationship](GraphRelationship.md) |












## Identifier and Mapping Information





### Schema Source


* from schema: https://example.org/security




## Mappings

| Mapping Type | Mapped Value |
| ---  | ---  |
| self | sec:GraphRelationship |
| native | sec:GraphRelationship |






## LinkML Source

<!-- TODO: investigate https://stackoverflow.com/questions/37606292/how-to-create-tabbed-code-blocks-in-mkdocs-or-sphinx -->

### Direct

<details>
```yaml
name: GraphRelationship
description: Stored as an edge in Neo4j.
from_schema: https://example.org/security
is_a: Relationship
abstract: true

```
</details>

### Induced

<details>
```yaml
name: GraphRelationship
description: Stored as an edge in Neo4j.
from_schema: https://example.org/security
is_a: Relationship
abstract: true
attributes:
  type:
    name: type
    from_schema: https://example.org/security
    rank: 1000
    designates_type: true
    owner: GraphRelationship
    domain_of:
    - Entity
    - Relationship
    range: string
  subject:
    name: subject
    from_schema: https://example.org/security
    rank: 1000
    owner: GraphRelationship
    domain_of:
    - Relationship
    relational_role: SUBJECT
    range: Entity
    required: true
  object:
    name: object
    from_schema: https://example.org/security
    rank: 1000
    owner: GraphRelationship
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
    owner: GraphRelationship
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
    owner: GraphRelationship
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
    owner: GraphRelationship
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
    owner: GraphRelationship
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
    owner: GraphRelationship
    domain_of:
    - Relationship
    range: OriginLevel
  pod:
    name: pod
    from_schema: https://example.org/security
    rank: 1000
    owner: GraphRelationship
    domain_of:
    - Relationship
    range: string
  rule:
    name: rule
    from_schema: https://example.org/security
    rank: 1000
    owner: GraphRelationship
    domain_of:
    - Relationship
    range: string
  ontology_version:
    name: ontology_version
    from_schema: https://example.org/security
    rank: 1000
    owner: GraphRelationship
    domain_of:
    - Relationship
    range: string

```
</details></div>