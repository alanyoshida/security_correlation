---
search:
  boost: 10.0
---

# Class: EnderecoRede (NetworkAddress) 


_IP ou hostname dentro de uma rede (VPC, VNet). A chave é "rede/valor", porque IPs privados se repetem entre redes. O vínculo com o recurso é sempre temporal._

__



<div data-search-exclude markdown="1">



URI: [sec:NetworkAddress](https://example.org/security#NetworkAddress)





```mermaid
 classDiagram
    class NetworkAddress
    click NetworkAddress href "../NetworkAddress/"
      Entity <|-- NetworkAddress
        click Entity href "../Entity/"
      
      NetworkAddress : cloud_provider
        
      NetworkAddress : environment
        
      NetworkAddress : id
        
      NetworkAddress : name
        
      NetworkAddress : network
        
      NetworkAddress : scope_name
        
      NetworkAddress : synthetic
        
      NetworkAddress : type
        
      NetworkAddress : value
        
      
```





## Inheritance
* [Entity](Entity.md)
    * **NetworkAddress**


## Slots

| Name | Cardinality and Range | Description | Inheritance |
| ---  | --- | --- | --- |
| [network](network.md) | 1 <br/> [String](String.md) |  | direct |
| [value](value.md) | 1 <br/> [String](String.md) |  | direct |
| [id](id.md) | 1 <br/> [String](String.md) | Canonical ID | [Entity](Entity.md) |
| [type](type.md) | 0..1 <br/> [String](String.md) |  | [Entity](Entity.md) |
| [name](name.md) | 0..1 <br/> [String](String.md) |  | [Entity](Entity.md) |
| [environment](environment.md) | 0..1 <br/> [String](String.md) |  | [Entity](Entity.md) |
| [cloud_provider](cloud_provider.md) | 0..1 <br/> [String](String.md) |  | [Entity](Entity.md) |
| [scope_name](scope_name.md) | 0..1 <br/> [String](String.md) |  | [Entity](Entity.md) |
| [synthetic](synthetic.md) | 0..1 <br/> [Boolean](Boolean.md) |  | [Entity](Entity.md) |

## Unique Keys


### network_address_key

**Unique key slots:** network, value






## Usages

| used by | used in | type | used |
| ---  | --- | --- | --- |
| [HasAddress](HasAddress.md) | [object](object.md) | range | [NetworkAddress](NetworkAddress.md) |
| [Involves](Involves.md) | [object](object.md) | any_of[range] | [NetworkAddress](NetworkAddress.md) |












## Identifier and Mapping Information



### Annotations

| property | value |
| --- | --- |
| storage | Graph |
| key_description | rede_e_valor |




### Schema Source


* from schema: https://example.org/security




## Mappings

| Mapping Type | Mapped Value |
| ---  | ---  |
| self | sec:NetworkAddress |
| native | sec:NetworkAddress |






## LinkML Source

<!-- TODO: investigate https://stackoverflow.com/questions/37606292/how-to-create-tabbed-code-blocks-in-mkdocs-or-sphinx -->

### Direct

<details>
```yaml
name: NetworkAddress
annotations:
  storage:
    tag: storage
    value: Graph
  key_description:
    tag: key_description
    value: rede_e_valor
description: 'IP ou hostname dentro de uma rede (VPC, VNet). A chave é "rede/valor",
  porque IPs privados se repetem entre redes. O vínculo com o recurso é sempre temporal.

  '
title: EnderecoRede
from_schema: https://example.org/security
is_a: Entity
attributes:
  network:
    name: network
    from_schema: https://example.org/security
    rank: 1000
    domain_of:
    - NetworkAddress
    required: true
  value:
    name: value
    from_schema: https://example.org/security
    rank: 1000
    domain_of:
    - NetworkAddress
    required: true
unique_keys:
  network_address_key:
    unique_key_name: network_address_key
    unique_key_slots:
    - network
    - value

```
</details>

### Induced

<details>
```yaml
name: NetworkAddress
annotations:
  storage:
    tag: storage
    value: Graph
  key_description:
    tag: key_description
    value: rede_e_valor
description: 'IP ou hostname dentro de uma rede (VPC, VNet). A chave é "rede/valor",
  porque IPs privados se repetem entre redes. O vínculo com o recurso é sempre temporal.

  '
title: EnderecoRede
from_schema: https://example.org/security
is_a: Entity
attributes:
  network:
    name: network
    from_schema: https://example.org/security
    rank: 1000
    owner: NetworkAddress
    domain_of:
    - NetworkAddress
    range: string
    required: true
  value:
    name: value
    from_schema: https://example.org/security
    rank: 1000
    owner: NetworkAddress
    domain_of:
    - NetworkAddress
    range: string
    required: true
  id:
    name: id
    description: Canonical ID. For cloud resources, the provider's native ID.
    from_schema: https://example.org/security
    rank: 1000
    identifier: true
    owner: NetworkAddress
    domain_of:
    - Entity
    range: string
    required: true
  type:
    name: type
    from_schema: https://example.org/security
    rank: 1000
    designates_type: true
    owner: NetworkAddress
    domain_of:
    - Entity
    - Relationship
    range: string
  name:
    name: name
    from_schema: https://example.org/security
    rank: 1000
    owner: NetworkAddress
    domain_of:
    - Entity
    range: string
  environment:
    name: environment
    from_schema: https://example.org/security
    rank: 1000
    owner: NetworkAddress
    domain_of:
    - Entity
    range: string
  cloud_provider:
    name: cloud_provider
    from_schema: https://example.org/security
    rank: 1000
    owner: NetworkAddress
    domain_of:
    - Entity
    range: string
  scope_name:
    name: scope_name
    from_schema: https://example.org/security
    rank: 1000
    owner: NetworkAddress
    domain_of:
    - Entity
    range: string
  synthetic:
    name: synthetic
    from_schema: https://example.org/security
    rank: 1000
    owner: NetworkAddress
    domain_of:
    - Entity
    range: boolean
unique_keys:
  network_address_key:
    unique_key_name: network_address_key
    unique_key_slots:
    - network
    - value

```
</details></div>