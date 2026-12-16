# Escrever um adaptador

Um adaptador de fonte diz, sem código, como os documentos brutos de uma fonte entram no grafo de contexto:

- quais campos trazem o ID de quais entidades, e como comparar o valor bruto com as entidades que já estão no grafo;
- qual fato cada documento vira (um achado, por exemplo), e de qual entidade ele trata;
- quais pares de entidades do mesmo documento viram arestas.

O arquivo mora em `ontology/adapters/<fonte>.yaml`, e o nome do arquivo é o nome da fonte. A carga do projeto grava os documentos brutos da fonte no índice `raw-<fonte>` e aplica o adaptador a eles. Todas as palavras estão na [referência do adaptador](../reference/adapter.md).

## Um adaptador completo

Uma fonte fictícia, o operador do Trivy, relata vulnerabilidades de imagens rodando nos clusters. Cada documento traz o workload, o digest da imagem e a vulnerabilidade. O adaptador `ontology/adapters/trivy_operator.yaml`:

<!-- check: adapter -->
```yaml
source: trivy_operator
index: raw-trivy_operator
description: Image vulnerabilities reported by the Trivy operator in the clusters.
entities:
  workload:
    field: resource.workload_id
    type: Workload
    normalization: {value: identity, key: id}
    proposal: null
  image:
    field: artifact.digest
    type: Image
    normalization: {value: strip_digest_prefix, key: id}
    proposal: null
fact:
  type: InfraVulnerability
  id: report.uid
  target: [image, workload]
  fields:
    '@timestamp': '@timestamp'
    title: vulnerability.title
    vulnerability.severity: vulnerability.severity
    vulnerability.id: vulnerability.id
    context.state: {field: status, values: {open: open, resolved: fixed}}
  fixed:
    context.scanner: trivy
relationships:
  - id: workload_runs_image
    from: workload
    relationship: RUNS_IMAGE
    to: image
    since: report.created_at
    proposal: null
```

Parte por parte:

