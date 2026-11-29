# Diferenças do LinkML e do STIX

## LinkML

A COGL usa as palavras do [LinkML](https://linkml.io) onde o conceito é o mesmo: `is_a`, `abstract`, `mixin`, `mixins`, `attributes`, `range`, `required`, `multivalued`, `minimum_value`, `maximum_value`, `enums`, `permissible_values`, `rules`, `preconditions`, `postconditions`, `slot_conditions`, `equals_string`, `equals_number`, `unique_keys`, `description` e `version`. A referência marca cada palavra com a origem (LinkML ou COGL).

Mesmo assim, a COGL não é LinkML: as ferramentas do LinkML não leem estes arquivos. A escolha, depois de comparar YAML próprio, LinkML e OWL/SHACL, está registrada em `experiments/semantic-standards/RELATORIO.pdf` e em `openspec/changes/ontology-language/design.md`. O que muda:

| Na COGL | No LinkML |
|---|---|
| `types` | `classes` |
| A relação é um elemento próprio, em `relationships`, com `name`, `from`, `to` e `description` | Uma relação é um slot com `range` de classe, ou uma classe de associação |
| `storage`, `key`, `index`, `transitive`, `required_from`, `single_source`, `edge_properties` e as outras palavras próprias | Não há equivalente direto |

### Onde a linguagem se afasta do LinkML

1. **[`unique_keys`](reference/ontology.md#unique_keys) é um mapa de nome para lista de propriedades** (`{image_digest: [digest]}`). No LinkML, cada chave é um objeto com `unique_key_slots`.
2. **As [regras](reference/ontology.md#rules) aceitam só seis condições:** `equals_string`, `equals_number`, `required`, `minimum_value`, `maximum_value` e `range`, sempre sobre propriedades do próprio nó ou da própria aresta. Comparar duas propriedades, olhar vizinhos ou contar fica com as restrições nomeadas (`unique_keys`, `required_from`, `single_source`) ou com as checagens fixas do verificador. Uma regra que não couber vira palavra nova da linguagem, com versão, documentação e teste; não há expressão livre nem código dentro do YAML.
3. **Um [mixin](reference/ontology.md#mixins) pode ser lado de relação.** `from: [Ownable]` aceita todo tipo que aplica o mixin `Ownable`.

## STIX 2.1

As propriedades de toda aresta seguem a ontologia do projeto, declaradas em [`edge_properties`](reference/ontology.md#edge_properties). Para quem conhece o objeto de relação do STIX 2.1, a correspondência é:

| Na COGL (ontologia do projeto) | STIX 2.1 (objeto de relação) |
|---|---|
| `source` | `created_by_ref` |
| `since` | `start_time` |
| `until` | `stop_time` |
| `confidence` (de 0 a 1) | `confidence` (de 0 a 100) |

O nome da relação (`name`, em MAIÚSCULAS_COM_SUBLINHADO) faz o papel do `relationship_type` do STIX, que é escrito em minúsculas com hífen. A COGL não tem objetos de domínio do STIX (`indicator`, `malware`...): os tipos são os da ontologia de cada projeto.
