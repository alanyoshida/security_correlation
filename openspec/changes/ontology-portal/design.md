# Design

## Context

A motivação está em `proposal.md` e os requisitos nas cinco specs em `specs/`.

Esta change usa o que já existe no projeto:

- **Decisão.** `discovery.decision.approve` e `discovery.decision.reject`, com trava, commit automático (`context/git.py`) e reprocessamento da fonte.
- **Teste isolado.** `discovery.trial.prepare` e `discovery.trial.discard`, que gravam e apagam os dados marcados `in_trial`.
- **Ferramentas de investigação.** `resolve_observable`, `traverse` e `search_facts` em `context/tools.py`, e `context.investigate.investigate`. Todas já aceitam o parâmetro `proposal`.
- **Propostas.** Os arquivos ficam em `proposals/<state>/<id>.yaml`, com a gramática em `discovery/grammar/proposal.schema.yaml` (que já tem a lista `judgments`). O histórico de versões fica em `ontology/history.yaml`.
- **Pacote `cogl/`.** Traz:
  - o modelo resolvido (`cogl.model`) e as checagens (`cogl.checks`);
  - o verificador de grafo (`cogl.verify`, defeitos D01–D18);
  - o servidor de linguagem (`python -m cogl.lsp`, por stdio);
  - o site de documentação (MkDocs, em `cogl/docs/`).
- **Ambiente.**
  - O projeto é Python, com a `.venv` na raiz e clientes HTTP da biblioteca padrão.
  - O Neo4j é a edição community, sem controle de acesso por papel.
  - Os serviços só escutam em `127.0.0.1`, e o `.env` guarda as senhas fora do git.
- **Idioma.** Código, pastas, nomes de campo, valores e mensagens são em inglês. A documentação em `docs/` e o texto destes artefatos ficam em português.

Decisões que o usuário já tomou:

- a aprovação grava direto, com commit automático;
- o isolamento do teste é feito por marcação `in_trial`;
- o login usa um Keycloak local;
- um aprovador basta;
- os testes têm três níveis: gabarito, julgamento humano e agente;
- o LLM é o Claude pela API;
- o portal é feito com FastAPI e React;
- os casos de teste são criados a partir de uma busca;
- depois da aprovação, só a fonte afetada é reprocessada;
- o visualizador tem travessia, vizinhança e Cypher livre;
- o portal tem um editor COGL no navegador, que reaproveita o servidor de linguagem. Salvar no editor cria uma proposta de edição, que passa pelo mesmo teste e pela mesma aprovação das outras.

## Goals / Non-Goals

**Goals:**

- Fazer o ciclo inteiro de uma proposta só pelo portal: ver, pôr em teste, comparar, julgar, rodar os casos e o agente, e aprovar ou rejeitar. Isso vale tanto para as propostas da descoberta quanto para as de edição.
- Garantir que o portal não abra nenhum caminho de escrita no grafo, na ontologia ou nos adaptadores além das funções de decisão e de teste.
- Fazer o portal e o futuro servidor MCP usarem a mesma camada de ferramentas.
- Dar no navegador a mesma ajuda de edição da extensão do VS Code, sem reimplementar a linguagem.

**Non-Goals:**

- Alta disponibilidade, implantação em servidor, HTTPS e SSO real.
- Edição de layout ou estilo do grafo pela pessoa usuária.
- Fila de tarefas durável: os trabalhos longos rodam no processo da API e se perdem se ela reiniciar.
- Editar adaptadores pelo editor. Eles continuam mudando só pelas propostas da descoberta (P11).

## Decisions

### P1. A API é a única porta para os dados

```
 navegador (React, porta 5173)
    |  token OIDC no cabeçalho (HTTP) ou na primeira mensagem (WebSocket)
    v
 portal/api (FastAPI, 127.0.0.1:8010)
    |-- context.tools / context.investigate   (com proposal=)
    |-- discovery.decision / discovery.trial
    |-- cogl.model, cogl.checks, cogl.verify
    |-- portal.api.cypher     (somente leitura, P4)
    |-- portal.api.agent      (P7)
    |-- portal.api.lsp        (ponte para python -m cogl.lsp, P11)
    v
 Neo4j . Elasticsearch . repositório git . Keycloak (JWKS)
```

