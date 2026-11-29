# Estender a ontologia

Toda mudança na ontologia é feita no YAML de `ontology/ontology.yaml`. Nenhum dos passos abaixo pede código: o leitor, a validação, a carga e o verificador do grafo leem as declarações. Os exemplos são uma sequência, cada um contando com os anteriores, e cada trecho mostra só o que se acrescenta, no lugar certo do arquivo.

Depois de cada passo, confira a pasta:

```console
$ .venv/bin/cogl validate ontology --lint
```

e, se os dados já estão carregados, veja o efeito da mudança no grafo antes de aprová-la com o guia [Conferir e comparar um grafo](verify-graph.md).

## Um tipo

Acrescente em `types`, com o pai em [`is_a`](../reference/ontology.md#is_a). O tipo novo herda armazenamento, chave, índice e propriedades do pai, e passa a ser aceito em toda relação que aceita o pai.

<!-- check: ontology -->
```yaml
types:
  Laptop: {is_a: Compute, description: Company laptop managed by MDM.}
```

`Laptop` mora no grafo com a chave `provider_id`, tem `name` obrigatório e pode ser origem de `USES_IDENTITY` e de `RUNS_IMAGE`, que aceitam `Compute`. Não repita `storage`, `key` ou `index` num subtipo: é erro (`comes from the root type; remove it here`).

Um tipo raiz novo, sem `is_a`, precisa de [`storage`](../reference/ontology.md#storage) e [`key`](../reference/ontology.md#key), e de [`index`](../reference/ontology.md#index) se morar em `facts`.

## Uma relação

Acrescente em `relationships`, com os tipos aceitos em cada ponta. Fora do fluxo de propostas, escreva acima do marcador `# --- Approved by proposal ---`, que é onde a descoberta acrescenta as relações aprovadas; `--lint` avisa sobre uma relação abaixo do marcador sem `proposal`.

<!-- check: ontology -->
```yaml
relationships:
  - name: MANAGED_BY
    from: [Laptop]
    to: [Owner]
    description: Who is responsible for the device.
```

Se a relação liga um tipo de fatos (um achado, um incidente) a uma entidade, ela não vira aresta: declare `storage: facts`, e o ID do alvo fica dentro do documento do fato.

## Uma lista de valores

Declare a lista em `enums` e use o nome dela em [`range`](../reference/ontology.md#range). Um valor fora da lista passa a ser defeito D16 no verificador do grafo.

<!-- check: ontology -->
```yaml
enums:
  Criticality:
    description: How much the business depends on a resource.
    permissible_values: {high: {}, medium: {}, low: {}}
types:
  Resource:
    attributes:
      criticality: {range: Criticality}
```

A lista vale para todos os descendentes de `Resource`, inclusive `Laptop`. Uma lista declarada e nunca usada em `range` gera um aviso no `--lint`.

## Um mixin

Um mixin dá propriedades a tipos de ramos diferentes da hierarquia. Declare-o como tipo com [`mixin: true`](../reference/ontology.md#mixin), sem `storage` nem `key`, e aplique-o com [`mixins`](../reference/ontology.md#mixins):

<!-- check: ontology -->
```yaml
types:
  Patchable:
    mixin: true
    description: Something with an operating system that receives patches.
    attributes:
      os_version: {}
      last_patched: {range: datetime}
  VirtualMachine: {mixins: [Patchable]}
  Laptop: {mixins: [Patchable]}
```

`VirtualMachine` e `Laptop` ganham `os_version` e `last_patched`. O mixin também pode ser lado de uma relação: `from: [Patchable]` aceitaria os dois, e qualquer tipo que aplicar o mixin depois.

## Uma regra

Acrescente em [`rules`](../reference/ontology.md#rules) do tipo, da relação ou de `edge_properties`. A regra passa a ser conferida pelo verificador (defeito D13) sem código novo, e a `description` é a mensagem que aparece quando ela é quebrada.

<!-- check: ontology -->
```yaml
types:
  Resource:
    rules:
      - description: A production resource must say how critical it is.
        preconditions: {slot_conditions: {environment: {equals_string: production}}}
        postconditions: {slot_conditions: {criticality: {required: true}}}
```

As propriedades citadas na regra têm de existir no tipo (com as herdadas e as dos mixins) ou, numa relação, na própria relação e em `edge_properties`. As condições aceitas estão em [Conceitos](../concepts.md#regras).

## Uma restrição de relação

[`required_from`](../reference/ontology.md#required_from) exige que todo nó desses tipos tenha uma aresta vigente da relação (defeito D17); [`single_source`](../reference/ontology.md#single_source) proíbe que um alvo tenha duas origens ao mesmo tempo (defeito D18). Para exigir que todo laptop tenha um responsável, acrescente `required_from` à relação `MANAGED_BY` do passo anterior; para dizer que uma pessoa usa um laptop por vez, declare a relação nova com `single_source`:

<!-- check: ontology -->
```yaml
relationships:
  - name: MANAGED_BY
    required_from: [Laptop]
  - name: ASSIGNED_TO
    from: [Laptop]
    to: [HumanIdentity]
    single_source: true
    description: Person the laptop is lent to. A person holds one laptop at a time.
```

Os tipos de `required_from` têm de ser aceitos em `from`, e as duas restrições valem só para relações do grafo (não para `storage: facts`).

## Antes de aprovar

Uma restrição ou regra nova pode acusar defeitos em dados que já estavam no grafo. Antes de levar a mudança adiante, compare a ontologia atual com a nova sobre o grafo exportado, como no guia [Conferir e comparar um grafo](verify-graph.md#comparar-versoes).
