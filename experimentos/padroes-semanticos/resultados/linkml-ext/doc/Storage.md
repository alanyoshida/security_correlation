---
search:
  boost: 2.0
---


# Enum: Storage 



<div data-search-exclude markdown="1">

URI: [sec:Storage](https://example.org/security#Storage)

## Permissible Values
| Value | Meaning | Description | Additional Info |
| --- | --- | --- | --- |
| Graph | None | Neo4j | Title: grafo<br>|
| Facts | None | Elastic | Title: fatos<br>|
| Events | None | Google SecOps | Title: eventos<br>|













## Identifier and Mapping Information





### Schema Source


* from schema: https://example.org/security






## LinkML Source

<details>
```yaml
name: Storage
from_schema: https://example.org/security
rank: 1000
permissible_values:
  Graph:
    text: Graph
    description: Neo4j. Topologia, ou seja, entidades e as relações entre elas.
    title: grafo
  Facts:
    text: Facts
    description: Elastic. Documentos volumosos, ligados ao grafo pelo ID canônico.
    title: fatos
  Events:
    text: Events
    description: Google SecOps. Consultado ao vivo, nunca copiado.
    title: eventos

```
</details>

</div>