**[`source`](../reference/adapter.md#source), [`index`](../reference/adapter.md#index) e [`description`](../reference/adapter.md#description).** O nome da fonte, o índice com os documentos brutos e o que a fonte é.

**[`entities`](../reference/adapter.md#entities).** Cada entidade tem um nome local (`workload`, `image`), usado no resto do arquivo. [`field`](../reference/adapter.md#field) é o campo bruto, com pontos para aninhamento; [`type`](../reference/adapter.md#type) é o tipo da ontologia, que tem de morar no grafo. Um subtipo é aceito: o valor só casa com entidades daquele tipo ou de seus descendentes.

**[`normalization`](../reference/adapter.md#normalization).** O valor bruto e as entidades viram chaves comparáveis, e há casamento quando `value(campo) == key(entidade)`. As duas listas são fechadas:

| [`value`](../reference/adapter.md#value) | Transforma o valor bruto |
|---|---|
| `identity` | nada muda |
| `lowercase` | em minúsculas |
| `repo_url` | `org/repo`, `git@host:org/repo.git` ou `https://host/org/repo.git` viram `https://host/org/repo` |
| `strip_digest_prefix` | `registry/image@sha256:abc...` vira `sha256:abc...` |

| [`key`](../reference/adapter.md#key) | Chave tirada de cada entidade do grafo |
|---|---|
| `id` | o ID canônico |
| `lowercase_id` | o ID em minúsculas |
| `last_segment` | o último segmento do ID (o ID da instância, no fim de um ARN) |
| `name` | a propriedade `name` |

Um valor que casa com nenhuma entidade, ou com mais de uma, não resolve e vai para a lista de pendências da carga (`data/synthetic/pending.json` no projeto), agrupado por campo e motivo.

**[`scope`](../reference/adapter.md#scope).** Opcional, para quando o valor só é único dentro de uma conta ou de um projeto (o nome de uma VM no GCP, por exemplo). Ele traz o campo do documento com a conta ou o projeto e a normalização dele, como `scope: {field: cloud.account.id, value: identity, key: last_segment}`.
- **Com o campo no documento:** só contam os candidatos localizados (`LOCATED_IN`) num escopo cuja chave casa com o valor. Um candidato único fora desse escopo também não vale, e fica pendente com o motivo `out_of_scope`, em vez de virar um alvo errado.
- **Sem o campo no documento:** nada muda.
- **Validação:** o validador recusa uma normalização ou chave fora das listas acima, e um `scope` num tipo que não pode estar `LOCATED_IN` um escopo.

**[`address`](../reference/adapter.md#address).** Serve quando o valor do campo é um IP. Um IP só identifica um recurso numa rede e num instante, e por isso não cabe numa normalização. A entidade declara `address` no lugar de `normalization`, nunca os dois. O bloco traz dois campos do documento: [`network`](../reference/adapter.md#network), com a rede, e [`at`](../reference/adapter.md#at), com o instante.

```text
entities:
  source:
    field: src_ip
    type: Resource
    address: {network: network, at: start}
  destination:
    field: dst_ip
    type: Resource
    address: {network: network, at: start, external: ExternalEndpoint}
```

- **Resolução:** a entidade é o recurso que tinha o endereço `<rede>/<ip>` no instante do documento, pela aresta `HAS_ADDRESS` em vigor (`since` até o instante e `until` vazio ou depois). Um IP reatribuído nunca herda os documentos do dono anterior.
- **Sem dono no instante:** fica pendente com o motivo `no_holder`, quando o endereço é conhecido no grafo ou é interno, e com `unmatched` nos outros casos. São internos os endereços privados, de loopback, de link local e de NAT de operadora; os blocos de documentação, como `203.0.113.0/24`, não são.
- **[`external`](../reference/adapter.md#external), opcional:** um IP de fora, que nenhum recurso conhecido tem, vira um nó desse tipo, com o ID `external:<ip>`. O nó fica no grafo só enquanto alguma aresta chega a ele.
- **Validação:** o tipo da entidade precisa ser origem de `HAS_ADDRESS`, o tipo de `external` precisa ficar no grafo, e `address` não aceita `scope`, porque a rede já separa os donos.

Uma fonte de fluxos de rede usa os dois lados assim (o adaptador `vpc_flow`). Um log de firewall ou de balanceador com IP de origem faria o mesmo, só com outros nomes de campo.

**[`fixed`](../reference/adapter.md#fixed) e [`create`](../reference/adapter.md#create).** Duas formas para nós que não estão no inventário. Cada entidade declara exatamente uma das quatro formas: `normalization`, `address`, `fixed` ou `create`.

- **`fixed`:** a entidade é sempre o mesmo nó, em todo documento, e não tem `field`. O tipo precisa ter a chave fixa (`key: fixed_id`), como `Internet`. A carga cria o nó se ele não existe, e ele não pertence a nenhuma fonte.
- **`create`:** a entidade é um nó que só a fonte conhece, como um load balancer. O ID é o valor do campo, e [`attributes`](../reference/adapter.md#attributes) lê cada atributo de um campo bruto ou de um campo com mapa de valores. O nó leva a fonte em `source`.
  - Um atributo obrigatório que falte, ou um valor fora do mapa, deixa a entidade pendente com o motivo `missing_attribute`.
  - Se o grafo já tem um nó com esse ID, a entidade resolve para ele, e nada é sobrescrito.
  - Ao reprocessar a fonte, os nós dela que nenhum documento trouxe são apagados, com as arestas.
- **Validação:** `fixed` só num tipo com chave fixa; os atributos de `create` precisam existir no tipo, e os obrigatórios precisam estar declarados.

A exposição à internet usa as duas formas assim (o adaptador `cloud_exposure`):

```text
entities:
  internet:
    type: Internet
    fixed: internet
  entry_point:
    field: load_balancer.arn
    type: EntryPoint
    create:
      attributes:
        name: load_balancer.name
        kind: {field: load_balancer.type, values: {application: load_balancer}}
```

**[`fact`](../reference/adapter.md#fact).** Opcional: o fato que cada documento vira. [`type`](../reference/adapter.md#type) é um tipo de fatos da ontologia; [`id`](../reference/adapter.md#id), o campo bruto com o ID do fato na fonte; [`target`](../reference/adapter.md#target), a entidade (ou lista de entidades, em ordem de preferência) de que o fato trata: o primeiro nome que resolver vai para `context.target`. [`actor`](../reference/adapter.md#actor), opcional, é a entidade que agiu, como a identidade de um acesso, e vai para `context.actor`; um ator sem correspondência entra nas pendências como um alvo. [`fields`](../reference/adapter.md#fields) copia campos brutos para o documento do fato, cada um direto (`title: vulnerability.title`) ou com um mapa de valores ([`field`](../reference/adapter.md#field) e [`values`](../reference/adapter.md#values)); um valor bruto fora do mapa passa como está. [`fixed`](../reference/adapter.md#fixed) grava o mesmo valor em todos os fatos da fonte. A carga acrescenta `context.id`, `context.type` e `context.source`. [`links`](../reference/adapter.md#links) grava uma entidade resolvida num campo do fato, com o ID e o tipo, como o destino de um fluxo (`links: {destination: destination}`). [`title`](../reference/adapter.md#title) monta o título com campos brutos entre chaves, como `"{src_ip} → {dst_ip}:{dst_port}/{protocol}"`; um campo ausente vira texto vazio.

**[`relationships`](../reference/adapter.md#relationships).** Cada regra liga duas entidades do mesmo documento por uma relação do grafo: [`id`](../reference/adapter.md#id) é o nome da regra, único no arquivo; [`from`](../reference/adapter.md#from) e [`to`](../reference/adapter.md#to) são nomes locais; [`relationship`](../reference/adapter.md#relationship) é uma relação da ontologia que aceita aqueles tipos e que não é de fatos. [`since`](../reference/adapter.md#since) é o campo bruto com o início da validade; com `null`, vale o `@timestamp` do documento. A aresta guarda `source`, `since`, a regra e a versão da ontologia. A lista pode ser vazia (`relationships: []`), mas é obrigatória. Um adaptador com `actor` é um log de eventos, e a lista dele fica vazia: o par ator e alvo de cada evento já está no fato, e uma aresta por evento faria o grafo crescer com o volume do log em vez do número de entidades. O validador recusa um log de eventos com relações.

**[`summary`](../reference/adapter.md#summary).** Opcional numa regra: em vez de uma aresta por documento, a regra cria uma por grupo de origem, destino e valores de [`by`](../reference/adapter.md#by). A aresta guarda o menor `since`, o maior valor do campo de [`until`](../reference/adapter.md#until), a contagem de documentos no nome de [`count`](../reference/adapter.md#count) e as somas de [`sum`](../reference/adapter.md#sum). Os valores de `by` ficam como texto. É o que resume os fluxos de rede em uma `CONNECTS_TO` por porta e protocolo:

```text
relationships:
  - id: flow_connection
    from: source
    relationship: CONNECTS_TO
    to: destination
    since: start
    summary:
      until: end
      by: {port: dst_port, protocol: protocol}
      count: flows
      sum: {bytes: bytes}
```

**[`until`](../reference/adapter.md#until) e [`attributes`](../reference/adapter.md#attributes) numa regra.** Opcionais.

- **`until`:** o campo bruto com o fim da validade da aresta. Um documento sem ele, ou com ele vazio, cria uma aresta em vigor. Com `until`, a mesma ligação com dois inícios diferentes vira duas arestas, como uma regra de firewall aberta, fechada e aberta de novo. Não vale junto com `summary`, que tem o seu próprio `until`.
- **`attributes`:** os atributos da aresta lidos de campos brutos, como a porta e a regra que abre uma exposição. Cada um precisa ser atributo da relação na ontologia. `source`, `since`, `until`, `rule`, `proposal` e `ontology_version` são reservados.

```text
relationships:
  - id: internet_exposes_entry_point
    from: internet
    relationship: EXPOSES
    to: entry_point
    since: rule_added_at
    until: rule_removed_at
    attributes: {port: rule.from_port, protocol: rule.protocol, opened_by: security_group.id}
```

**[`proposal`](../reference/adapter.md#proposal).** A proposta da descoberta que acrescentou a entidade ou a regra, ou `null` para o que foi escrito à mão.

## Conferir

```console
$ .venv/bin/cogl validate ontology
```

A validação confere o adaptador contra a ontologia: tipo que não existe ou que não mora onde devia, normalização fora das listas, `target` ou lado de regra que cita entidade inexistente, regra repetida e relação que não aceita o tipo naquele lado. Por exemplo, com `type: Ghost` na entidade `workload`:

```text
error: adapters/trivy_operator.yaml: entities.workload (field resource.workload_id): unknown type Ghost
```

e com `relationship: RUNS_ON` na regra, que só aceita `Workload` para `Cluster`:

```text
error: adapters/trivy_operator.yaml: relationships.workload_runs_image: Image is not allowed in 'to' of RUNS_ON (allowed: Cluster)
```

## Carregar

Para o projeto, a fonte entra na carga quando seus documentos brutos estão em `data/synthetic/raw/<fonte>.json`. A carga completa (`.venv/bin/python -m context.load`) grava tudo de novo; `.venv/bin/python -m context.load --source trivy_operator` reprocessa só esta fonte, sem tocar nas outras. A descoberta (`.venv/bin/python -m discovery`) propõe entidades e regras novas para um adaptador a partir dos dados, e cada proposta aprovada entra no arquivo com o seu `proposal`.
