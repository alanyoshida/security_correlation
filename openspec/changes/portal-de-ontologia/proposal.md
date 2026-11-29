# Proposal

## Why

A change `descoberta-de-ontologia` gera propostas de ontologia e permite testá-las e aprová-las, mas só pelo terminal e lendo YAML. Para decidir se uma ontologia é boa, quem revisa precisa ver o grafo, ver o caminho que a investigação percorreu e comparar o resultado com e sem a proposta. Isso não cabe num terminal, e quem revisa não é necessariamente quem programa.

## What Changes

- **Portal web com login.** O login é por OIDC num Keycloak local durante o spike, e dá para trocar pelo SSO da empresa sem mudar o portal. Há três papéis: leitor, testador e aprovador. Toda ação que altera algo fica registrada com quem fez.
- **Visualização do grafo e da ontologia:**
  - explorar a vizinhança de uma entidade, com a fonte e a vigência de cada aresta;
  - executar um padrão e ver a travessia salto a salto, com as arestas de uma proposta em teste destacadas;
  - fazer consultas Cypher livres somente leitura, com limites;
  - navegar pela ontologia vigente e pelo seu histórico de versões.
- **Revisão de propostas.** O portal lista as propostas autodescobertas em ordem de impacto e mostra a evidência e o diff de cada uma. Também permite pôr uma proposta em teste, aprovar e rejeitar, usando as funções de biblioteca da change de descoberta. A aprovação grava direto e já vale, com commit automático no git em nome de quem aprovou.
- **Testes de ontologia em três níveis:**
  - **Casos com gabarito.** Uma investigação conferida vira um caso salvo no git; rodar o caso dá "passou" ou "falhou", com e sem a proposta.
  - **Julgamento humano.** Quem revisa vê o antes e depois lado a lado e marca "faz sentido" ou "não faz", com um comentário guardado na proposta.
  - **Agente com LLM.** O Claude, pela API e com tool use, responde à pergunta do caso usando as mesmas ferramentas, com e sem a proposta, e os dois planos aparecem lado a lado.
- **Proteção da aprovação.** Como um aprovador basta e a mudança vale na hora, o portal recusa a aprovação enquanto algum caso com gabarito falhar com a proposta. A recusa só é contornada com uma justificativa, que fica registrada.

Fora do escopo:

- O servidor MCP do agente de resposta a incidentes. Ele usará a mesma camada de API, numa change própria.
- Implantação fora da máquina local.
- SSO real da empresa.
- Edição manual da ontologia pelo portal: toda mudança vem de uma proposta.

## Capabilities

### New Capabilities

- `portal-acesso`: login por OIDC, papéis e o que cada um pode fazer, sessão e registro de auditoria das ações.
- `visualizacao-do-grafo`: vizinhança de entidades, travessia de padrão salto a salto, Cypher somente leitura com limites, e visualização da ontologia vigente e do histórico.
- `testes-de-ontologia`: casos de teste criados a partir de uma investigação, execução com e sem proposta, comparação, julgamento humano e execução do agente com LLM.
- `revisao-de-propostas`: lista, evidência, diff, teste, aprovação e rejeição de propostas pelo portal, com bloqueio por caso falhando.

### Modified Capabilities

Nenhuma. As capacidades da change `descoberta-de-ontologia` são usadas como estão.

## Impact

- **Código novo:**
  - `portal/api/` (FastAPI), que reaproveita `contexto/` e `descoberta/`;
  - `portal/web/` (React com Cytoscape.js);
  - `casos/`, com os casos de teste em YAML versionados no git;
  - a configuração do realm do Keycloak.
- **Ambiente:** o `docker-compose.yml` ganha o Keycloak, acessível só em `127.0.0.1`. O `.env` ganha as variáveis do Keycloak, das contas de teste geradas e da chave da API da Anthropic.
- **Dependências novas:**
  - em Python: FastAPI, Uvicorn, uma biblioteca de validação de JWT e o SDK da Anthropic;
  - no front: Node para o build, React, Cytoscape.js e uma biblioteca cliente OIDC.
- **Dados enviados para fora:** o teste com agente envia à API da Anthropic o resultado das ferramentas. No spike os dados são sintéticos. Com dados reais, isso exige aval de segurança antes de ser ligado.
- **Depende de** `descoberta-de-ontologia` implementada: as funções de decisão, o teste isolado e o parâmetro `proposta` nas ferramentas.