- **Navegador.** O front nunca fala com o Neo4j, o Elasticsearch nem o git.
- **API.** Os endpoints são finos: validam a entrada e o papel, chamam as funções existentes, registram a auditoria e devolvem JSON.
- **Proxy.** Em desenvolvimento, o Vite encaminha `/api` para a API, inclusive o WebSocket. O CORS fica restrito a `http://127.0.0.1:5173`.

Alternativa considerada: embutir o Neo4j Browser. Foi descartada porque daria acesso total ao banco, já que a edição community não tem papéis.

### P2. Keycloak local com realm versionado e usuários gerados

- **Serviço.** O Keycloak 26 roda em modo `start-dev` no `docker-compose.yml`, em `127.0.0.1:8080`.
- **Realm.** O realm `context-graph` fica em `portal/keycloak/realm.json`, sem nenhum segredo. Ele tem:
  - o cliente público `portal-web`, com Authorization Code e PKCE;
  - os papéis de realm `reader`, `tester` e `approver`;
  - um mapper que põe nome e e-mail no token de acesso.
- **Usuários.** O script `portal/keycloak/create_users.py` cria três usuários de teste, um por papel, com senhas geradas que vão para o `.env`. O `.env.example` só leva os nomes das variáveis.
- **Validação do token na API.** Usa a biblioteca PyJWT com as chaves do JWKS do realm, guardadas em cache. A API confere o emissor, a audiência, a expiração e a assinatura, e lê os papéis de `realm_access.roles`.
- **Hierarquia dos papéis.** Os papéis são cumulativos no portal: aprovador inclui testador, e testador inclui leitor.
- **Autor das decisões.** O autor vem do token, no formato `Nome <e-mail>` que `context.git.AUTHOR` exige.
- **Front.** Usa `oidc-client-ts` e guarda o token em memória e em `sessionStorage`.

Trocar pelo SSO da empresa é mudar o emissor, o cliente e o mapeamento dos papéis na configuração.

### P3. Auditoria num índice do Elasticsearch

- **Onde fica.** No índice `portal-audit`, que só recebe inclusões; a API não tem nenhum endpoint que apague registros.
- **O que guarda.** Cada registro tem:
  - `person`, `role`, `action`, `target` e `params` (resumidos);
  - `result`, que é `ok`, `refused` ou `error`;
  - `at` e, quando houver, `commit`.
- **Cypher livre.** A consulta é gravada inteira.
- **Editor.** Abrir uma sessão do editor e salvar uma proposta de edição geram registros. As teclas digitadas não geram.

Alternativa considerada: um arquivo JSONL. Foi descartada porque o Elasticsearch já está no ambiente e permite buscar.

### P4. Cypher somente leitura pelo driver oficial

A API HTTP usada hoje em `context/stores.py` não deixa escolher o modo da transação. Por isso a consulta livre usa o driver oficial `neo4j` para Python:

- **Modo leitura.** A sessão abre com `default_access_mode=READ`, e o Neo4j recusa escrita em transação de leitura.
- **Limite de tempo.** Cada consulta roda com `timeout` de 10 segundos.
- **Limite de linhas.** São lidas no máximo 1.000 linhas, e o resto é descartado com aviso.
- **Procedimentos.** Uma lista de permissão de procedimentos de leitura (`db.labels`, `db.relationshipTypes`, `db.schema.visualization`) bloqueia qualquer outro `CALL`.
- **Dados em teste.** Arestas `in_trial` aparecem na consulta livre, porque ela é crua. O portal avisa isso na tela.

A primeira tarefa da change confirma, contra o Neo4j 5.26 community, que uma escrita dentro de uma sessão de leitura é recusada. Se não for, a consulta livre sai do escopo e a spec é revista antes de seguir.

### P5. Casos no git, execuções no Elasticsearch

