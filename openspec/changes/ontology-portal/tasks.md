# Tasks

A descoberta (`ontology-discovery`) e o pacote `cogl` já estão implementados e arquivados. O código usa a `.venv` da raiz e as suítes de hoje: 145 testes do projeto (`tests/`) e 184 do pacote (`cogl/tests/`).

## 1. Ambiente e verificações iniciais

- [x] 1.1 Verificar com um script em `portal/checks/` que, no Neo4j 5.26 community, o driver oficial `neo4j` em sessão `READ` recusa `CREATE`, `MERGE`, `SET` e `DELETE`, e que o `timeout` por consulta interrompe uma consulta longa; registrar o resultado em `docs/portal.md` e, se a escrita não for recusada, parar e rever a spec `graph-visualization`
- [x] 1.2 Acrescentar o Keycloak 26 ao `docker-compose.yml` em `127.0.0.1:8080`, com o realm `context-graph` de `portal/keycloak/realm.json` importado na subida (cliente `portal-web` com PKCE, papéis `reader`, `tester` e `approver`, mapper de nome e e-mail); verificar que o realm aparece e que o endpoint de JWKS responde
- [x] 1.3 Escrever `portal/keycloak/create_users.py`, que cria um usuário de teste por papel com senha gerada gravada no `.env`, e acrescentar os nomes das variáveis ao `.env.example`; verificar que um token obtido para cada usuário traz o papel certo em `realm_access.roles` e que nenhuma senha aparece em `git status` nem na saída do script
- [x] 1.4 Criar `portal/requirements.txt` (FastAPI, Uvicorn, PyJWT com criptografia, driver `neo4j`, SDK da Anthropic, `websockets`, e o pacote `cogl` editável com o extra `lsp`) e o projeto `portal/web/` (Vite, React, TypeScript, Cytoscape.js, Monaco, `oidc-client-ts`) com lockfile, e as configurações `portal-api` e `portal-web` em `.claude/launch.json`; verificar que os dois sobem e que `/api/health` responde pelo proxy do Vite

## 2. API: acesso e auditoria

- [x] 2.1 Implementar a validação do token (emissor, audiência, expiração, assinatura pelo JWKS em cache) e a dependência de papel cumulativo; verificar com testes unitários, usando tokens assinados por uma chave gerada no teste, que token ausente, expirado ou de outro emissor dá 401 e papel insuficiente dá 403
- [x] 2.2 Implementar a auditoria no índice `portal-audit` (`person`, `role`, `action`, `target`, `params`, `result` com `ok`, `refused` ou `error`, `at`, `commit`), gravada por toda ação que altera estado, por toda consulta Cypher e por toda recusa; verificar com teste de integração que uma ação recusada e uma aceita geram registros com pessoa, ação, alvo e resultado
- [x] 2.3 Garantir que o autor das decisões vem do token, no formato `Nome <e-mail>` que `context.git.AUTHOR` aceita, sem campo de autor nas requisições; verificar com teste que um campo de autor enviado na requisição é ignorado e que o autor gravado é o do token

## 3. API: grafo e ontologia

- [x] 3.1 Acrescentar o parâmetro `proposal` a `context.investigate.investigate`, repassado às ferramentas (feito na change `ontology-discovery`)
- [x] 3.2 Acrescentar a `context.investigate.investigate` o parâmetro `ontology`, com o diretório da ontologia a usar (padrão `ontology/`), repassado ao modelo e ao padrão; verificar que as suítes do projeto e do `cogl` continuam passando e que, com uma cópia da ontologia cujo padrão T1071 perde um salto, a travessia do cenário do IP perde esse salto
- [x] 3.3 Implementar os endpoints de busca de entidade e vizinhança, com limite de vizinhos, filtro por relação e o parâmetro `proposal`; verificar com teste de integração que expandir `api-checkout` traz cluster, imagem, escopo e endereços com fonte e vigência, e que arestas `in_trial` só aparecem com a proposta informada
- [x] 3.4 Implementar o endpoint de travessia, que devolve os saltos em ordem com relação, nós e consultas, e devolve os candidatos quando o observável é ambíguo; verificar com teste que o cenário do IP devolve os saltos do gabarito e que sem rede o IP devolve os dois candidatos
- [x] 3.5 Implementar o endpoint de Cypher somente leitura (P4), com lista de permissão de procedimentos, limite de tempo e de linhas e auditoria; verificar com testes que uma consulta de leitura responde, que escrita e procedimento fora da lista são recusados sem mudar o grafo, e que o limite de linhas é aplicado
- [x] 3.6 Implementar os endpoints da ontologia vigente, lida por `cogl.model` (tipos com hierarquia, relações, padrões), do histórico de versões com proposta, aprovador e commit, e dos defeitos do grafo por `cogl.verify`; verificar com teste sobre uma cópia que uma versão aprovada aparece no histórico e que os defeitos batem com os de `python -m context.verify`

