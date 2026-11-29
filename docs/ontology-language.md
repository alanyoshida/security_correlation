# COGL, versão 1.0

A **COGL** (Context Ontology Graph Language) é a linguagem em que são escritos os quatro tipos de arquivo que definem o grafo de contexto: a ontologia, os adaptadores de fonte, os padrões de investigação e as propostas da descoberta. As palavras são em inglês. Onde o conceito é o mesmo do [LinkML](https://linkml.io), a palavra é a do LinkML, com o mesmo sentido; a coluna "Origem" das tabelas diz quais.

A COGL não é LinkML. As ferramentas do LinkML não leem estes arquivos, e a relação continua sendo um elemento próprio, escrito em 4 linhas. A escolha está registrada em `experiments/semantic-standards/RELATORIO.pdf` e em `openspec/changes/ontology-language/design.md`.

## Onde está cada coisa

| O quê | Onde |
|---|---|
| Ontologia | `ontology/ontology.yaml` |
| Adaptadores de fonte | `ontology/adapters/<fonte>.yaml` |
| Padrões de investigação | `ontology/patterns/<técnica>.yaml` |
| Propostas da descoberta | `proposals/<estado>/<id>.yaml`, com os estados `pending`, `approved`, `rejected` e `invalid` |
| Gramáticas (JSON Schema escrito em YAML) | `ontology/grammar/*.schema.yaml` |
| Correspondência com os nomes antigos, em português | `ontology/grammar/name_map.yaml` |
| Leitor e validador | `ontology/language.py`, `ontology/model.py`, `ontology/validate.py` |
| Verificador dos dados do grafo | `context/verify.py` |

Para conferir tudo: `python3 ontology/validate.py`. Para conferir o grafo carregado: `python3 -m context.verify`.

## Versões

O arquivo da ontologia declara duas versões:

- `language` é a versão desta linguagem. Um leitor recusa um arquivo escrito numa versão que ele não conhece.
- `version` é a versão do conteúdo da ontologia. A parte do meio sobe a cada proposta aprovada.

Uma palavra nova só entra na linguagem junto com a gramática, este documento e um teste. O teste `tests/test_ontology_language.py` compara as palavras deste documento com as das gramáticas, nos dois sentidos.

## Como a conferência funciona

Todo arquivo passa por duas camadas, e cada camada devolve todos os erros de uma vez:

1. **Forma.** O YAML não pode ter chave repetida, e o arquivo tem de seguir a gramática. Chave desconhecida é erro, com sugestão da palavra mais parecida; uma palavra do formato antigo, em português, é acusada com a palavra nova.
2. **Significado.** O que a gramática não consegue dizer: referência a tipo, mixin ou lista de valores que não existe, ciclo na hierarquia, tipo raiz sem `storage` ou `key`, subtipo que redeclara o armazenamento, nome repetido. Nos adaptadores e padrões, se o tipo e a relação existem e se o tipo é aceito naquele lado da relação.

Os erros têm a forma `elemento: palavra: motivo`, em inglês. Exemplos:

```
type Zone: storge: unknown key; did you mean 'storage'?
type Server: pai: keyword of the old format; use 'is_a'
relationship ADJACENT_TO: transitive: 'sim' must be boolean
type Compute: is_a: cycle in the hierarchy (Compute -> VirtualMachine -> Compute)
```

## A ontologia

```yaml
language: "1.0"
version: 0.2.0

enums:
  AccessLevel:
    permissible_values: {read: {}, write: {}, admin: {}}

edge_properties:
  attributes:
    source: {required: true}
    since: {range: datetime, required: true}
    confidence: {range: float, minimum_value: 0, maximum_value: 1}
  rules:
    - description: An inferred relationship must say how confident it is.
      preconditions: {slot_conditions: {source: {equals_string: inferred}}}
      postconditions: {slot_conditions: {confidence: {required: true}}}

types:
  Resource:
    abstract: true
    storage: graph
    key: provider_id
    attributes:
      name: {required: true}
  Compute: {is_a: Resource, abstract: true}
  Image:
    storage: graph
    key: digest
    attributes:
      digest: {required: true}
    unique_keys: {image_digest: [digest]}

relationships:
  - name: ACCESSES
    from: [Identity]
    to: [Resource]
    attributes:
      level: {range: AccessLevel, required: true}
  - name: HAS_ADDRESS
    from: [Resource]
    to: [NetworkAddress]
    single_source: true
```

<!-- keywords: ontology -->
| Palavra | Onde aparece | Significado | Origem |
|---|---|---|---|
| `language` | topo | Versão da linguagem em que o arquivo foi escrito. | própria |
| `version` | topo | Versão do conteúdo da ontologia. | LinkML |
| `description` | topo, tipo, relação, lista, valor, propriedade, regra | Texto livre que explica o elemento. Não muda a validação. | LinkML |
| `stores` | topo | O que cada armazenamento guarda, em texto. | própria |
| `graph` | `stores` | O banco de grafo (Neo4j). | própria |
| `facts` | `stores` | O repositório de documentos (Elasticsearch). | própria |
| `events` | `stores` | A plataforma de eventos consultada ao vivo (Google SecOps). | própria |
| `correlation_ladder` | topo | Degraus, em ordem, pelos quais um valor observado vira entidade. | própria |
| `enums` | topo | Listas de valores, por nome. O nome de uma lista pode ser usado em `range`. | LinkML |
| `permissible_values` | lista | Os valores aceitos, cada um com `description` opcional. | LinkML |
| `edge_properties` | topo | Propriedades que toda relação do grafo carrega, e regras sobre elas. | própria |
| `types` | topo | Tipos de entidade e de fato, por nome. | própria (no LinkML, `classes`) |
| `is_a` | tipo | Tipo pai. Um tipo tem no máximo um. Tipo sem pai é raiz. | LinkML |
| `abstract` | tipo | O tipo não tem nós próprios, só pelos descendentes. | LinkML |
| `mixin` | tipo | O tipo é um mixin: dá propriedades a outros tipos e pode ser lado de relação. Não tem nós nem armazenamento. | LinkML |
| `mixins` | tipo | Mixins aplicados ao tipo. O tipo herda as propriedades e passa a ser aceito onde o mixin é aceito. | LinkML |
| `storage` | tipo raiz, relação | Onde mora: `graph`, `facts` ou `events`. Numa relação, `facts` quer dizer que o ID do alvo fica dentro do documento. | própria |
| `key` | tipo raiz | O que é o ID canônico do tipo, em texto. | própria |
| `index` | tipo raiz de fatos | Índice do Elasticsearch. Obrigatório quando `storage` é `facts`. | própria |
| `attributes` | tipo, relação, `edge_properties` | Propriedades, por nome. | LinkML |
| `range` | propriedade, condição | Tipo de valor: `string` (padrão), `integer`, `float`, `boolean`, `datetime` ou o nome de uma lista. | LinkML |
| `required` | propriedade, condição | Na propriedade, todo nó ou aresta tem de tê-la. Na condição, `true` exige presença e `false`, ausência. | LinkML |
| `multivalued` | propriedade | O valor é uma lista. | LinkML |
| `minimum_value` | propriedade, condição | Menor número aceito. | LinkML |
| `maximum_value` | propriedade, condição | Maior número aceito. | LinkML |
| `unique_keys` | tipo | Conjuntos nomeados de propriedades cujos valores não se repetem entre nós do tipo. | LinkML (forma diferente, ver abaixo) |
| `rules` | tipo, relação, `edge_properties` | Regras condicionais: se as precondições valem, as poscondições têm de valer. | LinkML |
| `preconditions` | regra | Condições que ativam a regra. | LinkML |
| `postconditions` | regra | Condições exigidas quando a regra está ativa. | LinkML |
| `slot_conditions` | pre e poscondição | Uma condição por propriedade. | LinkML |
| `equals_string` | condição | O valor é este texto. | LinkML |
| `equals_number` | condição | O valor é este número. | LinkML |
| `relationships` | topo | Relações entre tipos. Sem `storage`, a relação é aresta do grafo. | própria |
| `name` | relação | Nome em MAIÚSCULAS_COM_SUBLINHADO. É o tipo da aresta no Neo4j. | própria |
| `from` | relação | Tipos ou mixins aceitos na origem. Descendentes também são aceitos. | própria |
| `to` | relação | Tipos ou mixins aceitos no destino. | própria |
| `transitive` | relação | A relação pode ser seguida repetidas vezes, até a profundidade que o padrão pedir. | própria |
| `proposal` | relação | Proposta da descoberta que acrescentou a relação. | própria |
| `required_from` | relação | Tipos cujos nós precisam ter pelo menos uma aresta vigente desta relação. | própria |
| `single_source` | relação | Um destino só pode ter uma origem por vez: períodos de origens diferentes não podem se sobrepor. | própria |
| `inheritable_attributes` | topo | Atributos resolvidos em cascata (recurso, escopo, agrupador, organização). | própria |
| `origin_levels` | `inheritable_attributes` | Níveis de onde um valor herdado pode vir, do mais específico ao mais geral. | própria |
| `notes` | `inheritable_attributes` | Como a cascata resolve os valores, em texto. A regra está no código. | própria |
| `definitions` | topo | Camada semântica: cada termo de negócio definido uma vez. | própria |
<!-- /keywords -->

### Onde a linguagem se afasta do LinkML

1. **`unique_keys` é um mapa de nome para lista de propriedades** (`{image_digest: [digest]}`). No LinkML, cada chave é um objeto com `unique_key_slots`.
2. **As regras aceitam só seis condições:** `equals_string`, `equals_number`, `required`, `minimum_value`, `maximum_value` e `range`, sempre sobre propriedades do próprio nó ou da própria aresta. Comparar duas propriedades, olhar vizinhos ou contar fica com as restrições nomeadas (`unique_keys`, `required_from`, `single_source`) ou com as checagens fixas do verificador. Uma regra que não couber vira palavra nova da linguagem, com versão, documento e teste; não há expressão livre nem código dentro do YAML.
3. **Um mixin pode ser lado de relação.** `from: [Ownable]` aceita todo tipo que aplica o mixin `Ownable`.

### O que o verificador do grafo confere sempre

Mesmo sem declaração, `python3 -m context.verify` acusa: nó de tipo desconhecido, abstrato ou mixin; aresta de relação desconhecida; tipo não aceito na origem ou no destino; aresta para nó que não existe; relação de fatos gravada como aresta; e `until` anterior a `since`. As classes de defeito usam os códigos D01 a D18 do experimento em `experiments/semantic-standards/PROTOCOLO.md`.

### As propriedades de toda aresta e o STIX

Os nomes seguem a ontologia do projeto. Para quem conhece o STIX 2.1, a correspondência é:

| Nesta linguagem | STIX 2.1 (objeto de relação) |
|---|---|
| `source` | `created_by_ref` |
| `since` | `start_time` |
| `until` | `stop_time` |
| `confidence` (0 a 1) | `confidence` (0 a 100) |

## Adaptador de fonte

Diz qual campo bruto traz o ID de qual tipo, com qual normalização, que fato cada documento vira e quais pares de entidades viram arestas.

```yaml
source: tenable_vm
index: raw-tenable_vm
entities:
  machine:
    field: asset.cloud.instance_id
    type: VirtualMachine
    normalization: {value: identity, key: last_segment}
fact:
  type: InfraVulnerability
  id: finding_id
  target: [machine]
  fields:
    title: plugin.name
    context.state: {field: state, values: {open: open, fixed: fixed}}
relationships: []
```

<!-- keywords: adapter -->
| Palavra | Onde aparece | Significado | Origem |
|---|---|---|---|
| `source` | topo | Nome da fonte, igual ao nome do arquivo. | própria |
| `index` | topo | Índice do Elasticsearch com os documentos brutos da fonte. | própria |
| `description` | topo | O que é a fonte. | própria |
| `entities` | topo | Entidades encontradas em cada documento, por nome local. | própria |
| `field` | entidade, campo com mapa de valores | Campo bruto, com pontos para aninhamento. | própria |
| `type` | entidade, fato | Tipo da ontologia. Na entidade, tem de morar no grafo; no fato, em `facts`. | própria |
| `normalization` | entidade | Como o valor bruto e a entidade viram chaves comparáveis. | própria |
| `value` | `normalization` | Normalização do valor bruto: `identity`, `lowercase`, `repo_url` ou `strip_digest_prefix`. | própria |
| `key` | `normalization` | Chave da entidade comparada: `id`, `lowercase_id`, `last_segment` ou `name`. | própria |
| `proposal` | entidade, regra | Proposta que acrescentou o item, ou `null`. | própria |
| `fact` | topo | O fato em que cada documento vira, quando vira um. | própria |
| `id` | fato, regra | No fato, o campo bruto com o ID; na regra, o nome da regra. | própria |
| `target` | fato | Nome local, ou lista, das entidades de que o fato trata. | própria |
| `fields` | fato | Campos do documento do fato, cada um vindo de um campo bruto ou de um campo com mapa de valores. | própria |
| `values` | campo com mapa de valores | Valor bruto para o valor gravado no fato. | própria |
| `fixed` | fato | Campos com o mesmo valor em todos os fatos da fonte. | própria |
| `relationships` | topo | Pares de entidades do mesmo documento que viram arestas. | própria |
| `from` | regra | Nome local da entidade de origem. | própria |
| `relationship` | regra | Relação da ontologia. Tem de ser relação do grafo. | própria |
| `to` | regra | Nome local da entidade de destino. | própria |
| `since` | regra | Campo bruto com o início da validade, ou `null` para a hora da carga. | própria |
<!-- /keywords -->

## Padrão de investigação

Diz de onde a investigação parte e quais saltos percorre. Cada salto precisa existir como relação na ontologia, e só pode partir de um salto anterior. Perguntas, atividade e saída esperada são texto livre, em qualquer idioma.

```yaml
technique: T1071
name: Application layer protocol
start_type: NetworkAddress
hops:
  - id: resource
    starts_from: start
    from: Resource
    relationship: HAS_ADDRESS
    to: NetworkAddress
    direction: reverse
  - id: reach
    starts_from: [identity, assumable_identities]
    from: Identity
    relationship: ACCESSES
    to: Resource
facts:
  - id: resource_findings
    target: resource
    from: Finding
    relationship: AFFECTS
    to: Resource
```

<!-- keywords: pattern -->
| Palavra | Onde aparece | Significado | Origem |
|---|---|---|---|
| `technique` | topo | Técnica do MITRE ATT&CK, igual ao nome do arquivo. | própria |
| `name` | topo | Nome da técnica. | própria |
| `scenario` | topo | A situação que o padrão responde. | própria |
| `start_type` | topo | Tipo da ontologia de onde a investigação parte. | própria |
| `accepted_observables` | topo | Tipos de observável que um alerta pode trazer para iniciar o padrão. | própria |
| `hops` | topo | Saltos no grafo, em ordem. | própria |
| `id` | salto, consulta de fatos | Nome do salto ou da consulta, único no padrão. | própria |
| `starts_from` | salto | `start`, o id de um salto anterior ou uma lista de ids. | própria |
| `from` | salto, consulta de fatos | Tipo na origem da relação, como na ontologia. | própria |
| `relationship` | salto, consulta de fatos | Relação percorrida. | própria |
| `to` | salto, consulta de fatos | Tipo no destino da relação. | própria |
| `direction` | salto | `forward` (padrão) vai de `from` para `to`; `reverse`, ao contrário. | própria |
| `max_depth` | salto | Profundidade máxima quando a relação se repete. | própria |
| `question` | salto | A pergunta que o salto responde. | própria |
| `facts` | topo | Fatos buscados para as entidades que um salto alcançou. | própria |
| `target` | consulta de fatos | Salto cujas entidades os fatos tratam. | própria |
| `activity` | topo | O que procurar nos eventos, em texto. | própria |
| `expected_output` | topo | O que a investigação precisa responder, em texto. | própria |
<!-- /keywords -->

## Proposta da descoberta

Escrita pela descoberta e decidida por uma pessoa. A gramática pega um arquivo editado à mão ou uma mudança na descoberta que quebre o formato.

<!-- keywords: proposal -->
| Palavra | Onde aparece | Significado | Origem |
|---|---|---|---|
| `id` | topo | `map-`, `reg-` ou `rel-` seguido de um resumo do que identifica a proposta. | própria |
| `kind` | topo | `mapping` (um campo identifica um tipo), `rule` (relação existente num adaptador) ou `new_relationship`. | própria |
| `source` | topo | Fonte de que a proposta trata. | própria |
| `state` | topo | `pending`, `approved`, `rejected` ou `invalid`; igual à pasta. | própria |
| `summary` | topo | Uma linha para pessoas. | própria |
| `field` | topo, ponta | Campo bruto. | própria |
| `local_name` | topo | Nome local que a entidade recebe no adaptador. | própria |
| `type` | topo, ponta | Tipo da ontologia que o campo identifica. | própria |
| `value` | topo | Normalização do valor bruto. | própria |
| `key` | topo | Chave da entidade comparada com o valor. | própria |
| `relationship` | topo, diff da ontologia | Relação da regra ou relação nova. | própria |
| `provisional_name` | topo | O nome da relação é provisório e é decidido na aprovação. | própria |
| `from` | topo, diff da ontologia, tipos observados | Ponta de origem. | própria |
| `to` | topo, diff da ontologia, tipos observados | Ponta de destino. | própria |
| `diff` | topo | O que a aprovação muda no adaptador e na ontologia. | própria |
| `adapter` | `diff` | Mudanças no adaptador da fonte. | própria |
| `entities` | `diff.adapter` | Entidades acrescentadas, na forma do adaptador. | própria |
| `relationships` | `diff.adapter` | Regras acrescentadas, na forma do adaptador. | própria |
| `becomes_fact_target` | `diff.adapter` | A entidade nova também vira alvo do fato da fonte. | própria |
| `ontology` | `diff` | Mudança na ontologia, para relação nova. | própria |
| `name` | `diff.ontology.relationship` | Nome da relação. | própria |
| `description` | `diff.ontology.relationship` | O que a relação quer dizer. | própria |
| `evidence` | topo | Por que a descoberta propõe, medido nos dados. | própria |
| `rate` | `evidence` | Parcela dos valores distintos que casam. | própria |
| `unique_rate` | `evidence` | Parcela que casa com exatamente uma entidade. | própria |
| `distinct` | `evidence` | Valores distintos lidos. | própria |
| `support` | `evidence` | Documentos em que o par casa. | própria |
| `shape` | `evidence` | Forma dos valores (por exemplo `arn_aws`). | própria |
| `normalization` | `evidence` | Normalização `valor -> chave` que casou melhor. | própria |
| `other_rates` | `evidence` | Taxa de cada outro tipo tentado. | própria |
| `observed_types` | `evidence` | Tipos encontrados em cada ponta do par. | própria |
| `cardinality` | `evidence` | Quantos destinos por origem e origens por destino. | própria |
| `targets_per_source` | `cardinality` | Destinos por origem. | própria |
| `sources_per_target` | `cardinality` | Origens por destino. | própria |
| `max` | contagem | Maior contagem. | própria |
| `mean` | contagem | Contagem média. | própria |
| `label` | `cardinality` | `one_to_one`, `many_to_one`, `one_to_many` ou `many_to_many`. | própria |
| `samples` | `evidence` | Exemplos que casam. | própria |
| `counterexamples` | `evidence` | Exemplos que não casam. | própria |
| `overlap` | `evidence` | Pares que outras fontes já ligam. | própria |
| `existing` | `overlap` | Pares já ligados. | própria |
| `sources` | `overlap` | Fontes que já os ligam. | própria |
| `depends_on` | topo | Propostas que precisam ser aprovadas antes. | própria |
| `impact` | topo | O que a aprovação mudaria nos dados carregados. | própria |
| `edges` | `impact` | Arestas que a mudança cria. | própria |
| `new_edges` | `impact` | Arestas que não existiam. | própria |
| `findings_gaining_business_unit` | `impact` | Achados abertos que ganham unidade de negócio. | própria |
| `facts_gaining_target` | `impact` | Fatos que ganham alvo. | própria |
| `resolved_values` | `impact` | Valores brutos que passam a resolver para uma entidade. | própria |
| `judgments` | topo | Julgamentos humanos registrados na revisão. | própria |
| `trial` | topo | A proposta em teste isolado, ou `null`. | própria |
| `decision` | topo | Aprovação ou rejeição, ou `null` enquanto pendente. | própria |
| `action` | `decision` | `approved` ou `rejected`. | própria |
| `by` | `decision` | Quem decidiu, como `Nome <email>`. | própria |
| `at` | `decision` | Quando decidiu. | própria |
| `ontology_version` | `decision` | Versão da ontologia depois da aprovação. | própria |
| `justification` | `decision` | Por que foi aprovada apesar de uma checagem que falhou. | própria |
| `reason` | `decision` | Por que foi rejeitada. | própria |
| `errors` | topo | Erros do validador de uma proposta inválida, com o diff aplicado. | própria |
| `signature` | topo | Resumo do id e dos números da evidência. Uma proposta rejeitada só volta se ele mudar. | própria |
<!-- /keywords -->

## Como estender a ontologia

Toda mudança é feita no YAML e conferida com `python3 ontology/validate.py`. Nenhuma das quatro abaixo pede código.

**Um tipo novo.** Acrescente em `types`, com o pai em `is_a`. Ele herda armazenamento, chave, índice e propriedades do pai, e passa a ser aceito em toda relação que aceita o pai.

```yaml
  Laptop: {is_a: Compute, description: Company laptop managed by MDM.}
```

**Uma relação nova.** Acrescente em `relationships`. Fora do fluxo de propostas, escreva acima do marcador `# --- Approved by proposal ---`, que é onde a descoberta acrescenta as relações aprovadas.

```yaml
  - name: MANAGED_BY
    from: [Laptop]
    to: [Owner]
    description: Who is responsible for the device.
```

**Uma lista de valores.** Declare em `enums` e use o nome em `range`. Um valor fora da lista passa a ser defeito D16 no verificador.

```yaml
enums:
  Criticality:
    permissible_values: {high: {}, medium: {}, low: {}}
types:
  Resource:
    attributes:
      criticality: {range: Criticality}
```

**Uma regra sobre os dados.** Acrescente em `rules` do tipo, da relação ou de `edge_properties`. A regra passa a ser conferida pelo verificador (defeito D13) sem código novo.

```yaml
    rules:
      - description: A production resource must say how critical it is.
        preconditions: {slot_conditions: {environment: {equals_string: production}}}
        postconditions: {slot_conditions: {criticality: {required: true}}}
```

## Nomes antigos

O formato anterior era em português. A correspondência de cada nome de dado (palavras, tipos, relações, propriedades, campos, índices e valores) está em `ontology/grammar/name_map.yaml`, e `python3 -m ontology.migrate` converte arquivos no formato antigo. Pastas, módulos e comandos mudaram assim:

| Antes | Depois |
|---|---|
| `ontologia/ontologia.yaml`, `adaptadores/`, `padroes/` | `ontology/ontology.yaml`, `adapters/`, `patterns/` |
| `ontologia/validar.py` | `ontology/validate.py` |
| `contexto/` | `context/` |
| `descoberta/` | `discovery/` |
| `sintetico/gerar.py` | `synthetic/generate.py` |
| `propostas/pendentes/`, `aprovadas/`, `rejeitadas/`, `invalidas/` | `proposals/pending/`, `approved/`, `rejected/`, `invalid/` |
| `dados/sintetico/` | `data/synthetic/` |
| `experimentos/padroes-semanticos/` | `experiments/semantic-standards/` |
| `python3 -m contexto.carga` | `python3 -m context.load` |
| `python3 -m sintetico.gerar` | `python3 -m synthetic.generate` |
| `python3 -m descoberta <comando>` | `python3 -m discovery <command>` |
