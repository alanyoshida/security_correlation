# Tasks

## 1. Conferência da entrega no laço do agente

- [x] 1.1 Acrescentar a `run_agent` (`portal/api/agent.py`) o parâmetro opcional `check_delivery(delivery) -> problems`. Com problemas, o `tool_result` da entrega volta como erro com a lista e o laço segue; sem eles, encerra como hoje. Conta as entregas e para em `delivery_limit`. Verificar com testes novos em `tests/test_portal_agent.py` (entrega recusada e corrigida; limite de entregas) e com os testes atuais passando sem mudança.

## 2. Núcleo do assistente (sem bases)

- [x] 2.1 Criar `portal/api/cypher_assistant.py` com `CYPHER_SYSTEM` (regras do design D4), as ferramentas estritas `check_query` e `propose_query`, e o objeto de ferramentas que atende o `check_query` com `screen_query` e `check_names` contra `type_names` e `relationship_names` da ontologia vigente. Verificar com testes unitários: nome errado volta com a sugestão (`ACCESS` → `ACCESSES`), `LOAD CSV` volta recusado, consulta boa volta sem problemas.
- [x] 2.2 Escrever `assist_work(...)`: monta o sistema (regras + `guide()` com `cache_control`) e a mensagem (pergunta, e no refinamento a consulta anterior e o erro), roda o laço com os limites do D3 (3 entregas, 5 rodadas, 45 s) e monta a resposta com `status`, `query`, `explanation`, `assumptions`, `types`, `relationships`, `outside`, `problems`, `stop`, `model`, `rounds`, `usage` e `seconds`. Verificar com testes que usam o `FakeClient` roteirizado, um para cada status: `delivered`, `outside_graph`, `unchecked` e `incomplete`.

## 3. Endpoint, papel e auditoria

- [x] 3.1 Criar `POST /api/cypher/assist` com o papel `tester`, o corpo com `extra="forbid"` (`question` de 1 a 2.000 caracteres; `previous` com `query` e `error`) e a recusa 503 quando `agent_settings()` está desligado. Registrar o roteador em `portal/api/app.py`. Verificar com testes de API (`tests/portal_support.py`): leitor recebe 403 e o modelo não é chamado; sem chave, 503; pergunta vazia ou longa, 422; campo `rows` no corpo, 422.
- [x] 3.2 Registrar cada pedido e cada recusa na auditoria, com `action="cypher_assist"`, a pergunta cortada como alvo, a consulta entregue e os parâmetros do D6. Verificar com um teste que lê o registro depois de um pedido entregue e depois de uma recusa por papel.
- [x] 3.3 Provar que o assistente não toca nas bases: no teste do endpoint, `neo4j()`, `new_graph()` e `new_facts()` falham se forem chamados. Provar também que a requisição ao modelo leva o guia e a pergunta e nenhum resultado, conferindo as requisições guardadas pelo cliente falso.

## 4. Respostas gravadas

- [x] 4.1 Criar `tests/record_cypher_assistant.py` (`python -m tests.record_cypher_assistant`). Com a chave e as bases sintéticas, ele roda os casos do D8 e grava em `tests/data/cypher_assistant/<caso>.json` as respostas da API e os tipos e relações da consulta entregue. Recusa rodar sem a chave e diz por quê. Verificar rodando o script uma vez e conferindo os quatro arquivos.
- [x] 4.2 Criar o `ReplayClient` e `tests/test_cypher_assistant.py`, com os quatro casos gravados e os roteirizados do D8 passando pelo endpoint. Cada teste confere a resposta, as requisições enviadas e que as bases não foram tocadas. Quando um nome gravado não existe mais na ontologia, o teste falha com a instrução de regravar. Verificar com `.venv/bin/python -m unittest tests.test_cypher_assistant` sem `ANTHROPIC_API_KEY` no ambiente.

## 5. Teste ao vivo

- [x] 5.1 Criar `tests/test_cypher_assistant_live.py` com até 5 perguntas de referência sobre o cenário sintético. Cada pergunta tem os rótulos e as relações esperados e uma entidade que precisa aparecer. O teste executa a consulta entregue com `run_read_only` e se pula com motivo sem `ANTHROPIC_API_KEY` ou sem `stores_ready()`. Verificar rodando com e sem a chave: com ela passa, sem ela aparece como pulado.

## 6. Tela Cypher

- [x] 6.1 Em `portal/web/src/screens/CypherScreen.tsx`, acrescentar acima do editor o campo da pergunta, os botões "Gerar consulta" e "Refinar", o "Desfazer", e o painel com a explicação, as suposições, os tipos e relações usados, o aviso de `unchecked` e a mensagem de `outside_graph` com o link para Investigar. Acrescentar também o aviso de que a pergunta vai para a API da Anthropic. Verificar com `npm run build` e no navegador, com o portal de pé: gerar, revisar, executar, ver "N de M" numa consulta grande e confirmar que nada roda antes do clique.
- [x] 6.2 Ler `GET /api/agent/status` e, desligado, desabilitar o campo com o motivo, mantendo Executar. Verificar no navegador com o portal sem `ANTHROPIC_API_KEY`. (Conferido num navegador de teste com o `/api/agent/status` respondendo desligado, porque o `.env` desta máquina tem a chave: o campo e os botões ficam desabilitados com o motivo, e Executar funciona.)
- [x] 6.3 Acrescentar a `tests/test_portal_ui.py` um teste de que o testador vê o campo da pergunta na tela Cypher e o leitor não vê a tela. Verificar rodando o teste com o portal e o Keycloak de pé; sem eles, ele se pula.

## 7. Documentação

- [x] 7.1 Descrever o assistente em `docs/portal.md`, na seção da tela Cypher: o que ele faz, que nada roda sozinho, o que vai ao modelo, o papel e como regravar as respostas dos testes. Verificar relendo a seção contra as specs da change.

## Workflow follow-up

- Passar o R28 para "em andamento" no `docs/roadmap.md` ao começar o `/opsx:apply`, e para "concluído", com a data, só depois do `/opsx:archive`.