- **Casos.** Ficam em `cases/<id>.yaml`, com uma gramática própria em `portal/grammar/case.schema.yaml`. Os campos são:
  - `id`, `title`, `pattern`, `observable`, `at`, `network` ou `scope`, e `question` (usada pelo agente);
  - `expected`, com os IDs por salto e por fato;
  - `created_by`.

  Cada caso é gravado com o auxiliar de commit `context/git.py`, que a descoberta já usa.
- **Julgamentos.** Entram na lista `judgments` do arquivo da proposta, também com commit.
- **Execuções.** As de casos e as do agente vão para o índice `portal-tests`, porque são volumosas e não precisam de revisão em diff.
- **Versão vigente.** É o hash do diretório `ontology/` no último commit (`git rev-parse HEAD:ontology`). Qualquer aprovação muda esse hash, e com isso o resultado de um caso fica desatualizado sozinho.

### P6. Execução de caso e comparação

Rodar um caso chama `context.investigate.investigate` duas vezes: uma com `proposal=None` e outra com `proposal=<id>`.

Para uma proposta de edição (P11), a segunda execução não usa dados `in_trial`. Ela roda com o modelo e o padrão da ontologia editada. Para isso, `investigate` passa a aceitar um parâmetro `ontology` com o diretório da ontologia a usar; o padrão continua sendo `ontology/`.

A comparação é calculada na API, por salto e por grupo de fatos, e tem quatro partes:

- os IDs sem a proposta;
- os IDs com a proposta;
- os IDs que entraram e os que saíram;
- o número de consultas de cada execução.

O caso passa quando os IDs esperados estão todos presentes. IDs a mais não reprovam o caso.

### P7. Agente com Claude, ferramentas somente leitura e proposta fixada no servidor

- **Chamada.** O agente usa o SDK oficial da Anthropic para Python, na Messages API com tool use.
- **Modelo e chave.** O modelo vem de `ANTHROPIC_MODEL`, com `claude-opus-5-5` como padrão. A chave vem de `ANTHROPIC_API_KEY`; sem ela, a função fica desligada.
- **Ferramentas.** São três, que envolvem as funções de `context/tools.py`:
  - `resolve_observable(type, value, at, network, scope)`;
  - `traverse(pattern, start, at)`;
  - `search_facts(pattern, traversal_id)`.

  Todas são somente leitura. A proposta não é argumento de ferramenta: ela é fixada no servidor para cada execução, então o agente não escolhe o que enxerga. Para uma proposta de edição, o que fica fixado no servidor é a ontologia editada.
- **Limites.** No máximo 15 rodadas de ferramenta e 3 minutos por execução.
- **Prompt.** O prompt de sistema pede o plano de remediação e exige citar só o que as ferramentas devolveram.
- **Registro.** A transcrição completa, com as chamadas, as respostas e o uso de tokens, vai para `portal-tests`.
- **Referência.** A implementação deve seguir a referência atual da API da Claude para tool use e para os IDs de modelo.

### P8. Trabalhos longos como tarefas em segundo plano com consulta de estado

Rodar todos os casos, rodar o agente, pôr em teste e aprovar podem levar segundos ou minutos. Cada uma dessas ações:

- devolve na hora um `job_id`;
- roda numa tarefa em segundo plano do processo da API;
- tem o estado (`running`, `ok`, `error` ou `interrupted`) consultado pelo front a cada 2 segundos.

O resultado final fica no índice `portal-tests` ou na proposta. Se a API reiniciar, os trabalhos em andamento aparecem como `interrupted`, e a ação pode ser repetida.

Alternativa considerada: uma fila durável, com Celery ou RQ. Foi descartada porque traria mais um serviço ao spike.

### P9. Telas

