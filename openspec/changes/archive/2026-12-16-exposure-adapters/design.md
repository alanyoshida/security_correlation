# Design: exposição a partir de fontes, por adaptadores (R7)

## Context

**Como a exposição chega ao grafo hoje.** O gerador sintético cria a exposição em `add_exposure` (`synthetic/generate.py`):
- o nó `internet`;
- os `EntryPoint`, com `LOCATED_IN`;
- as arestas `ROUTES_TO` e `EXPOSES`, com porta, protocolo, `opened_by`, `since` e `until`.

Ela vai ao arquivo do grafo junto com o inventário. Nenhum adaptador a declara.

**O que um adaptador da COGL sabe fazer** (`context/adapt.py`, `context/load.py`):
- **resolver entidades que já existem:**
  - por `normalization`, comparando o valor do campo com uma chave;
  - por `address`, o recurso que tinha um IP num instante;
- **criar nós `external:<ip>`** para endereços de fora (R18). É o único caso de nó criado pela carga;
- **criar arestas a partir de regras:**
  - cada regra lê `since` de um campo;
  - só as regras com `summary` têm `until`;
  - as propriedades vêm só de `summary.by`.

**O ensaio da AWS simulada** (`experiments/aws-rehearsal`):
- roda o Cartography 0.144.0 contra o Moto e contra o cluster kind `eks-pagamentos`;
- traduz o grafo do Cartography para a ontologia com um script próprio, `translate.py`;
- o seed ainda não tem nada exposto.

**Na ontologia**, nada muda:
- `Internet` e `ExternalEndpoint` têm `key: fixed_id`;
- `EntryPoint` exige `kind`, um valor de `EntryPointKind` (`load_balancer`, `ingress`, `api_gateway` ou `public_ip`);
- `EXPOSES` tem os atributos `port`, `protocol` e `opened_by`;
- `ROUTES_TO` não tem atributos.

## Goals / Non-Goals

**Goals:**
- Declarar a exposição em adaptadores, com o mínimo de palavras novas na COGL.
- Tirar a exposição da escrita direta do gerador, sem mudar o gabarito dos caminhos de ataque.
- Provar os mesmos adaptadores com documentos exportados do Cartography no ensaio.

**Non-Goals:**
- Ler uma conta real ou um cluster real. Isso depende do aval da segurança.
- Detectar o fechamento de uma exposição comparando duas cargas. O fim vem da fonte, quando ela o traz (D4).
- Calcular o alcance de regras de rede entre recursos internos. Isso é o `CONNECTS_TO` (R8 e R17).
- API gateways e CDNs: o enum já os aceita, mas nenhuma fonte desta change os traz.

## Decisions

### D1. Quatro formas de entidade, exatamente uma por entidade

Cada entidade declara uma destas formas:

| Forma | De onde vem o nó | Exemplo |
|---|---|---|
| `normalization` | já existe; casa por chave | o workload pelo ID |
| `address` | já existe; casa por IP e instante, ou vira `external` | a origem de um fluxo |
| `fixed: <id>` | sempre o mesmo nó; criado se faltar | `internet` |
| `create: {attributes}` | criado a partir do documento | o load balancer |

`fixed` dispensa `field`. O validador exige que o tipo tenha `key: fixed_id`. A regra "uma das formas" substitui a de hoje ("normalization or address, one of them") e mantém a mensagem com o arquivo e a entidade.

**Alternativa descartada:** um nó `internet` sempre presente, criado pela carga sem declaração. Ficaria escondido. Com `fixed`, o editor e a descoberta veem de onde vem a origem.

### D2. `create`: ID do campo, atributos de campos ou de mapas

A sintaxe é a mesma de `fact.fields`:

```text
entry_point:
  field: load_balancer.arn
  type: EntryPoint
  create:
    attributes:
      name: load_balancer.name
      kind: {field: load_balancer.type, values: {application: load_balancer, network: load_balancer}}
```

