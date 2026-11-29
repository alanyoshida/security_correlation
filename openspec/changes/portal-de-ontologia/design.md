# Design

## Context

A motivação está em `proposal.md` e os requisitos nas quatro specs em `specs/`.

Esta change depende de `descoberta-de-ontologia`, que entrega:

- as funções `descoberta.decisao.aprovar` e `rejeitar`, com commit automático e reprocessamento da fonte;
- `descoberta.teste.preparar` e `descartar`, para pôr propostas em teste;
- o parâmetro `proposta` em `resolver_observavel`, `percorrer` e `buscar_fatos`;
- as propostas em `propostas/<estado>/<id>.yaml` e o histórico em `ontologia/historico.yaml`.

O ambiente de hoje também condiciona o desenho:

- O projeto é Python, com clientes HTTP da biblioteca padrão e sem framework web.
- O Neo4j é a edição community, que não tem controle de acesso por papel. A única conta tem acesso total.
- Os serviços só escutam em `127.0.0.1`, e o `.env` guarda as senhas fora do git.

Decisões que o usuário já tomou:

- a aprovação grava direto, com commit automático;
- o isolamento do teste é feito por marcação `em_teste`;
- o login usa um Keycloak local;
- um aprovador basta;
- os testes têm três níveis: gabarito, julgamento humano e agente;
- o LLM é o Claude pela API;
- o portal é feito com FastAPI e React;
- os casos de teste são criados a partir de uma busca;
- depois da aprovação, só a fonte afetada é reprocessada;
- o visualizador tem travessia, vizinhança e Cypher livre.

## Goals / Non-Goals

**Goals:**

- Fazer o ciclo inteiro de uma proposta da `fonte_x` só pelo portal: ver, pôr em teste, comparar, julgar, rodar os casos e o agente, e aprovar ou rejeitar.
- Garantir que o portal não abra nenhum caminho de escrita no grafo além das funções de decisão e de teste.
- Fazer o portal e o futuro servidor MCP usarem a mesma camada de ferramentas.

**Non-Goals:**

- Alta disponibilidade, implantação em servidor, HTTPS e SSO real.
- Edição de layout ou estilo do grafo pela pessoa usuária.
- Fila de tarefas durável: os trabalhos longos rodam no processo da API e se perdem se ela reiniciar.

## Decisions

### P1. A API é a única porta para os dados

```
 navegador (React, porta 5173)
    |  token OIDC no cabeçalho
    v
 portal/api (FastAPI, 127.0.0.1:8000)
    |-- contexto.ferramentas  (resolver, percorrer, buscar_fatos, com proposta=)
    |-- contexto.investigar
    |-- descoberta.decisao / descoberta.teste
    |-- portal.api.cypher     (somente leitura, P4)
    |-- portal.api.agente     (P7)
    v
 Neo4j . Elasticsearch . repositório git . Keycloak (JWKS)
```

- **Navegador.** O front nunca fala com o Neo4j, o Elasticsearch nem o git.
- **API.** Os endpoints são finos: validam a entrada e o papel, chamam as funções existentes, registram a auditoria e devolvem JSON.
- **Proxy.** Em desenvolvimento, o Vite encaminha `/api` para a API, e o CORS fica restrito a `http://127.0.0.1:5173`.

Alternativa considerada: embutir o Neo4j Browser. Foi descartada porque daria acesso total ao banco, já que a edição community não tem papéis.

### P2. Keycloak local com realm versionado e usuários gerados

- **Serviço.** O Keycloak 26 roda em modo `start-dev` no `docker-compose.yml`, em `127.0.0.1:8080`.
- **Realm.** O realm `grafo-contexto` fica em `portal/keycloak/realm.json`, sem nenhum segredo. Ele tem:
  - o cliente público `portal-web`, com Authorization Code e PKCE;
  - os papéis de realm `leitor`, `testador` e `aprovador`;
  - um mapper que põe nome e e-mail no token de acesso.
- **Usuários.** O script `portal/keycloak/criar_usuarios.py` cria três usuários de teste, um por papel, com senhas geradas que vão para o `.env`. O `.env.example` só leva os nomes das variáveis.
- **Validação do token na API.** Usa a biblioteca PyJWT com as chaves do JWKS do realm, guardadas em cache. A API confere o emissor, a audiência, a expiração e a assinatura, e lê os papéis de `realm_access.roles`.
- **Hierarquia dos papéis.** Os papéis são cumulativos no portal: aprovador inclui testador, e testador inclui leitor.
- **Front.** Usa `oidc-client-ts` e guarda o token em memória e em `sessionStorage`.