## 4. API: propostas

- [x] 4.1 Implementar os endpoints de lista (ordem de impacto, filtros) e detalhe (diff, evidência, impacto, dependências, julgamentos, últimos testes); verificar com teste que a ordem bate com a da biblioteca e que uma proposta inválida traz o erro do validador
- [x] 4.2 Implementar os trabalhos em segundo plano (P8, com `job_id` e estados `running`, `ok`, `error` e `interrupted`) e os endpoints de pôr em teste e descartar teste, chamando `discovery.trial`; verificar com teste de integração que o estado do trabalho vai de `running` a `ok` e que a proposta aparece como em teste
- [x] 4.3 Implementar o endpoint de aprovação, que exige o papel aprovador, o nome final para relação nova, os casos rodados na versão vigente (P5) e justificativa quando algum caso falhou, e chama `discovery.decision.approve`; verificar com testes que cada uma das recusas da spec `proposal-review` acontece sem alterar nada, e que a aprovação aceita devolve o commit e o resultado do reprocessamento
- [x] 4.4 Implementar o endpoint de rejeição com motivo obrigatório, chamando `discovery.decision.reject`; verificar com teste de integração que os dados em teste somem e o commit é devolvido

## 5. API: testes de ontologia

- [x] 5.1 Escrever a gramática dos casos (`portal/grammar/case.schema.yaml`) e o endpoint "salvar como caso", que grava `cases/<id>.yaml` a partir de uma travessia com `context/git.py`, aceitando a retirada de nós do esperado; verificar com teste num repositório temporário que o arquivo passa na gramática e que o commit é criado com o autor do token
- [x] 5.2 Implementar a execução de caso com e sem proposta e a comparação por salto e por fatos (P6), gravando a execução em `portal-tests` com a versão vigente; verificar com testes que a proposta que recria `USES_IDENTITY` faz os saltos de identidade e alcance passarem de vazios a preenchidos, que um ID esperado que some reprova o caso, e que um ID a mais não reprova
- [x] 5.3 Implementar o julgamento humano, gravado na lista `judgments` da proposta com commit, com quem julgou e a versão; verificar com teste que o julgamento aparece no detalhe da proposta e que o arquivo continua passando na gramática das propostas
- [x] 5.4 Implementar o agente (P7) com o SDK da Anthropic, seguindo a referência atual da API da Claude, com as três ferramentas somente leitura (`resolve_observable`, `traverse`, `search_facts`), a proposta fixada no servidor, `claude-opus-5-5` como modelo padrão, os limites de rodadas e de tempo e a transcrição gravada; verificar com teste unitário usando um cliente falso que o agente só chama as três ferramentas, que a proposta não é argumento de ferramenta e que sem chave a função responde como desligada
- [x] 5.5 Rodar uma vez o agente de verdade no cenário do IP, com e sem a proposta que recria `USES_IDENTITY`, e registrar em `docs/portal.md` as duas respostas resumidas, o número de rodadas e o uso de tokens; verificar que só a execução com a proposta cita a identidade e o alcance

## 6. Editor e proposta de edição

- [x] 6.1 Acrescentar a espécie `edit` (prefixo `edt`, `source: manual`, `diff` com o texto novo dos arquivos e `base`) à gramática `discovery/grammar/proposal.schema.yaml` e escrever `discovery/edit.py` com `create_edit`, que recusa edição com erro das duas camadas ou que toca um adaptador, e monta a evidência com o diff de texto, `cogl.lint.lint_folder` e `cogl.cli.compare` sobre o grafo atual; verificar com testes numa cópia que uma edição válida vira `proposals/pending/edt-<hash>.yaml` passando na gramática, que a mesma edição dá o mesmo ID, e que uma edição inválida não cria arquivo
- [x] 6.2 Ligar a espécie `edit` em `discovery.trial` (marca em teste sem gravar dados `in_trial`) e em `discovery.decision.approve` (recusa com `base` desatualizada, confere a pasta inteira com `cogl.checks.validate_folder`, grava os arquivos, sobe a versão, registra o histórico, faz o commit e não reprocessa fontes, avisando quando a edição muda `key` ou `storage`); fazer as ferramentas e `investigate` usarem a ontologia editada quando recebem o ID de uma proposta de edição; verificar com testes numa cópia cada recusa da spec `ontology-editor`, a aprovação aceita com o commit, e que o comando `python -m discovery` também lista e decide a proposta de edição
- [x] 6.3 Implementar a ponte `/api/lsp` (P11): WebSocket com o token na primeira mensagem, pasta temporária com a cópia de `ontology/`, processo `python -m cogl.lsp` com `docsUrl` apontando para `/api/docs/cogl/`, enquadramento `Content-Length`, no máximo 4 sessões e encerramento após 10 minutos parada; servir o site do `cogl` gerado por `mkdocs build` em `/api/docs/cogl/`; verificar com teste de integração que um cliente que abre `ontology.yaml` com `storge: graph` recebe o diagnóstico, que sem token a conexão é fechada, que a quinta sessão é recusada e que a pasta temporária some ao fechar
- [x] 6.4 Implementar o endpoint "salvar como proposta", que exige o papel testador e um resumo, chama `discovery.edit.create_edit` com o autor do token e registra na auditoria; verificar com teste que o leitor recebe 403 sem criar arquivo e que o testador recebe o ID da proposta criada