O validador confere:
- que cada atributo existe no tipo, contando os herdados;
- que os atributos obrigatórios do tipo estão declarados.

Na carga, um valor ausente ou fora do mapa deixa a entidade pendente com o motivo `missing_attribute`.

**Os nós criados vão para a lista de nós da carga**, como os externos do R18:
- cada um leva `source` com o nome do adaptador;
- quando o mesmo ID vem em vários documentos, os atributos do primeiro valem;
- antes de criar, a carga olha o `EntityIndex`: se o ID já existe (por exemplo, um `EntryPoint` do inventário), a entidade resolve para o nó que existe, e nada é sobrescrito.

**Na carga por fonte (R13):** reprocessar a fonte apaga os nós com `source` igual ao dela que não vieram no lote novo, com as arestas. É a mesma limpeza de `drop_orphan_external`, mas pelo conjunto de IDs do lote, e não pela falta de arestas.

**Alternativa descartada:** criar os `EntryPoint` fora da COGL, num passo de código antes da carga. Voltaria a ter código por fonte, que é o que o R18 tirou dos fluxos.

### D3. `attributes` da regra e `until` na regra

- **`attributes` da regra** é um mapa da propriedade da aresta para o campo bruto. O validador recusa:
  - uma propriedade que não é atributo da relação;
  - uma propriedade reservada: `source`, `since`, `until`, `rule`, `proposal` ou `ontology_version`.

  Com `summary`, `attributes` da regra vale para o primeiro documento do grupo, e os valores de `by` prevalecem.
- **`until`** é o campo bruto com o fim da validade. Vazio ou ausente, a aresta fica em vigor. Com `summary`, o `until` do resumo continua mandando, e o validador recusa os dois juntos.

`edge_key` passa a incluir `since`, para que uma regra aberta, fechada e aberta de novo, com dois documentos da mesma fonte, gere duas arestas.

### D4. O fim de uma exposição vem da fonte

Um inventário como o Cartography mostra o estado de agora: uma regra fechada some e não traz a data em que fechou.

Nesta change, o `until` vem de um campo que a fonte traz quando sabe o fim:
- `rule_removed_at`, nos documentos sintéticos de `cloud_exposure`;
- `resolved_at`, no CSPM, que guarda o histórico do achado.

Detectar o fechamento pela diferença entre duas cargas, ou pelo histórico de configuração (AWS Config, R23), fica de fora. O relatório do ensaio registra essa lacuna.

### D5. Três fontes, com o formato de cada uma

O formato de cada fonte segue o que a fonte de verdade entrega. Os nomes dos campos são os do Cartography e da API do Kubernetes, para que o exportador da fase 2 escreva o mesmo formato.

| Fonte | Um documento por | Entidades | Regras |
|---|---|---|---|
| `cloud_exposure` | regra de entrada aberta num load balancer ou numa instância com IP público | `internet` (fixa), `entry_point` (criada, só com load balancer), `target` (por ID), `scope` (a conta) | `EXPOSES` para o load balancer ou direto para a instância; `ROUTES_TO`; `LOCATED_IN` |
| `cspm_exposure` | achado de acesso público num bucket ou banco | `internet`, `target` | `EXPOSES` direto, com `opened_by` = a configuração apontada |
| `kubernetes_exposure` | `Service` `LoadBalancer` ou `Ingress` | `internet`, `entry_point` (criada, com `kind` `load_balancer` ou `ingress`), `workload` (ID composto `<cluster>/namespaces/<ns>/deployments/<nome>`), `scope` | `EXPOSES`, `ROUTES_TO`, `LOCATED_IN` |

Um load balancer com dois destinos vem em dois documentos, com o mesmo ID de entrada. A aresta `EXPOSES` se repete com a mesma chave e é juntada por `merge_edge`.

**O cenário sintético se distribui assim:**

