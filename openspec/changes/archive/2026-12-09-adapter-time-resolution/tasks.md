## 1. Linguagem (COGL)

- [x] 1.1 Gramática do adaptador: entidade com `address` (`network`, `at`, `external`) ou `normalization`, regra com `summary` (`until`, `by`, `count`, `sum`), fato com `links` e `title`.
- [x] 1.2 Validador (`cogl/src/cogl/checks.py`):
  - recusa `address` com `normalization` ou com `scope`;
  - recusa um tipo que não é origem de `HAS_ADDRESS`;
  - recusa `external` com um tipo fora do grafo;
  - recusa `summary` sem `by` ou sem `count`;
  - recusa `links` com uma entidade não declarada.
- [x] 1.3 Documento de referência e `cogl/docs/concepts.md` (seção de adaptadores), com um exemplo de log de firewall.
- [x] 1.4 Testes em `cogl/tests`: casos válidos e cada recusa; o teste de palavras documentadas passa.

## 2. Carga por adaptador

- [x] 2.1 `EntityIndex`:
  - guarda os donos dos endereços e os endereços conhecidos, em `from_file` e em `from_graph`;
  - ganha a função `internal(ip)`;
  - ganha o registro `external` dos nós criados.
- [x] 2.2 `resolve_entities`: resolução por endereço e instante, com a ordem de D2 e as pendências `no_holder` e `unmatched`.
- [x] 2.3 `build_fact` com `links` e `title`.
- [x] 2.4 Arestas resumidas: chave com os valores de `by` e a junção de resumos, usada em `apply` e em `load.merge_edges`.
- [x] 2.5 Testes em `tests/test_adapters.py` para as quatro palavras, com um índice pequeno.

## 3. Fonte de fluxos como adaptador

- [x] 3.1 Criar `ontology/adapters/vpc_flow.yaml` (D6) e conferir que o validador o aceita.
- [x] 3.2 `context/load.py`:
  - tirar os desvios de fluxo de `load_sources`, `load` e `reload_source`;
  - gravar os nós externos que são ponta de alguma aresta;
  - no reprocessamento, apagar os nós externos da fonte que ficaram sem arestas;
  - tirar o bloco `flows` do resumo.
- [x] 3.3 Apagar `context/flows.py` e atualizar os comentários que o citam.
- [x] 3.4 Reescrever `tests/test_network_flows.py` sobre o adaptador, com os mesmos casos e o gabarito do cenário. Ajustar os testes que leem o bloco `flows` do resumo ou importam `flows`.
- [x] 3.5 Carregar o cenário e comparar com a carga anterior: mesmas contagens de fatos `NetworkFlow`, nós `ExternalEndpoint` e arestas `CONNECTS_TO`, e os mesmos valores.

## 4. Documentação e verificação

- [x] 4.1 Atualizar as docs:
  - `docs/portal.md`, se citar a carga dos fluxos;
  - `docs/roteiro-investigacao.md`, se citar `flows.py`;
  - o roadmap, com o R18 "em andamento" e o nome da change.
- [x] 4.2 Rodar `openspec validate adapter-time-resolution --strict`, a suíte da COGL e a suíte completa do projeto.

## Workflow follow-up

- Arquivar a change, sincronizar as specs `source-adapters` e `network-flows`, marcar o R18 como concluído no roadmap e abrir o PR, quando pedido.