| Tela | Conteúdo | Papel mínimo |
|---|---|---|
| Grafo | busca de entidade, vizinhança em Cytoscape.js, escolha de proposta em teste | leitor |
| Travessia | formulário (padrão, observável, horário, rede ou escopo), saltos com avançar e voltar | leitor |
| Cypher | editor, resultado em tabela e em grafo, aviso sobre dados em teste | testador |
| Ontologia | tipos em árvore, relações, padrões, histórico de versões, defeitos do `cogl verify` | leitor |
| Editor | ontologia e padrões com a ajuda do servidor de linguagem; "salvar como proposta" | leitor (salvar: testador) |
| Propostas | lista filtrável e detalhe com diff, evidência, testes, julgamentos e ações | leitor (ações conforme o papel) |
| Casos | lista, execução, comparação lado a lado, "salvar como caso" a partir da travessia | leitor (executar: testador) |
| Agente | escolha do caso e da proposta, respostas lado a lado, chamadas de ferramenta | testador |

- **Componente de grafo.** O mesmo componente serve à vizinhança, à travessia e ao Cypher. As arestas definitivas são sólidas, as em teste são tracejadas e coloridas, e o salto atual da travessia fica destacado.
- **Tela Ontologia.** Lê o modelo resolvido por `cogl.model`, em vez de interpretar o YAML de novo. Os defeitos vêm de `cogl.verify` sobre o grafo exportado por `context/export_graph.py`.

### P10. Desenvolvimento local

- `.claude/launch.json` ganha as configurações `portal-api` (Uvicorn em `127.0.0.1:8010`, pela `.venv`; a porta 8000 fica livre para o `mkdocs serve` do `cogl`) e `portal-web` (Vite em `5173`), para abrir no navegador do app.
- As dependências Python do portal vão para `portal/requirements.txt`, junto com o pacote `cogl` instalado em modo editável com o extra `lsp`. As do front vão para `portal/web/package.json`, com lockfile.
- O site de documentação do `cogl` é gerado com `mkdocs build` e servido pela API em `/api/docs/cogl/`. Esse endereço vai como `docsUrl` para o servidor de linguagem, e assim os links do hover abrem dentro do portal.

### P11. Editor COGL no navegador e proposta de edição

**Editor.**

- **Componente.** Monaco, ligado por WebSocket a `/api/lsp` por um cliente LSP pequeno escrito no front. Ele só usa as mensagens que o servidor da COGL atende: abrir e mudar documento, diagnósticos, autocomplete, hover e ir para a definição.
- **Por que não `monaco-languageclient`.** A versão 11 troca o Monaco pela API inteira do VS Code (`@codingame/monaco-vscode-*`, dezenas de pacotes). Para as cinco mensagens que o servidor atende, um cliente próprio é menor e mais fácil de manter.
- **Autenticação.** A primeira mensagem leva o token. Assim ele não vai na URL nem fica nos registros de acesso.
- **Ponte na API.** Para cada sessão, a API cria uma pasta temporária com uma cópia de `ontology/` e inicia `python -m cogl.lsp` com essa pasta como workspace. A ponte acrescenta e retira o cabeçalho `Content-Length` das mensagens JSON-RPC, porque o servidor fala por stdio.
- **Referências entre arquivos.** Os padrões abertos são conferidos contra a ontologia aberta, sem salvar, como o servidor já faz no VS Code.
- **Limites.** No máximo 4 sessões ao mesmo tempo. Uma sessão parada por 10 minutos é encerrada, e a pasta temporária é apagada.
- **Arquivos editáveis.** Só `ontology.yaml` e `patterns/*.yaml`. Os adaptadores abrem só para leitura, porque mudam pelas propostas da descoberta, com evidência dos dados.
- **Leitor.** Abre o editor só para leitura, com diagnóstico e hover.

**Proposta de edição.**

- **Criação.** "Salvar como proposta" exige um resumo e cria uma proposta com:
  - espécie `edit`, ID `edt-<hash>` e `source: manual`;
  - no `diff`, o texto novo de cada arquivo alterado e o hash do commit da `ontology/` de partida (`base`);
  - na `evidence`, o diff de texto, os avisos do lint (`cogl.lint.lint_folder`) e o resultado de `cogl.cli.compare` entre a ontologia vigente e a editada sobre o grafo atual, com os defeitos que entram e os que saem.