| Exposição do cenário | Fonte |
|---|---|
| load balancer do `api-checkout` de produção | `kubernetes_exposure` (`Service` `LoadBalancer`) |
| load balancer de desenvolvimento, fechado em 2026-11-15 | `cloud_exposure` |
| IP público do `bastion-pagamentos` | `cloud_exposure` |
| bucket `comprovantes-pagamentos` | `cspm_exposure` |

Os IDs do cenário continuam os mesmos, inclusive o ARN do load balancer gerado por `entry_point_id`. Por isso o gabarito e as prioridades (80, 60, 24) não mudam.

### D6. O gerador deixa de escrever a exposição no grafo

- `add_exposure` passa a devolver os documentos brutos das três fontes, que `raw_sources` grava como as outras fontes.
- O gabarito `scenario.json` não muda.
- Para a comparação, o estado do banco antes da mudança é guardado e conferido depois da carga nova, como no R18. As diferenças esperadas são acréscimos: `rule` e `ontology_version` nas arestas e `source` nos nós criados.

### D7. Fase 2: exportador do Cartography no ensaio

- **O seed (`seed.py`, no Moto) ganha:**
  - um ALB com listener 443 e um security group aberto para `0.0.0.0/0`;
  - uma instância com IP público e a porta 22 aberta;
  - um bucket sem bloqueio de acesso público.
- **O `k8s.yaml` ganha** um `Service` `LoadBalancer` e um `Ingress` para o `api-checkout`.
- **`export_exposure.py`, novo:**
  - lê o Neo4j do Cartography;
  - escreve `cloud_exposure.json` e `kubernetes_exposure.json` em `experiments/aws-rehearsal/data/`;
  - a carga do ensaio aplica os adaptadores da fase 1 sobre esses arquivos;
  - os caminhos de ataque rodam sobre o resultado.

**Rótulos a conferir no grafo do Cartography:**
- `AWSLoadBalancerV2`, `ELBV2Listener`;
- `EC2SecurityGroup`, `IpPermissionInbound`, `IpRange`;
- `publicipaddress` em `AWSEC2Instance`;
- `KubernetesService` (com `type`), `KubernetesIngress`.

O mapeamento (`ontology/cartography-mapping.md`) registra os confirmados e os que faltam.

O bucket público não sai do Cartography: no ensaio, `cspm_exposure` continua sintético. O kind não tem provedor de load balancer, então o `Service` fica sem IP externo: o exportador usa o tipo do `Service`, e não o endereço.

## Risks / Trade-offs

- **Linguagem maior** → as quatro palavras são opcionais, e cada uma tem verificação estática com o arquivo e o nome na mensagem, mais uma página de referência gerada.
- **Nós criados por mais de uma fonte com o mesmo ID** → o primeiro a existir vence, e as outras fontes só se ligam a ele (D2). Atributos divergentes não são reconciliados; isso aparece como pendência só se faltar um obrigatório.
- **Exposição fechada sem data** → com um inventário de estado atual, uma exposição que fechou some da carga seguinte, sem `until`. Uma investigação de um horário passado deixa de vê-la (D4). O relatório e o roadmap registram a lacuna.
- **Reprocessar uma fonte sem a cascata de dono** → a carga completa liga um nó criado à unidade de negócio e ao dono pelo `LOCATED_IN` (a mesma cascata do inventário). O reprocessamento de uma fonte só não faz isso: um nó criado que seja novo fica sem `BELONGS_TO` até a próxima carga completa. Os nós que já existiam mantêm as arestas.
- **Rótulos do Cartography mudam entre versões** → o exportador fica no ensaio, preso à versão 0.144.0, com os rótulos conferidos no relatório.
- **A carga muda de lugar a escrita de arestas que os caminhos de ataque usam** → a comparação do banco antes e depois (D6) e os testes de caminhos de ataque, com as mesmas prioridades, cobrem a troca.
