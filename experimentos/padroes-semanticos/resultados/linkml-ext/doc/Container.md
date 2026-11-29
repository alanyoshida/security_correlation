---
search:
  boost: 10.0
---

# Class: Container 


_One export of the graph._



<div data-search-exclude markdown="1">



URI: [sec:Container](https://example.org/security#Container)





```mermaid
 classDiagram
    class Container
    click Container href "../Container/"
      Container : nodes
        
          
    
        
        
        Container --> "*" Entity : nodes
        click Entity href "../Entity/"
    

        
      Container : relationships
        
          
    
        
        
        Container --> "*" GraphRelationship : relationships
        click GraphRelationship href "../GraphRelationship/"
    

        
      
```




<!-- no inheritance hierarchy -->

## Class Properties

| Property | Value |
| --- | --- |
| Tree Root | Yes |


## Slots

| Name | Cardinality and Range | Description | Inheritance |
| ---  | --- | --- | --- |
| [nodes](nodes.md) | * <br/> [Entity](Entity.md) |  | direct |
| [relationships](relationships.md) | * <br/> [GraphRelationship](GraphRelationship.md) |  | direct |















## Identifier and Mapping Information





### Schema Source


* from schema: https://example.org/security




## Mappings

| Mapping Type | Mapped Value |
| ---  | ---  |
| self | sec:Container |
| native | sec:Container |






## LinkML Source

<!-- TODO: investigate https://stackoverflow.com/questions/37606292/how-to-create-tabbed-code-blocks-in-mkdocs-or-sphinx -->

### Direct

<details>
```yaml
name: Container
description: One export of the graph.
from_schema: https://example.org/security
attributes:
  nodes:
    name: nodes
    from_schema: https://example.org/security
    rank: 1000
    domain_of:
    - Container
    range: Entity
    multivalued: true
    inlined_as_list: true
  relationships:
    name: relationships
    from_schema: https://example.org/security
    rank: 1000
    domain_of:
    - Container
    range: GraphRelationship
    multivalued: true
    inlined_as_list: true
tree_root: true

```
</details>

### Induced

<details>
```yaml
name: Container
description: One export of the graph.
from_schema: https://example.org/security
attributes:
  nodes:
    name: nodes
    from_schema: https://example.org/security
    rank: 1000
    owner: Container
    domain_of:
    - Container
    range: Entity
    multivalued: true
    inlined: true
    inlined_as_list: true
  relationships:
    name: relationships
    from_schema: https://example.org/security
    rank: 1000
    owner: Container
    domain_of:
    - Container
    range: GraphRelationship
    multivalued: true
    inlined: true
    inlined_as_list: true
tree_root: true

```
</details></div>