## 7. Front

- [x] 7.1 Implementar o login com `oidc-client-ts`, a barra com a pessoa e os papéis, e o esconder ou desligar ações conforme o papel; verificar no navegador do app, com os três usuários de teste, que cada um vê só as ações do seu papel
- [x] 7.2 Implementar o componente de grafo em Cytoscape.js (arestas definitivas sólidas e em teste tracejadas, painel com fonte, vigência, regra e proposta da aresta) e a tela Grafo, com busca, expansão e escolha de proposta; verificar no navegador expandindo `api-checkout` com e sem uma proposta em teste
- [x] 7.3 Implementar a tela Travessia, com o formulário, a escolha entre candidatos ambíguos, o avançar e voltar de salto e o botão "salvar como caso"; verificar no navegador o cenário do IP salto a salto e a criação de um caso
- [x] 7.4 Implementar as telas Cypher e Ontologia (com o histórico e os defeitos do grafo); verificar no navegador uma consulta de leitura, a recusa de uma escrita com mensagem clara, o histórico de versões e a lista de defeitos
- [x] 7.5 Implementar a tela Editor com Monaco e um cliente LSP pequeno (abrir e mudar documento, diagnósticos, autocomplete, hover, definição) ligados a `/api/lsp`, adaptadores só para leitura, modo só leitura para o leitor e o botão "salvar como proposta" com o resumo; verificar no navegador o erro de `storge`, o autocomplete de um tipo novo num padrão, o link do hover abrindo a referência no portal e a criação de uma proposta `edt-`
- [x] 7.6 Implementar as telas Propostas e detalhe, com diff, evidência, testes, julgamentos e as ações de pôr em teste, aprovar (pedindo o nome da relação e a justificativa quando preciso) e rejeitar, acompanhando os trabalhos em segundo plano, também para as propostas de edição; verificar no navegador cada recusa das specs `proposal-review` e `ontology-editor`
- [x] 7.7 Implementar as telas Casos (execução e comparação lado a lado, com julgamento) e Agente (respostas lado a lado e chamadas de ferramenta); verificar no navegador a comparação do cenário do IP com e sem a proposta, e o agente desligado quando falta a chave

## 8. Ponta a ponta e documentação

- [x] 8.1 Documentar em `docs/portal.md` como subir o Keycloak, criar os usuários, subir a API e o front, o que cada papel faz, os limites do Cypher livre, o editor e a proposta de edição, e o aviso sobre o envio de dados ao LLM; verificar que os comandos funcionam como escritos
- [x] 8.2 Percorrer o ciclo inteiro só pelo portal, com os usuários de teste:
  - o testador põe em teste as propostas da `source_x`, compara, julga e roda os casos;
  - o aprovador tenta aprovar com um caso falhando sem justificativa e é recusado;
  - o aprovador aprova com os casos passando;
  - a investigação sem proposta passa a enxergar a relação nova;
  - o testador edita a ontologia no editor, salva como proposta e roda os casos com ela;
  - o aprovador aprova a edição, e a tela Ontologia mostra a versão nova.

  Verificar o resultado pelos commits gerados, pelos registros de auditoria e pela travessia, e registrar o percurso e os problemas encontrados em `docs/spike/descobertas.md`.

## Workflow follow-up

- Arquivar a change depois da revisão do percurso ponta a ponta.
- Antes de ligar o teste com agente para dados reais, obter o aval de segurança sobre o envio de dados à API da Anthropic.
