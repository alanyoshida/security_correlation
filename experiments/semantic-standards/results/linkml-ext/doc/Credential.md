---
search:
  boost: 10.0
---

# Class: Credencial (Credential) 


_Chave de acesso, chave de service account, segredo de cliente._



<div data-search-exclude markdown="1">



URI: [sec:Credential](https://example.org/security#Credential)





```mermaid
 classDiagram
    class Credential
    click Credential href "../Credential/"
      Entity <|-- Credential
        click Entity href "../Entity/"
      
      Credential : cloud_provider
        
      Credential : credential_type
        
      Credential : environment
        
      Credential : id
        
      Credential : name
        
      Credential : scope_name
        
      Credential : synthetic
        
      Credential : type
        
      
```





## Inheritance
* [Entity](Entity.md)
    * **Credential**


## Slots

| Name | Cardinality and Range | Description | Inheritance |
| ---  | --- | --- | --- |
| [credential_type](credential_type.md) | 0..1 <br/> [String](String.md) |  | direct |
| [id](id.md) | 1 <br/> [String](String.md) | Canonical ID | [Entity](Entity.md) |
| [type](type.md) | 0..1 <br/> [String](String.md) |  | [Entity](Entity.md) |
| [name](name.md) | 0..1 <br/> [String](String.md) |  | [Entity](Entity.md) |
| [environment](environment.md) | 0..1 <br/> [String](String.md) |  | [Entity](Entity.md) |
| [cloud_provider](cloud_provider.md) | 0..1 <br/> [String](String.md) |  | [Entity](Entity.md) |
| [scope_name](scope_name.md) | 0..1 <br/> [String](String.md) |  | [Entity](Entity.md) |
| [synthetic](synthetic.md) | 0..1 <br/> [Boolean](Boolean.md) |  | [Entity](Entity.md) |





## Usages

| used by | used in | type | used |
| ---  | --- | --- | --- |
| [AuthenticatesAs](AuthenticatesAs.md) | [subject](subject.md) | range | [Credential](Credential.md) |
| [Involves](Involves.md) | [object](object.md) | any_of[range] | [Credential](Credential.md) |












## Identifier and Mapping Information



### Annotations

| property | value |
| --- | --- |
| storage | Graph |
| key_description | id_da_credencial |




### Schema Source


* from schema: https://example.org/security




## Mappings

| Mapping Type | Mapped Value |
| ---  | ---  |
| self | sec:Credential |
| native | sec:Credential |






## LinkML Source

<!-- TODO: investigate https://stackoverflow.com/questions/37606292/how-to-create-tabbed-code-blocks-in-mkdocs-or-sphinx -->

### Direct

<details>
```yaml
name: Credential
annotations:
  storage:
    tag: storage
    value: Graph
  key_description:
    tag: key_description
    value: id_da_credencial
description: Chave de acesso, chave de service account, segredo de cliente.
title: Credencial
from_schema: https://example.org/security
is_a: Entity
attributes:
  credential_type:
    name: credential_type
    from_schema: https://example.org/security
    rank: 1000
    domain_of:
    - Credential

```
</details>

### Induced

<details>
```yaml
name: Credential
annotations:
  storage:
    tag: storage
    value: Graph
  key_description:
    tag: key_description
    value: id_da_credencial
description: Chave de acesso, chave de service account, segredo de cliente.
title: Credencial
from_schema: https://example.org/security
is_a: Entity
attributes:
  credential_type:
    name: credential_type
    from_schema: https://example.org/security
    rank: 1000
    owner: Credential
    domain_of:
    - Credential
    range: string
  id:
    name: id
    description: Canonical ID. For cloud resources, the provider's native ID.
    from_schema: https://example.org/security
    rank: 1000
    identifier: true
    owner: Credential
    domain_of:
    - Entity
    range: string
    required: true
  type:
    name: type
    from_schema: https://example.org/security
    rank: 1000
    designates_type: true
    owner: Credential
    domain_of:
    - Entity
    - Relationship
    range: string
  name:
    name: name
    from_schema: https://example.org/security
    rank: 1000
    owner: Credential
    domain_of:
    - Entity
    range: string
  environment:
    name: environment
    from_schema: https://example.org/security
    rank: 1000
    owner: Credential
    domain_of:
    - Entity
    range: string
  cloud_provider:
    name: cloud_provider
    from_schema: https://example.org/security
    rank: 1000
    owner: Credential
    domain_of:
    - Entity
    range: string
  scope_name:
    name: scope_name
    from_schema: https://example.org/security
    rank: 1000
    owner: Credential
    domain_of:
    - Entity
    range: string
  synthetic:
    name: synthetic
    from_schema: https://example.org/security
    rank: 1000
    owner: Credential
    domain_of:
    - Entity
    range: boolean

```
</details></div>