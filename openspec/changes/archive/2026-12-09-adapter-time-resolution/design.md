# Design: resolução por endereço e instante nos adaptadores (R18)

## Context

**Como os fluxos entram hoje:** por `context/flows.py`, fora dos adaptadores. A carga junta todos os registros de `vpc_flow` e escreve o grafo. Depois, `flows.build`:

1. lê do Neo4j os donos de cada endereço (`HAS_ADDRESS`, com `since` e `until`);
2. resolve a origem e o destino no início de cada fluxo;
3. cria os `ExternalEndpoint`;
4. resume os fluxos em `CONNECTS_TO`, uma aresta por origem, destino, porta e protocolo, com `since`, `until`, `bytes` e `flows`.

`reload_source` tem um desvio igual para a fonte.

**O que um adaptador faz hoje** (`context/adapt.py`):

- resolve cada entidade comparando `value(campo)` com `key(entidade)`, nas listas fechadas de `cogl/normalizations.py`, com o filtro opcional de `scope`;
- cria uma aresta por par de entidades, com o menor `since`;
- devolve fatos, arestas e pendências, e vários chamadores desempacotam esses três valores: carga, reprocessamento, descoberta, ensaio de proposta e testes.

O índice de entidades vem dos arquivos, na carga completa, ou do grafo, no reprocessamento. Na carga completa, ele é montado antes de o grafo ser escrito.

## Goals / Non-Goals

**Goals:**

- uma fonte com IP e instante vira só um arquivo de adaptador;
- `vpc_flow` passa a ser esse arquivo, com a mesma saída de hoje no cenário sintético;
- as palavras novas servem a qualquer fonte, sem nada específico de fluxo.

**Non-Goals:**

- **A descoberta não propõe entidades com `address`.** Ela continua comparando só pelas normalizações. Propor por endereço fica para depois, se uma fonte nova pedir.
- **Nenhuma fonte nova com IP** nesta change: firewall e balanceador ficam como exemplo na documentação.
- **Logs de eventos continuam sem aresta.** A regra do adaptador com `actor` não muda, mesmo com `summary`.
- **Nós externos não entram em teste:** só as arestas e os fatos de uma proposta ficam em teste.

## Decisions

### D1. `address` é um bloco da entidade, e não uma normalização

As normalizações comparam um valor com uma chave fixa de cada entidade. Um endereço depende do instante de cada documento, e isso não cabe no par `value`/`key`.

O bloco fica assim:

```yaml
source:
  field: src_ip
  type: Resource
  address: {network: network, at: start}
```

A entidade usa `address` ou `normalization`: a gramática exige uma das duas (`oneOf`), e o validador explica o erro.

`scope` não combina com `address`, porque a rede já desambigua. O validador recusa as duas juntas.

**Alternativa descartada:** uma chave `address_at`, com o instante passado por fora. Ela quebraria a ideia de que a chave depende só da entidade.

### D2. Donos dos endereços no índice de entidades

O `EntityIndex` ganha os donos de cada endereço `<rede>/<ip>`, uma lista de `(recurso, since, until)`, e o conjunto dos endereços conhecidos (os nós `NetworkAddress`).

- **`from_file`** lê as arestas `HAS_ADDRESS` do `graph.json`, como já lê `LOCATED_IN`.
- **`from_graph`** lê as definitivas (`load_state IS NULL`), com os mesmos campos que `flows.Holders` usa hoje.

Assim a carga completa resolve os fluxos junto com as outras fontes, em lotes. Ela não precisa mais juntar todos os registros nem esperar o grafo.

A regra de vigência é a de hoje: `since <= instante` e `until` vazio ou depois do instante.

**Endereço interno:** a função `internal(ip)`, com a mesma lista de `flows.INTERNAL`, vai para `context/adapt.py`. A ordem das pendências é esta:

- dono no instante: resolve;
- endereço conhecido ou interno: `no_holder`;
- `external` declarado: nó externo;
- nenhum dos casos: `unmatched`.

### D3. Nós externos registrados no próprio índice

Para não mudar o retorno de `apply`, com três valores e muitos chamadores, o índice guarda os nós externos que criou (`index.external`). Ele também os põe em `index.nodes`, para que `links` e `target` achem o ID e o tipo.

Os nós são criados assim:

- **ID:** `external:<ip>`;
- **propriedades:** `name`, `value`, `kind: ip` e `source`, a fonte do adaptador. É o que `flows.py` grava hoje, mais `source`.

Quem usa os nós externos:

- **a carga** junta `index.external` aos nós do grafo e mantém a conta de `consistent`;
- **o reprocessamento** grava os nós com `MERGE` e, depois das arestas, apaga os nós da fonte que ficaram sem arestas, como `flows.write_graph` faz hoje.