Trocar pelo SSO da empresa é mudar o emissor, o cliente e o mapeamento dos papéis na configuração.

### P3. Auditoria num índice do Elasticsearch

- **Onde fica.** No índice `auditoria-portal`, que só recebe inclusões; a API não tem nenhum endpoint que apague registros.
- **O que guarda.** Cada registro tem pessoa, papel, ação, alvo, parâmetros resumidos, resultado (`ok`, `recusada` ou `erro`), horário e commit, quando houver.
- **Cypher livre.** A consulta é gravada inteira.

Alternativa considerada: um arquivo JSONL. Foi descartada porque o Elasticsearch já está no ambiente e permite buscar.

### P4. Cypher somente leitura pelo driver oficial

A API HTTP usada hoje em `armazenamentos.py` não deixa escolher o modo da transação. Por isso a consulta livre usa o driver oficial `neo4j` para Python:

- **Modo leitura.** A sessão abre com `default_access_mode=READ`, e o Neo4j recusa escrita em transação de leitura.
- **Limite de tempo.** Cada consulta roda com `timeout` de 10 segundos.
- **Limite de linhas.** São lidas no máximo 1.000 linhas, e o resto é descartado com aviso.
- **Procedimentos.** Uma lista de permissão de procedimentos de leitura (`db.labels`, `db.relationshipTypes`, `db.schema.visualization`) bloqueia qualquer outro `CALL`.
- **Dados em teste.** Arestas `em_teste` aparecem na consulta livre, porque ela é crua. O portal avisa isso na tela.

A primeira tarefa da change confirma, contra o Neo4j 5.26 community, que uma escrita dentro de uma sessão de leitura é recusada. Se não for, a consulta livre sai do escopo e a spec é revista antes de seguir.

### P5. Casos no git, execuções no Elasticsearch

- **Casos.** Ficam em `casos/<id>.yaml`. O conteúdo inclui:
  - `id`, título, padrão, observável, `quando`, rede ou escopo e pergunta (usada pelo agente);
  - `esperado`, com os IDs por salto e por fato;
  - quem criou.

  Cada caso é gravado com o mesmo auxiliar de commit da descoberta (D14 de `descoberta-de-ontologia`), que é tirado de lá para `contexto/git.py`.
- **Julgamentos.** Entram na lista `julgamentos` do arquivo da proposta, também com commit.
- **Execuções.** As de casos e as do agente vão para o índice `testes-portal`, porque são volumosas e não precisam de revisão em diff.
- **Versão vigente.** É o hash do diretório `ontologia/` no último commit (`git rev-parse HEAD:ontologia`). Qualquer aprovação muda esse hash, e com isso o resultado de um caso fica desatualizado sozinho.

### P6. Execução de caso e comparação

Rodar um caso chama `contexto.investigar.investigar` duas vezes, uma com `proposta=None` e outra com `proposta=<id>`. Para isso, `investigar` passa a aceitar `proposta` e repassa o valor às ferramentas.

A comparação é calculada na API, por salto e por grupo de fatos, e tem quatro partes:

- os IDs sem a proposta;
- os IDs com a proposta;
- os IDs que entraram e os que saíram;
- o número de consultas de cada execução.

O caso passa quando os IDs esperados estão todos presentes. IDs a mais não reprovam o caso.

### P7. Agente com Claude, ferramentas somente leitura e proposta fixada no servidor

- **Chamada.** O agente usa o SDK oficial da Anthropic para Python, na Messages API com tool use.
- **Modelo.** Vem de `ANTHROPIC_MODEL`, com o modelo mais capaz disponível como padrão. A chave vem de `ANTHROPIC_API_KEY`; sem ela, a função fica desligada.
- **Ferramentas.** São três:
  - `resolver_observavel(tipo, valor, quando, rede, escopo)`;
  - `percorrer(padrao, inicio, quando)`;
  - `buscar_fatos(padrao, travessia_id)`.

  Todas são somente leitura. A proposta não é argumento de ferramenta: ela é fixada no servidor para cada execução, então o agente não escolhe o que enxerga.
