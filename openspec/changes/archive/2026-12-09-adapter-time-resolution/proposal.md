# Proposta: resolução por endereço e instante nos adaptadores da COGL (R18)

## Why

Um adaptador da COGL acha a entidade de um documento comparando um campo com uma chave, sem tempo. Um IP, porém, só identifica um recurso numa rede e num instante: o mesmo `10.20.3.17` é do `api-checkout` de madrugada e do `api-antifraude` às 10:00. Por isso os fluxos de rede (R8) entram por código próprio, em `context/flows.py`, com três consequências:

- a fonte `vpc_flow` é a única que não tem adaptador para ler no editor;
- ela não passa pela descoberta nem por dados em teste de uma proposta;
- uma segunda fonte com IP, como um log de firewall ou de balanceador, pediria mais código.

## What Changes

**Na linguagem:** quatro palavras novas, todas opcionais. Um adaptador sem elas funciona como hoje.

- **`address` numa entidade.** Diz que o valor do campo é um IP. Traz:
  - `network`: o campo com a rede;
  - `at`: o campo com o instante.

  A entidade resolve para o recurso que tinha o endereço `<rede>/<ip>` naquele instante, pela aresta `HAS_ADDRESS` em vigor. A entidade usa `address` ou `normalization`, nunca as duas.
- **`external` dentro de `address`.** Para um endereço fora do espaço interno que nenhum recurso conhecido tem, cria um nó do tipo indicado (hoje `ExternalEndpoint`), com o ID `external:<ip>`.
- **`summary` numa regra de relação.** A regra passa a criar uma aresta por grupo, e não uma por documento. Cada aresta leva:
  - `since`: o primeiro instante do grupo;
  - `until`: o último fim do grupo;
  - a contagem dos documentos;
  - somas de campos numéricos;
  - os campos que separam os grupos (por exemplo, porta e protocolo).

  É o que permite a uma fonte de eventos ter arestas resumidas, como `CONNECTS_TO`, sem uma aresta por evento.
- **Mais dois campos no fato:**
  - `links`: grava uma entidade resolvida num campo do fato, com ID e tipo (o destino do fluxo);
  - `title`: um modelo de título com os campos brutos.

**Na carga e na fonte de fluxos:**

- **Pendência nova `no_holder`.** Um endereço interno sem dono no instante fica pendente com esse motivo, como qualquer outro valor sem entidade.
- **`ontology/adapters/vpc_flow.yaml`.** A fonte de fluxos vira um adaptador declarado.
- **BREAKING (interno):** `context/flows.py` deixa de existir. As exceções de fluxo em `context/load.py` saem. Os fatos `NetworkFlow`, os nós externos e as arestas `CONNECTS_TO` passam a sair do adaptador.
- **Mudança visível no resumo da carga:** o bloco `flows` sai. Os fluxos sem origem aparecem nas pendências (`vpc_flow:src_ip:no_holder`, `vpc_flow:src_ip:unmatched`).

**Nas ferramentas e na documentação:**

- **Validador e servidor de linguagem:** conferem as palavras novas. O tipo de uma entidade com `address` precisa ser origem de `HAS_ADDRESS`, e o tipo de `external` precisa ficar no grafo.
- **Documentação:**
  - referência da linguagem e conceitos dos adaptadores;
  - `docs/` dos fluxos;
  - roadmap.

## Capabilities

### New Capabilities

Nenhuma.

### Modified Capabilities

- `source-adapters`: requisitos novos para a resolução por endereço e instante, o nó externo, as arestas resumidas e os campos `links` e `title` do fato.
- `network-flows`:
  - a origem e o destino passam a ser resolvidos por um adaptador declarado;
  - o fluxo sem origem passa a ser contado nas pendências da carga.

## Impact

- **Linguagem (COGL):**
  - `cogl/src/cogl/grammar/adapter.schema.yaml`;
  - `cogl/src/cogl/checks.py`;
  - o documento de referência e `cogl/docs/concepts.md`;
  - testes em `cogl/tests`.
- **Carga:**
  - `context/adapt.py` (índice de endereços, nós externos, arestas resumidas, `links`, `title`);
  - `context/load.py` (sem as exceções de fluxo);
  - `context/flows.py` removido.
- **Dados:** `ontology/adapters/vpc_flow.yaml` novo. O cenário sintético e os fluxos brutos não mudam.
- **Testes:**
  - `tests/test_network_flows.py` reescrito sobre o adaptador, com os mesmos casos;
  - testes da carga que leem o bloco `flows` do resumo.
- **Portal:** o editor passa a mostrar `vpc_flow`, só para leitura, como os outros adaptadores. Os dados em teste de uma proposta passam a valer para os fluxos.
