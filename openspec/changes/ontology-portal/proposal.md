# Proposal

## Why

A descoberta de ontologia (change `ontology-discovery`, já arquivada) gera propostas de ontologia e permite testá-las e aprová-las, mas só pelo terminal e lendo YAML. Para decidir se uma ontologia é boa, quem revisa precisa ver o grafo, ver o caminho que a investigação percorreu e comparar o resultado com e sem a proposta. Isso não cabe num terminal, e quem revisa não é necessariamente quem programa.

## What Changes

- **Portal web com login.** O login é por OIDC num Keycloak local durante o spike, e dá para trocar pelo SSO da empresa sem mudar o portal. Há três papéis: leitor, testador e aprovador. Toda ação que altera algo fica registrada com quem fez.
- **Visualização do grafo e da ontologia:**
  - explorar a vizinhança de uma entidade, com a fonte e a vigência de cada aresta;
  - executar um padrão e ver a travessia salto a salto, com as arestas de uma proposta em teste destacadas;
  - fazer consultas Cypher livres somente leitura, com limites;
  - navegar pela ontologia vigente e pelo seu histórico de versões.
- **Revisão de propostas.** O portal lista as propostas autodescobertas em ordem de impacto e mostra a evidência e o diff de cada uma. Também permite pôr uma proposta em teste, aprovar e rejeitar, usando as funções de biblioteca da descoberta (`discovery.decision` e `discovery.trial`). A aprovação grava direto e já vale, com commit automático no git em nome de quem aprovou.
- **Testes de ontologia em três níveis:**
  - **Casos com gabarito.** Uma investigação conferida vira um caso salvo no git; rodar o caso dá "passou" ou "falhou", com e sem a proposta.
  - **Julgamento humano.** Quem revisa vê o antes e depois lado a lado e marca "faz sentido" ou "não faz", com um comentário guardado na proposta.
  - **Agente com LLM.** O Claude, pela API e com tool use, responde à pergunta do caso usando as mesmas ferramentas, com e sem a proposta, e os dois planos aparecem lado a lado.
- **Editor COGL no navegador.** A ontologia e os padrões podem ser editados no portal, com a ajuda do servidor de linguagem do pacote `cogl`: erros na hora, lint, autocomplete, documentação ao passar o mouse e ir para a definição. Salvar não grava direto: cria uma proposta de edição, que passa pelo mesmo teste, pelos mesmos casos e pela mesma aprovação das propostas da descoberta. Os adaptadores só abrem para leitura.
- **Proteção da aprovação.** Como um aprovador basta e a mudança vale na hora, o portal recusa a aprovação enquanto algum caso com gabarito falhar com a proposta. A recusa só é contornada com uma justificativa, que fica registrada.

Fora do escopo:

- O servidor MCP do agente de resposta a incidentes. Ele usará a mesma camada de API, numa change própria.
- Implantação fora da máquina local.
- SSO real da empresa.
- Gravar direto na ontologia pelo editor: toda mudança vem de uma proposta.
- Editar adaptadores pelo editor: eles mudam só pelas propostas da descoberta.

## Capabilities

### New Capabilities

- `portal-access`: login por OIDC, papéis e o que cada um pode fazer, sessão e registro de auditoria das ações.
- `graph-visualization`: vizinhança de entidades, travessia de padrão salto a salto, Cypher somente leitura com limites, e visualização da ontologia vigente e do histórico.
- `ontology-tests`: casos de teste criados a partir de uma investigação, execução com e sem proposta, comparação, julgamento humano e execução do agente com LLM.
- `proposal-review`: lista, evidência, diff, teste, aprovação e rejeição de propostas pelo portal, com bloqueio por caso falhando.
- `ontology-editor`: editor da ontologia e dos padrões no navegador, ligado ao servidor de linguagem da COGL, que salva como proposta de edição.

### Modified Capabilities

- `ontology-proposals`: ganha a espécie de proposta `edit`, para as edições manuais feitas pelo editor.

## Impact

- **Código novo:**
  - `portal/api/` (FastAPI), que reaproveita `context/`, `discovery/` e o pacote `cogl`;
  - `portal/web/` (React com Cytoscape.js e o editor Monaco ligado ao servidor de linguagem por um cliente LSP pequeno);
  - `discovery/edit.py`, com a criação, o teste e a aprovação das propostas de edição;
  - `cases/`, com os casos de teste em YAML versionados no git;
  - a configuração do realm do Keycloak.
- **Ambiente:** o `docker-compose.yml` ganha o Keycloak, acessível só em `127.0.0.1`. O `.env` ganha as variáveis do Keycloak, das contas de teste geradas e da chave da API da Anthropic.
- **Dependências novas:**
  - em Python: FastAPI, Uvicorn, uma biblioteca de validação de JWT e o SDK da Anthropic;
  - no front: Node para o build, React, Cytoscape.js, Monaco e uma biblioteca cliente OIDC.
- **Dados enviados para fora:** o teste com agente envia à API da Anthropic o resultado das ferramentas. No spike os dados são sintéticos. Com dados reais, isso exige aval de segurança antes de ser ligado.
- **Código existente alterado:** o parâmetro `ontology` em `context.investigate.investigate` e a espécie `edit` na gramática das propostas e nas funções de decisão e de teste.
- **Usa o que já existe:** as funções de decisão e de teste da descoberta, o parâmetro `proposal` nas ferramentas, o auxiliar de commit `context/git.py` e o pacote `cogl` (modelo, checagens, lint, verificador, `compare`, servidor de linguagem e documentação).
