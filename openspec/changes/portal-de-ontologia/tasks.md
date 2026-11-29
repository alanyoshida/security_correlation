# Tasks

Esta change só começa depois que `descoberta-de-ontologia` estiver implementada (ver `design.md`, Migration Plan).

## 1. Ambiente e verificações iniciais

- [ ] 1.1 Verificar com um script em `portal/verificacoes/` que, no Neo4j 5.26 community, o driver oficial `neo4j` em sessão `READ` recusa `CREATE`, `MERGE`, `SET` e `DELETE`, e que o `timeout` por consulta interrompe uma consulta longa; registrar o resultado em `docs/portal.md` e, se a escrita não for recusada, parar e rever a spec `visualizacao-do-grafo`
- [ ] 1.2 Acrescentar o Keycloak 26 ao `docker-compose.yml` em `127.0.0.1:8080`, com o realm `portal/keycloak/realm.json` importado na subida (cliente `portal-web` com PKCE, papéis `leitor`, `testador` e `aprovador`, mapper de nome e e-mail); verificar que o realm aparece e que o endpoint de JWKS responde
- [ ] 1.3 Escrever `portal/keycloak/criar_usuarios.py`, que cria um usuário de teste por papel com senha gerada gravada no `.env`, e acrescentar os nomes das variáveis ao `.env.example`; verificar que um token obtido para cada usuário traz o papel certo em `realm_access.roles` e que nenhuma senha aparece em `git status` nem na saída do script
- [ ] 1.4 Criar `portal/requirements.txt` (FastAPI, Uvicorn, PyJWT com criptografia, driver `neo4j`, SDK da Anthropic) e o projeto `portal/web/` (Vite, React, TypeScript, Cytoscape.js, `oidc-client-ts`) com lockfile, e as configurações `portal-api` e `portal-web` em `.claude/launch.json`; verificar que os dois sobem e que `/api/saude` responde pelo proxy do Vite

## 2. API: acesso e auditoria

- [ ] 2.1 Implementar a validação do token (emissor, audiência, expiração, assinatura pelo JWKS em cache) e a dependência de papel cumulativo; verificar com testes unitários, usando tokens assinados por uma chave gerada no teste, que token ausente, expirado ou de outro emissor dá 401 e papel insuficiente dá 403
- [ ] 2.2 Implementar a auditoria no índice `auditoria-portal`, gravada por toda ação que altera estado, por toda consulta Cypher e por toda recusa; verificar com teste de integração que uma ação recusada e uma aceita geram registros com pessoa, ação, alvo e resultado
- [ ] 2.3 Garantir que o autor das decisões vem do token, sem campo de autor nas requisições; verificar com teste que um campo de autor enviado na requisição é ignorado e que o autor gravado é o do token

## 3. API: grafo e ontologia

- [ ] 3.1 Acrescentar o parâmetro `proposta` a `contexto.investigar.investigar`, repassado às ferramentas; verificar que os 47 testes do spike e os da descoberta continuam passando
- [ ] 3.2 Implementar os endpoints de busca de entidade e vizinhança, com limite de vizinhos, filtro por relação e o parâmetro `proposta`; verificar com teste de integração que expandir `api-checkout` traz cluster, imagem, escopo e endereços com fonte e vigência, e que arestas `em_teste` só aparecem com a proposta informada
- [ ] 3.3 Implementar o endpoint de travessia, que devolve os saltos em ordem com relação, nós e consultas, e devolve os candidatos quando o observável é ambíguo; verificar com teste que o cenário do IP devolve os saltos do gabarito e que sem rede o IP devolve os dois candidatos
- [ ] 3.4 Implementar o endpoint de Cypher somente leitura (P4), com lista de permissão de procedimentos, limite de tempo e de linhas e auditoria; verificar com testes que uma consulta de leitura responde, que escrita e procedimento fora da lista são recusados sem mudar o grafo, e que o limite de linhas é aplicado
- [ ] 3.5 Implementar os endpoints da ontologia vigente (tipos com hierarquia, relações, padrões) e do histórico de versões com proposta, aprovador e commit; verificar com teste sobre uma cópia que uma versão aprovada aparece no histórico

## 4. API: propostas

- [ ] 4.1 Implementar os endpoints de lista (ordem de impacto, filtros) e detalhe (diff, evidência, impacto, dependências, julgamentos, últimos testes); verificar com teste que a ordem bate com a da biblioteca e que uma proposta inválida traz o erro do validador
- [ ] 4.2 Implementar os trabalhos em segundo plano (P8) e os endpoints de pôr em teste e descartar teste, chamando `descoberta.teste`; verificar com teste de integração que o estado do trabalho vai de `rodando` a `ok` e que a proposta aparece como em teste
- [ ] 4.3 Implementar o endpoint de aprovação, que exige o papel aprovador, o nome final para relação nova, os casos rodados na versão vigente (P5) e justificativa quando algum caso falhou, e chama `descoberta.decisao.aprovar`; verificar com testes que cada uma das recusas da spec `revisao-de-propostas` acontece sem alterar nada, e que a aprovação aceita devolve o commit e o resultado do reprocessamento
- [ ] 4.4 Implementar o endpoint de rejeição com motivo obrigatório; verificar com teste de integração que os dados em teste somem e o commit é devolvido