- **Limites.** No máximo 15 rodadas de ferramenta e 3 minutos por execução.
- **Prompt.** O prompt de sistema pede o plano de remediação e exige citar só o que as ferramentas devolveram.
- **Registro.** A transcrição completa, com as chamadas, as respostas e o uso de tokens, vai para `testes-portal`.
- **Referência.** A implementação deve seguir a referência atual da API da Claude para tool use e para os IDs de modelo.

### P8. Trabalhos longos como tarefas em segundo plano com consulta de estado

Rodar todos os casos, rodar o agente, pôr em teste e aprovar podem levar segundos ou minutos. Cada uma dessas ações:

- devolve na hora um `trabalho_id`;
- roda numa tarefa em segundo plano do processo da API;
- tem o estado consultado pelo front a cada 2 segundos.

O resultado final fica no índice `testes-portal` ou na proposta. Se a API reiniciar, os trabalhos em andamento aparecem como `interrompido`, e a ação pode ser repetida.

Alternativa considerada: uma fila durável, com Celery ou RQ. Foi descartada porque traria mais um serviço ao spike.

### P9. Telas

| Tela | Conteúdo | Papel mínimo |
|---|---|---|
| Grafo | busca de entidade, vizinhança em Cytoscape.js, escolha de proposta em teste | leitor |
| Travessia | formulário (padrão, observável, horário, rede ou escopo), saltos com avançar e voltar | leitor |
| Cypher | editor, resultado em tabela e em grafo, aviso sobre dados em teste | testador |
| Ontologia | tipos em árvore, relações, padrões, histórico de versões | leitor |
| Propostas | lista filtrável e detalhe com diff, evidência, testes, julgamentos e ações | leitor (ações conforme o papel) |
| Casos | lista, execução, comparação lado a lado, "salvar como caso" a partir da travessia | leitor (executar: testador) |
| Agente | escolha do caso e da proposta, respostas lado a lado, chamadas de ferramenta | testador |

O mesmo componente de grafo serve à vizinhança, à travessia e ao Cypher. As arestas definitivas são sólidas; as em teste são tracejadas e coloridas; e o salto atual da travessia fica destacado.

### P10. Desenvolvimento local

- `.claude/launch.json` ganha as configurações `portal-api` (Uvicorn em `127.0.0.1:8000`) e `portal-web` (Vite em `5173`), para abrir no navegador do app.
- As dependências Python do portal vão para `portal/requirements.txt`, e as do front para `portal/web/package.json`, com lockfile.

## Risks / Trade-offs

- **[A consulta Cypher livre permite escrita no banco, que não tem papéis]** → Modo leitura, lista de permissão de procedimentos, tempo e linhas limitados, papel mínimo testador, auditoria completa, e a verificação na primeira tarefa (P4).
- **[Aprovação direta com um aprovador só]** → Bloqueio por caso falhando, com justificativa registrada, e casos obrigatoriamente rodados na versão vigente. Para desfazer, revert do commit e reprocessamento da fonte.
- **[Dados enviados à API da Anthropic]** → No spike só há dados sintéticos. A chave fica no `.env`, a função fica desligada sem ela, e a proposta registra que, com dados reais, é preciso aval de segurança.
- **[Custo e não determinismo do agente]** → O agente só roda quando alguém pede, nunca dentro do bloqueio de aprovação. Os limites de rodadas e de tempo valem, e o uso de tokens fica registrado.
- **[Commits do portal concorrem com edições locais no mesmo repositório]** → O commit inclui só os arquivos da decisão (D14 da descoberta). A trava serializa as decisões.
- **[Keycloak em modo dev não serve para produção]** → É aceito no spike. A troca pelo SSO real é feita por configuração.
- **[Trabalhos em segundo plano se perdem com o reinício da API]** → Estado `interrompido` visível e ações que podem ser repetidas.

## Migration Plan

1. Implementar primeiro a change `descoberta-de-ontologia`.
2. Subir o Keycloak e criar os usuários de teste.
3. A API e o front entram sem mudar nada no que já existe. A única alteração em código existente é o parâmetro `proposta` em `investigar` e a extração do auxiliar de commit para `contexto/git.py`.
4. Para voltar atrás, basta remover o serviço do compose e o diretório `portal/`. Casos e julgamentos continuam no git.

## Open Questions

- **Auditoria ao vivo.** Falta decidir se a auditoria também deve ir para o Google SecOps, quando o portal sair do spike. Isso não muda o registro local.
