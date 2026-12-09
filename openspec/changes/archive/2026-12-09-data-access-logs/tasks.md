# Tasks

## 1. Linguagem da COGL

- [x] 1.1 Gramática de ontologia: `field` opcional nas relações com `storage: facts`, recusado nas relações de grafo. Testes da COGL para os dois casos.
- [x] 1.2 Gramática de adaptador: `fact.actor`, que precisa ser uma entidade declarada no adaptador. Testes da COGL para um ator válido e para um desconhecido.
- [x] 1.3 Gramática de padrão: `within` opcional nos grupos de `facts`, como duração ISO 8601. Testes da COGL para uma duração válida e uma inválida.
- [x] 1.4 Normalização de valor `assumed_role_arn` em `cogl/src/cogl/normalizations.py`, com teste: o ARN de sessão vira o ARN da role, e outro valor vira `None`.
- [x] 1.5 Documento de referência e páginas da COGL com `field`, `actor`, `within` e a normalização nova. Conferir com `.venv/bin/python -m cogl.refdocs --check` e com a suíte da COGL.

## 2. Ontologia, carga e busca

- [x] 2.1 Em `ontology/ontology.yaml`:
  - o tipo `DataAccess` (`storage: facts`, `index: data_access`, `key: access_id`);
  - as relações `TOUCHES` (para `DataStore`) e `PERFORMED_BY` (para `Identity`, com `field: context.actor.id`).
  
  Conferir com `.venv/bin/python ontology/validate.py`.
- [x] 2.2 `context/adapt.py`: gravar `context.actor` e levar o ator sem correspondência às pendências. `context/load.py`: mapear `context.actor.*` e os campos novos do índice (`data_access.operation`, `data_access.action`, `source.ip`, `user_agent.original`) como `keyword`. Teste de unidade do fato com alvo e ator.
- [x] 2.3 `context/tools.py` (`search_facts_with_totals` e `search_facts`):
  - filtrar pelo campo da relação do grupo;
  - aplicar `within` quando há instante.
  
  Repassar o `at` da travessia em `context/investigate.py`, `context/toolbox.py` e `context/attack_paths.py`. Testes:
  - busca pelo ator;
  - janela aplicada;
  - sem instante, sem janela;
  - total além do limite.
- [x] 2.4 Acrescentar `data_access` ao enum de índices da busca no Elasticsearch do agente (`context/toolbox.py`) e à descrição dos campos. Teste da agregação por operação e por ator.

## 3. Dados sintéticos

- [x] 3.1 `synthetic/generate.py`: gerar `raw/cloudtrail_data.json` e `raw/db_audit.json` com a história do design (leituras da `api-checkout-role`, exclusões da `worker-conciliacao-role`, rotina da `notifica-pagamento-role` fora da janela, uma role desconhecida). Gerar também o gabarito `expected_data_access`.
- [x] 3.2 Adaptadores `ontology/adapters/cloudtrail_data.yaml` e `db_audit.yaml`, com entidades, ator, mapa de operações e campos. Conferir com o validador e o `cogl`.
- [x] 3.3 Regenerar e recarregar. Testes em `tests/test_scenario.py`:
  - os fatos carregados batem com o gabarito;
  - a role desconhecida está nas pendências;
  - o Neo4j tem os mesmos nós e arestas com e sem as duas fontes.
- [x] 3.4 Descoberta (`discovery/relationships.py`, `discovery/discover.py`): não propor relações de uma fonte cujo adaptador declara `fact.actor`, e registrar o descarte com o motivo `event_log`. Teste em `tests/test_discovery_integration.py`.

## 4. Padrões e casos

- [x] 4.1 `ontology/patterns/T1530.yaml`: grupo `data_access`. `ontology/patterns/T1485.yaml`: grupos `identity_activity` e `data_activity`. Todos com `within: P1D`, e os comentários do cabeçalho atualizados (sem "não carrega ainda").
- [x] 4.2 Estender `expected_techniques` para `T1530` e `T1485` com os grupos novos. Testes em `tests/test_scenario.py` para os cenários da spec (leituras da madrugada, exclusões da worker, rotina fora da janela).
- [x] 4.3 Regravar os casos de `T1530` e `T1485` em `cases/` pelo portal, numa cópia do projeto, e conferir que passam na suíte de casos.

## 5. Mapa, documentação e verificação

- [x] 5.1 Mapa de cobertura (`docs/attack-coverage/coverage.yaml`):
  - marcar `data_access_logs` como dado carregado;
  - rever a classificação de `T1530` e `T1485`, e das técnicas que só esperavam esse dado;
  - regerar `docs/cobertura-attack.md`;
  - estender `tests/test_attack_coverage.py`;
  - conferir com `.venv/bin/python -m context.attack_coverage --check`.
- [x] 5.2 Roteiro de investigação: os acessos de fato nos padrões, e onde eles ficam (Elasticsearch, fora do grafo). Roadmap: R22 em andamento e depois concluído.
- [x] 5.3 Rodar as suítes: projeto, COGL, `refdocs --check`, validação da ontologia, conferência do mapa, `tsc` e interface.
  - Resultado (2026-12-04): projeto com 427 testes (17 pulados), COGL com 193 e interface com 17 (1 pulado). Na primeira rodada falharam `test_migrate` e `test_ontology_and_generator`, que listam os tipos de fato; os dois foram corrigidos e passam. Também passam o `refdocs --check`, a validação da ontologia, a conferência do mapa, o `tsc` e o `openspec validate --strict`.
