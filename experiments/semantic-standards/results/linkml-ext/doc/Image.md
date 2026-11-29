---
search:
  boost: 10.0
---

# Class: Imagem (Image) 


_Imagem de container. A chave é o digest, nunca a tag._



<div data-search-exclude markdown="1">



URI: [sec:Image](https://example.org/security#Image)





```mermaid
 classDiagram
    class Image
    click Image href "../Image/"
      Entity <|-- Image
        click Entity href "../Entity/"
      
      Image : cloud_provider
        
      Image : digest
        
      Image : environment
        
      Image : id
        
      Image : name
        
      Image : scope_name
        
      Image : synthetic
        
      Image : tag
        
      Image : type
        
      
```





## Inheritance
* [Entity](Entity.md)
    * **Image**


## Slots

| Name | Cardinality and Range | Description | Inheritance |
| ---  | --- | --- | --- |
| [digest](digest.md) | 1 <br/> [String](String.md) |  | direct |
| [tag](tag.md) | 0..1 <br/> [String](String.md) |  | direct |
| [id](id.md) | 1 <br/> [String](String.md) | Canonical ID | [Entity](Entity.md) |
| [type](type.md) | 0..1 <br/> [String](String.md) |  | [Entity](Entity.md) |
| [name](name.md) | 0..1 <br/> [String](String.md) |  | [Entity](Entity.md) |
| [environment](environment.md) | 0..1 <br/> [String](String.md) |  | [Entity](Entity.md) |
| [cloud_provider](cloud_provider.md) | 0..1 <br/> [String](String.md) |  | [Entity](Entity.md) |
| [scope_name](scope_name.md) | 0..1 <br/> [String](String.md) |  | [Entity](Entity.md) |
| [synthetic](synthetic.md) | 0..1 <br/> [Boolean](Boolean.md) |  | [Entity](Entity.md) |

## Unique Keys


### image_key

**Unique key slots:** digest






## Usages

| used by | used in | type | used |
| ---  | --- | --- | --- |
| [BelongsTo](BelongsTo.md) | [subject](subject.md) | any_of[range] | [Image](Image.md) |
| [OwnedBy](OwnedBy.md) | [subject](subject.md) | any_of[range] | [Image](Image.md) |
| [RunsImage](RunsImage.md) | [object](object.md) | range | [Image](Image.md) |
| [BuiltFrom](BuiltFrom.md) | [subject](subject.md) | range | [Image](Image.md) |
| [Affects](Affects.md) | [object](object.md) | any_of[range] | [Image](Image.md) |












## Identifier and Mapping Information



### Annotations

| property | value |
| --- | --- |
| storage | Graph |
| key_description | digest |




### Schema Source


* from schema: https://example.org/security




## Mappings

| Mapping Type | Mapped Value |
| ---  | ---  |
| self | sec:Image |
| native | sec:Image |






## LinkML Source

<!-- TODO: investigate https://stackoverflow.com/questions/37606292/how-to-create-tabbed-code-blocks-in-mkdocs-or-sphinx -->

### Direct

<details>
```yaml
name: Image
annotations:
  storage:
    tag: storage
    value: Graph
  key_description:
    tag: key_description
    value: digest
description: Imagem de container. A chave é o digest, nunca a tag.
title: Imagem
from_schema: https://example.org/security
is_a: Entity
attributes:
  digest:
    name: digest
    from_schema: https://example.org/security
    rank: 1000
    domain_of:
    - Image
    required: true
  tag:
    name: tag
    from_schema: https://example.org/security
    rank: 1000
    domain_of:
    - Image
unique_keys:
  image_key:
    unique_key_name: image_key
    unique_key_slots:
    - digest

```
</details>

### Induced

<details>
```yaml
name: Image
annotations:
  storage:
    tag: storage
    value: Graph
  key_description:
    tag: key_description
    value: digest
description: Imagem de container. A chave é o digest, nunca a tag.
title: Imagem
from_schema: https://example.org/security
is_a: Entity
attributes:
  digest:
    name: digest
    from_schema: https://example.org/security
    rank: 1000
    owner: Image
    domain_of:
    - Image
    range: string
    required: true
  tag:
    name: tag
    from_schema: https://example.org/security
    rank: 1000
    owner: Image
    domain_of:
    - Image
    range: string
  id:
    name: id
    description: Canonical ID. For cloud resources, the provider's native ID.
    from_schema: https://example.org/security
    rank: 1000
    identifier: true
    owner: Image
    domain_of:
    - Entity
    range: string
    required: true
  type:
    name: type
    from_schema: https://example.org/security
    rank: 1000
    designates_type: true
    owner: Image
    domain_of:
    - Entity
    - Relationship
    range: string
  name:
    name: name
    from_schema: https://example.org/security
    rank: 1000
    owner: Image
    domain_of:
    - Entity
    range: string
  environment:
    name: environment
    from_schema: https://example.org/security
    rank: 1000
    owner: Image
    domain_of:
    - Entity
    range: string
  cloud_provider:
    name: cloud_provider
    from_schema: https://example.org/security
    rank: 1000
    owner: Image
    domain_of:
    - Entity
    range: string
  scope_name:
    name: scope_name
    from_schema: https://example.org/security
    rank: 1000
    owner: Image
    domain_of:
    - Entity
    range: string
  synthetic:
    name: synthetic
    from_schema: https://example.org/security
    rank: 1000
    owner: Image
    domain_of:
    - Entity
    range: boolean
unique_keys:
  image_key:
    unique_key_name: image_key
    unique_key_slots:
    - digest

```
</details></div>