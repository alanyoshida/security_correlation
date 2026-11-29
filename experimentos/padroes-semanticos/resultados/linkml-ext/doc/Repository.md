---
search:
  boost: 10.0
---

# Class: Repo (Repository) 

<div data-search-exclude markdown="1">



URI: [sec:Repository](https://example.org/security#Repository)





```mermaid
 classDiagram
    class Repository
    click Repository href "../Repository/"
      Entity <|-- Repository
        click Entity href "../Entity/"
      
      Repository : cloud_provider
        
      Repository : environment
        
      Repository : id
        
      Repository : name
        
      Repository : scope_name
        
      Repository : synthetic
        
      Repository : type
        
      Repository : url
        
      
```





## Inheritance
* [Entity](Entity.md)
    * **Repository**


## Slots

| Name | Cardinality and Range | Description | Inheritance |
| ---  | --- | --- | --- |
| [url](url.md) | 1 <br/> [String](String.md) |  | direct |
| [id](id.md) | 1 <br/> [String](String.md) | Canonical ID | [Entity](Entity.md) |
| [type](type.md) | 0..1 <br/> [String](String.md) |  | [Entity](Entity.md) |
| [name](name.md) | 0..1 <br/> [String](String.md) |  | [Entity](Entity.md) |
| [environment](environment.md) | 0..1 <br/> [String](String.md) |  | [Entity](Entity.md) |
| [cloud_provider](cloud_provider.md) | 0..1 <br/> [String](String.md) |  | [Entity](Entity.md) |
| [scope_name](scope_name.md) | 0..1 <br/> [String](String.md) |  | [Entity](Entity.md) |
| [synthetic](synthetic.md) | 0..1 <br/> [Boolean](Boolean.md) |  | [Entity](Entity.md) |

## Unique Keys


### repository_key

**Unique key slots:** url






## Usages

| used by | used in | type | used |
| ---  | --- | --- | --- |
| [BelongsTo](BelongsTo.md) | [subject](subject.md) | any_of[range] | [Repository](Repository.md) |
| [OwnedBy](OwnedBy.md) | [subject](subject.md) | any_of[range] | [Repository](Repository.md) |
| [BuiltFrom](BuiltFrom.md) | [object](object.md) | range | [Repository](Repository.md) |
| [PartOf](PartOf.md) | [subject](subject.md) | any_of[range] | [Repository](Repository.md) |
| [Affects](Affects.md) | [object](object.md) | any_of[range] | [Repository](Repository.md) |












## Identifier and Mapping Information



### Annotations

| property | value |
| --- | --- |
| storage | Graph |
| key_description | url_canonica |




### Schema Source


* from schema: https://example.org/security




## Mappings

| Mapping Type | Mapped Value |
| ---  | ---  |
| self | sec:Repository |
| native | sec:Repository |






## LinkML Source

<!-- TODO: investigate https://stackoverflow.com/questions/37606292/how-to-create-tabbed-code-blocks-in-mkdocs-or-sphinx -->

### Direct

<details>
```yaml
name: Repository
annotations:
  storage:
    tag: storage
    value: Graph
  key_description:
    tag: key_description
    value: url_canonica
title: Repo
from_schema: https://example.org/security
is_a: Entity
attributes:
  url:
    name: url
    from_schema: https://example.org/security
    rank: 1000
    domain_of:
    - Repository
    required: true
unique_keys:
  repository_key:
    unique_key_name: repository_key
    unique_key_slots:
    - url

```
</details>

### Induced

<details>
```yaml
name: Repository
annotations:
  storage:
    tag: storage
    value: Graph
  key_description:
    tag: key_description
    value: url_canonica
title: Repo
from_schema: https://example.org/security
is_a: Entity
attributes:
  url:
    name: url
    from_schema: https://example.org/security
    rank: 1000
    owner: Repository
    domain_of:
    - Repository
    range: string
    required: true
  id:
    name: id
    description: Canonical ID. For cloud resources, the provider's native ID.
    from_schema: https://example.org/security
    rank: 1000
    identifier: true
    owner: Repository
    domain_of:
    - Entity
    range: string
    required: true
  type:
    name: type
    from_schema: https://example.org/security
    rank: 1000
    designates_type: true
    owner: Repository
    domain_of:
    - Entity
    - Relationship
    range: string
  name:
    name: name
    from_schema: https://example.org/security
    rank: 1000
    owner: Repository
    domain_of:
    - Entity
    range: string
  environment:
    name: environment
    from_schema: https://example.org/security
    rank: 1000
    owner: Repository
    domain_of:
    - Entity
    range: string
  cloud_provider:
    name: cloud_provider
    from_schema: https://example.org/security
    rank: 1000
    owner: Repository
    domain_of:
    - Entity
    range: string
  scope_name:
    name: scope_name
    from_schema: https://example.org/security
    rank: 1000
    owner: Repository
    domain_of:
    - Entity
    range: string
  synthetic:
    name: synthetic
    from_schema: https://example.org/security
    rank: 1000
    owner: Repository
    domain_of:
    - Entity
    range: boolean
unique_keys:
  repository_key:
    unique_key_name: repository_key
    unique_key_slots:
    - url

```
</details></div>