Hoje o código cria um nó externo só para o destino de alguma aresta. Com o índice, um nó criado para um fluxo sem origem ficaria sem aresta. Por isso a carga só grava os nós externos que são ponta de alguma aresta, com a mesma regra de hoje.

### D4. Arestas resumidas

Uma regra ganha `summary`:

```yaml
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

**A chave da aresta** passa de `(de, relação, para)` para `(de, relação, para, valores de by)`. Os valores de `by` ficam como texto: hoje `port` é `"443"`, e isso continua.

**A junção:** uma função de `context/adapt.py` junta dois resumos do mesmo grupo. Ela fica com o menor `since` e o maior `until`, e soma `count` e `sum`. `apply` usa essa função dentro de um lote, e `load.merge_edges` entre lotes. As regras sem `summary` continuam guardando o menor `since`.

`create_edges` já cria uma aresta por linha, então várias `CONNECTS_TO` entre o mesmo par, com portas diferentes, continuam funcionando.

**Alternativa descartada:** resumir depois, numa etapa da carga. Seria o mesmo código especial de hoje, com outro nome.

### D5. `links` e `title` no fato

- **`links`:** `{campo do fato: nome local}`. A carga grava `{id, type}` quando a entidade resolveu. `vpc_flow` usa `links: {destination: destination}`, que dá o mesmo `destination` de hoje.
- **`title`:** um modelo com `{campo.bruto}`, montado com os valores do documento; um campo ausente vira texto vazio. É a mesma sintaxe das chaves do `string.Formatter`, mas com caminho por pontos, pelo `get_path`. Não é `str.format`, para não aceitar índices nem atributos.

### D6. O adaptador `vpc_flow`

O adaptador declara:

- **entidades:**
  - `source`: `src_ip` com `address`, sem `external`;
  - `destination`: `dst_ip` com `address` e `external: ExternalEndpoint`;
- **fato `NetworkFlow`:**
  - `id: flow_id`, `target: source`, `links: {destination: destination}` e o `title` de hoje;
  - `fields`: `@timestamp` (de `start`), `flow.*` e `context.synthetic` (de `synthetic`, só quando vem no registro);
- **relação:** a regra `flow_connection` de D4.

`context/flows.py` sai, junto com os desvios de `load_sources`, `load` e `reload_source`. A comparação com a saída antiga é feita uma vez, na implementação, e fica no teste como gabarito (D7).

### D7. Resumo da carga e testes

O bloco `flows` sai do resumo da carga, e os fluxos sem origem passam a ser contados nas pendências. O que se perde é a contagem de fluxos sem origem, porque as pendências guardam valores distintos e não documentos. A carga continua contando os fatos do índice `flows`, como os de qualquer índice.

`tests/test_network_flows.py` passa a aplicar o adaptador. Ele mantém os casos de hoje:

- o mesmo IP em dois horários;
- a conexão resumida com 2 fluxos e 30 bytes;
- o destino interno sem dono;
- o nó externo só para o destino de alguma aresta;
- os blocos de documentação como endereços externos.

Os testes da carga real comparam os fatos e as arestas com o gabarito do cenário (`scenario.json`, bloco `flows`), que não muda.

### D8. Validador, gramática e servidor de linguagem

**A gramática do adaptador** ganha `address` (com `network`, `at` e `external`), `summary`, `links` e `title`.

**O validador** confere:

- `address` sem `normalization`, e sem `scope`;
- o tipo da entidade como origem de `HAS_ADDRESS`, ou subtipo de uma origem;
- `external` como tipo guardado no grafo;
- `summary` com `by` e `count`;
- `links` citando uma entidade declarada.

**A versão da linguagem** fica em 1.0: as palavras novas são opcionais e documentadas no documento de referência. O teste de que toda palavra da gramática está documentada força isso.

**O servidor de linguagem** completa e explica as chaves novas pela gramática, sem código novo.

## Risks / Trade-offs

- **A carga completa passa a resolver os fluxos pelos arquivos, e não pelo grafo.** O resultado só muda se o grafo e o `graph.json` divergirem, e na carga completa eles são o mesmo dado. → O teste compara com o gabarito.
- **Um nó externo criado por uma proposta em teste não some se a proposta for recusada,** até o próximo reprocessamento da fonte. → Fica documentado. A limpeza de órfãos roda em todo reprocessamento.
- **Perde-se a contagem de fluxos sem origem no resumo da carga.** → As pendências mostram os IPs; o número de fatos sem alvo continua consultável no índice `flows`.
- **O adaptador fica mais longo e com mais palavras na linguagem.** → As quatro palavras são opcionais e cada uma resolve um caso geral, e não um caso de fluxo.