## 5. API: testes de ontologia

- [ ] 5.1 Extrair o auxiliar de commit da descoberta para `contexto/git.py` e implementar o endpoint "salvar como caso", que grava `casos/<id>.yaml` a partir de uma travessia, aceitando a retirada de nós do esperado; verificar com teste num repositório temporário que o arquivo e o commit são criados com o autor do token
- [ ] 5.2 Implementar a execução de caso com e sem proposta e a comparação por salto e por fatos (P6), gravando a execução em `testes-portal` com a versão vigente; verificar com testes que a proposta que recria `USA_IDENTIDADE` faz os saltos de identidade e alcance passarem de vazios a preenchidos, que um ID esperado que some reprova o caso, e que um ID a mais não reprova
- [ ] 5.3 Implementar o julgamento humano, gravado na proposta com commit, com quem julgou e a versão; verificar com teste que o julgamento aparece no detalhe da proposta
- [ ] 5.4 Implementar o agente (P7) com o SDK da Anthropic, seguindo a referência atual da API da Claude, com as três ferramentas somente leitura, a proposta fixada no servidor, os limites de rodadas e de tempo e a transcrição gravada; verificar com teste unitário usando um cliente falso que o agente só chama as três ferramentas, que a proposta não é argumento de ferramenta e que sem chave a função responde como desligada
- [ ] 5.5 Rodar uma vez o agente de verdade no cenário do IP, com e sem a proposta que recria `USA_IDENTIDADE`, e registrar em `docs/portal.md` as duas respostas resumidas, o número de rodadas e o uso de tokens; verificar que só a execução com a proposta cita a identidade e o alcance

## 6. Front

- [ ] 6.1 Implementar o login com `oidc-client-ts`, a barra com a pessoa e os papéis, e o esconder ou desligar ações conforme o papel; verificar no navegador do app, com os três usuários de teste, que cada um vê só as ações do seu papel
- [ ] 6.2 Implementar o componente de grafo em Cytoscape.js (arestas definitivas sólidas e em teste tracejadas, painel com fonte, vigência, regra e proposta da aresta) e a tela Grafo, com busca, expansão e escolha de proposta; verificar no navegador expandindo `api-checkout` com e sem uma proposta em teste
- [ ] 6.3 Implementar a tela Travessia, com o formulário, a escolha entre candidatos ambíguos, o avançar e voltar de salto e o botão "salvar como caso"; verificar no navegador o cenário do IP salto a salto e a criação de um caso
- [ ] 6.4 Implementar as telas Cypher e Ontologia; verificar no navegador uma consulta de leitura, a recusa de uma escrita com mensagem clara e o histórico de versões
- [ ] 6.5 Implementar as telas Propostas e detalhe, com diff, evidência, testes, julgamentos e as ações de pôr em teste, aprovar (pedindo o nome da relação e a justificativa quando preciso) e rejeitar, acompanhando os trabalhos em segundo plano; verificar no navegador cada recusa da spec `revisao-de-propostas`
- [ ] 6.6 Implementar as telas Casos (execução e comparação lado a lado, com julgamento) e Agente (respostas lado a lado e chamadas de ferramenta); verificar no navegador a comparação do cenário do IP com e sem a proposta, e o agente desligado quando falta a chave

## 7. Ponta a ponta e documentação

- [ ] 7.1 Documentar em `docs/portal.md` como subir o Keycloak, criar os usuários, subir a API e o front, o que cada papel faz, os limites do Cypher livre e o aviso sobre o envio de dados ao LLM; verificar que os comandos funcionam como escritos
- [ ] 7.2 Percorrer o ciclo inteiro só pelo portal, com os usuários de teste:
  - o testador põe em teste as propostas da `fonte_x`, compara, julga e roda os casos;
  - o aprovador tenta aprovar com um caso falhando sem justificativa e é recusado;
  - o aprovador aprova com os casos passando;
  - a investigação sem proposta passa a enxergar a relação nova.

  Verificar o resultado pelo commit gerado, pelos registros de auditoria e pela travessia, e registrar o percurso e os problemas encontrados em `docs/spike/descobertas.md`.

## Workflow follow-up

- Arquivar a change depois da revisão do percurso ponta a ponta.
- Antes de ligar o teste com agente para dados reais, obter o aval de segurança sobre o envio de dados à API da Anthropic.