- **Recusa na criação.** Uma edição com erro das duas camadas não vira proposta, e o editor mostra os erros.
- **Gramática.** A gramática das propostas ganha a espécie `edit` e o prefixo `edt`.
- **Teste.** Pôr em teste não grava dados `in_trial`. A proposta é marcada como em teste e passa a poder ser escolhida na travessia, nos casos e no agente, que então rodam com a ontologia editada (P6).
- **Aprovação.**
  - **Base desatualizada.** É recusada se a `ontology/` mudou desde o `base`, e a pessoa refaz a edição sobre a versão vigente.
  - **Validação da pasta inteira.** Os adaptadores também são conferidos contra a ontologia editada (`cogl.checks.validate_folder`). Isso pega uma edição que apaga um tipo que algum adaptador usa.
  - **Gravação.** A aprovação grava os arquivos, sobe a versão da ontologia, registra o histórico e faz o commit, com a mesma trava das outras decisões.
  - **Reprocessamento.** Não reprocessa fontes, porque nenhum adaptador muda. Se a edição muda o que os adaptadores carregam, como uma `key` ou o `storage`, a resposta avisa que é preciso recarregar e mostra o comando.
- **Onde fica o código.** As funções `create_edit`, `prepare` e `approve` para a espécie `edit` ficam em `discovery/edit.py`, chamadas por `discovery.decision` e `discovery.trial`. Assim o comando de terminal também decide as propostas de edição.

Alternativa considerada: o servidor de linguagem rodando no navegador, com Pyodide. Foi descartada porque exigiria empacotar pygls e as dependências em WebAssembly, enquanto a ponte reaproveita o processo que a extensão do VS Code já usa.

## Risks / Trade-offs

- **[A consulta Cypher livre permite escrita no banco, que não tem papéis]** → Modo leitura, lista de permissão de procedimentos, tempo e linhas limitados, papel mínimo testador, auditoria completa, e a verificação na primeira tarefa (P4).
- **[Aprovação direta com um aprovador só]** → Bloqueio por caso falhando, com justificativa registrada, e casos obrigatoriamente rodados na versão vigente. Para desfazer, revert do commit e reprocessamento da fonte.
- **[Edição manual pode apagar algo que os dados usam]** → Validação da pasta inteira na aprovação, defeitos novos do `cogl compare` na evidência, casos obrigatórios e base conferida (P11).
- **[Um processo do servidor de linguagem por sessão consome memória]** → Limite de 4 sessões e encerramento por inatividade (P11).
- **[Dados enviados à API da Anthropic]** → No spike só há dados sintéticos. A chave fica no `.env`, a função fica desligada sem ela, e a proposta registra que, com dados reais, é preciso aval de segurança.
- **[Custo e não determinismo do agente]** → O agente só roda quando alguém pede, nunca dentro do bloqueio de aprovação. Os limites de rodadas e de tempo valem, e o uso de tokens fica registrado.
- **[Commits do portal concorrem com edições locais no mesmo repositório]** → O commit inclui só os arquivos da decisão, e a trava serializa as decisões.
- **[Keycloak em modo dev não serve para produção]** → É aceito no spike. A troca pelo SSO real é feita por configuração.
- **[Trabalhos em segundo plano se perdem com o reinício da API]** → Estado `interrupted` visível e ações que podem ser repetidas.

## Migration Plan

1. Subir o Keycloak e criar os usuários de teste.
2. A API e o front entram sem mudar o comportamento do que já existe. As alterações em código existente são:
   - o parâmetro `ontology` em `investigate`;
   - a espécie `edit` na gramática das propostas e em `discovery.decision` e `discovery.trial`.
3. Para voltar atrás, basta remover o serviço do compose e o diretório `portal/`. Casos, julgamentos e propostas continuam no git.

## Open Questions

- **Auditoria ao vivo.** Falta decidir se a auditoria também deve ir para o Google SecOps, quando o portal sair do spike. Isso não muda o registro local.
