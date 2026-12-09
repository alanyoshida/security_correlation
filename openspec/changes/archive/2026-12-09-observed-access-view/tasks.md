# Tasks

## 1. Cenário sintético: um acesso sem permissão

- [x] 1.1 Em `synthetic/generate.py` (`data_access_records`), acrescentar depois da numeração a leitura da `api-antifraude-role` no `comprovantes-pagamentos` às 2026-11-20T03:11:00Z, com o ID fixo `ct-data-0113`, sem renumerar os outros eventos; atualizar `expected_data_access`. Verificar: `python -m synthetic.generate` e `tests/test_scenario.py` passam, e os IDs `ct-data-0001` a `ct-data-0112` não mudam.
- [x] 1.2 Recarregar (`python -m context.load`, com `"consistent": true`) e ajustar os testes de `tests/test_data_access.py` que contam os acessos do bucket (101 → 102). Verificar: `python -m unittest tests.test_data_access` passa.
- [x] 1.3 Rodar os casos do `T1530` e do `T1485` e regravar os que passam a trazer `ct-data-0113`. Verificar: a execução de todos os casos (`/api/cases/run-all` ou o teste de casos) passa sem falhas, e o diff dos YAML só acrescenta o fato novo.

## 2. API: acessos observados

- [x] 2.1 Criar `GET /api/entities/observed-access` (papel `reader`), com a validação dos parâmetros: `window` em `PT1H`, `P1D`, `P7D` ou `P30D`; `limit` até 200; 404 para entidade inexistente; 422 para uma entidade que não é `DataStore` nem `Identity`. Verificar: testes novos em `tests/test_portal_observed_access.py` para 401, 404 e 422, e para a janela inválida.
- [x] 2.2 Implementar a janela: com `at`, terminar nele; sem `at`, terminar no acesso mais recente da entidade; sem acessos, responder vazio com `window: null`. Verificar: um teste confirma que, com fim às 03:12, a leitura das 03:30 fica de fora, e que, sem `at`, o fim é o último acesso do bucket.
- [x] 2.3 Implementar a agregação `composite` por ator e alvo, com o primeiro e o último acesso, as operações e as fontes; `pair_count`, `without_actor` e `total_accesses`; ordenar por último acesso e cortar em `limit`; aplicar `trial_filter`. Verificar: um teste com o `comprovantes-pagamentos` (fim às 03:12, 1 dia) traz a `api-checkout-role` com 40 leituras, a `worker-conciliacao-role` com 60 exclusões, a `api-antifraude-role` com 1 leitura e 1 acesso sem ator; com `limit=1`, vem 1 par e `total_pairs` 3.
- [x] 2.4 Comparar com `ACCESSES` numa consulta Cypher de leitura, com as arestas em vigor no fim da janela, a regra `visible()`, os nós dos IDs envolvidos e os desconhecidos marcados com `unknown`. Montar `summary` e `unused`. Verificar: um teste confirma que a `api-antifraude-role` vem `not_permitted`, as outras duas vêm `permitted` com os níveis `read` e `write`, e a `ana.exemplo` está em `unused`; com 7 dias, a `notifica-pagamento-role` sai de `unused` e entra como `permitted`.
- [x] 2.5 Consultar pela identidade. Verificar: um teste com a `worker-conciliacao-role` (1 dia) traz os pares com o `comprovantes-pagamentos` e com o `db-pagamentos`, nenhum de outra identidade, e nada muda no Neo4j (a contagem de nós e arestas é a mesma antes e depois).

## 3. Tela: desenho e detalhe

- [x] 3.1 Em `GraphView`, criar as classes `observed`, `not-permitted` e `unused`, com a espessura por faixa de contagem e o rótulo `ACCESSED ×N`, e as linhas do detalhe: origem, acessos, primeiro, último, operações e permissão com o nível. Verificar: `tsc --noEmit` passa, e o teste de interface 4.1 confere o detalhe.
- [x] 3.2 Em `GraphScreen`, criar o bloco "Acessos observados", só para `DataStore` e `Identity`, com o fim da janela, o tamanho (1 dia por padrão), a legenda das marcações, "N de M" e os acessos sem ator; os resultados entram com `add()` e somem ao buscar outra entidade. Verificar: o teste de interface 4.1.
- [x] 3.3 Em `ExplorableGraph`, criar a ação "Ver acessos observados" no menu dos nós de dados e de identidade, com o `at` e a `proposal` da sessão e a janela de 1 dia, sem chamar o agente. Verificar: o teste de interface 4.2.

## 4. Testes de interface e documentação

- [x] 4.1 Em `tests/test_portal_ui.py`, testar a tela Grafo: buscar o `comprovantes-pagamentos`, pedir os acessos observados com fim às 03:12, conferir a legenda (3 pares, 1 sem permissão, permissão sem uso da `ana.exemplo`, 1 sem ator) e o detalhe da aresta da `worker-conciliacao-role`; num workload, conferir que o bloco não aparece; salvar a captura `graph-observed-access`. Verificar: o teste passa com o portal local.
- [x] 4.2 Testar a tela Investigar com a sessão roteirizada que os testes já usam: a ação no nó do bucket traz as arestas `ACCESSED` sem nova mensagem ao agente; um nó de fato não tem a ação. Verificar: o teste passa.
- [x] 4.3 Documentar a tela Grafo em `docs/portal.md` (acessos observados, as marcações e a janela) e passar o R26 para em andamento em `docs/roadmap.md`, com o link para a change (concluído só no archive, pela regra do roadmap). Verificar: o `npm run build` do site passa sem links quebrados.
- [x] 4.4 Atualizar a ilustração do site (`website/src/assets/hero-graph.svg`, "101 acessos" → "102 acessos") e, no tour, acrescentar a captura de 4.1 na seção Grafo. Verificar: o build do site passa e a página do tour mostra a captura.
- [x] 4.5 Rodar as suítes inteiras: o projeto (`.venv/bin/python -m unittest discover -s tests -t .`) e a COGL (`cd cogl && ../.venv/bin/python -m unittest discover -s tests -p "test_*.py"`). Verificar: as duas passam.

## Workflow follow-up

- Arquivar a change (`/opsx:archive observed-access-view`) depois do merge, sincronizando as specs `observed-access`, `graph-visualization` e `result-graph`, e passar o R26 para concluído no roadmap, com o link para a pasta arquivada.
