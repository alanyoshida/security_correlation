---
search:
  boost: 2.0
---


# Enum: InheritableAttribute 




_Attributes resolved in cascade: resource, scope, group, organization._



<div data-search-exclude markdown="1">

URI: [sec:InheritableAttribute](https://example.org/security#InheritableAttribute)

## Permissible Values
| Value | Meaning | Description |
| --- | --- | --- |
| dono | None |  |
| bu | None |  |
| ambiente | None |  |
| criticidade | None |  |
| classificacao_de_dados | None |  |











## Comments

* O mais específico vence.
* Cada atributo sobe a hierarquia por conta própria.
* Imagem e Repo herdam dos recursos que executam o código (nível execucao). Valores divergentes são todos mantidos.

* Nome de recurso é casado dentro do escopo (escopo + nome).
* O nível "organizacao" vale só como contato de último recurso.
* O que não resolve vai para a lista de pendências.



## Identifier and Mapping Information





### Schema Source


* from schema: https://example.org/security






## LinkML Source

<details>
```yaml
name: InheritableAttribute
description: 'Attributes resolved in cascade: resource, scope, group, organization.'
comments:
- O mais específico vence.
- Cada atributo sobe a hierarquia por conta própria.
- 'Imagem e Repo herdam dos recursos que executam o código (nível execucao). Valores
  divergentes são todos mantidos.

  '
- Nome de recurso é casado dentro do escopo (escopo + nome).
- O nível "organizacao" vale só como contato de último recurso.
- O que não resolve vai para a lista de pendências.
from_schema: https://example.org/security
rank: 1000
permissible_values:
  dono:
    text: dono
  bu:
    text: bu
  ambiente:
    text: ambiente
  criticidade:
    text: criticidade
  classificacao_de_dados:
    text: classificacao_de_dados

```
</details>

</div>