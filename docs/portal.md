# Portal da ontologia

Portal web para ver o grafo e a ontologia, revisar e testar propostas e editar a ontologia com a ajuda do servidor de linguagem da COGL. O plano está em `openspec/changes/ontology-portal/`.

Tudo roda só na máquina local: os serviços escutam em `127.0.0.1`, e as senhas ficam no `.env`, fora do git.

## Subir o portal

Os comandos partem da raiz do projeto, com a `.venv` criada (ver `docs/spike/ambiente.md`).

1. Gerar a senha do administrador do Keycloak no `.env`, se ainda não existir. O valor não aparece na saída:

   ```bash
   python3 -c "import secrets,pathlib; p=pathlib.Path('.env'); t=p.read_text(); p.write_text(t + ('' if 'KEYCLOAK_ADMIN_PASSWORD=' in t else '\nKEYCLOAK_ADMIN_PASSWORD=' + secrets.token_urlsafe(24) + '\n'))"
   ```

2. Subir o Keycloak, que importa o realm `context-graph` de `portal/keycloak/realm.json`:

   ```bash
   docker compose up -d keycloak
   ```

3. Criar os três usuários de teste, um por papel. As senhas são geradas e gravadas no `.env`; o script confere o token de cada um:

   ```bash
   .venv/bin/python -m portal.keycloak.create_users
   ```

4. Instalar as dependências da API e do front:

   ```bash
   .venv/bin/pip install -r portal/requirements.txt
   ```

   ```bash
   npm --prefix portal/web install
   ```

5. Gerar o site de documentação da COGL. A API serve o site em `/api/docs/cogl/`, e os links do editor apontam para lá:

   ```bash
   .venv/bin/mkdocs build -f cogl/mkdocs.yml
   ```

6. Subir a API em `127.0.0.1:8010`. A porta 8000 fica livre para o `mkdocs serve`:

   ```bash
   .venv/bin/uvicorn --factory portal.api.app:create_app --host 127.0.0.1 --port 8010
   ```

7. Subir o front em `127.0.0.1:5173`. O Vite encaminha `/api` para a API, inclusive o WebSocket do editor:

   ```bash
   npm --prefix portal/web run dev
   ```

No app do Claude, as configurações `portal-api` e `portal-web` de `.claude/launch.json` fazem os passos 6 e 7.

Abra `http://127.0.0.1:5173` e entre com `reader`, `tester` ou `approver`. As senhas estão no `.env`, nas variáveis `PORTAL_READER_PASSWORD`, `PORTAL_TESTER_PASSWORD` e `PORTAL_APPROVER_PASSWORD`.

## Papéis

Os papéis vêm do Keycloak e são cumulativos: o aprovador também é testador, e o testador também é leitor.

| Papel | O que faz |
|---|---|
| Leitor (`reader`) | Vê o grafo, a travessia, a ontologia e o histórico, as propostas, os casos e os resultados. Abre o editor só para leitura, com os erros e a documentação. |
| Testador (`tester`) | Também faz consulta Cypher livre, salva casos, põe propostas em teste e descarta o teste, roda casos e o agente, registra julgamentos e salva edições como proposta. |
| Aprovador (`approver`) | Também aprova e rejeita propostas. |

O autor de toda decisão (caso, julgamento, edição, aprovação, rejeição) vem do token, no formato `Nome <e-mail>`, e vira o autor do commit. Um campo de autor enviado na requisição é ignorado.

## Telas

| Tela | O que mostra |
|---|---|
| Grafo | Busca de entidade e vizinhança expansível, com fonte, vigência, regra e proposta de cada aresta. Escolhendo uma proposta em teste, as arestas dela aparecem tracejadas. Num bucket, banco ou identidade, mostra também os acessos observados no log, ao lado da permissão (veja abaixo). |
| Travessia | Um padrão percorrido a partir de um observável, salto a salto, com avançar e voltar. Se o observável é ambíguo, lista os candidatos. O testador salva a investigação como caso e pode tirar nós do esperado. |
| Cypher | Consulta livre somente leitura, em tabela e em grafo (testador). Um assistente escreve a consulta a partir de uma pergunta em português (veja abaixo). |
| Ontologia | Tipos em árvore, relações, padrões, histórico de versões com o commit, e os defeitos do grafo pelo `cogl verify`. |
| Editor | A ontologia e os padrões com o servidor de linguagem da COGL: erros na hora, autocomplete, documentação ao passar o mouse e ir para a definição. Salvar cria uma proposta de edição. |
| Propostas | Lista em ordem de impacto e detalhe com diff, evidência, dependências, testes e julgamentos, e as ações de cada papel. |
| Casos | Os casos de teste, a execução com e sem uma proposta, a comparação lado a lado por salto e por fatos, e o julgamento. |
| Agente | O agente com o Claude respondendo à pergunta de um caso, com e sem a proposta, e as chamadas de ferramenta. |

## Acessos observados

O grafo guarda só a permissão: a aresta `ACCESSES` diz que uma identidade pode acessar um recurso. Quem de fato acessou está no Elasticsearch, nos fatos `DataAccess` do índice `data_access`. Na tela Grafo, num bucket, num banco ou numa identidade, o bloco **Acessos observados** junta os dois:

- **janela:** 1 hora, 1 dia (padrão), 7 dias ou 30 dias, terminando no instante escolhido. Vazio, a janela termina no último acesso da entidade. Um acesso depois do fim não entra;
- **agregado por par** identidade → recurso: uma aresta `ACCESSED` pontilhada, mais grossa com mais acessos, com o rótulo `ACCESSED ×N`. O detalhe mostra a origem (o log), as fontes, o primeiro e o último acesso, as operações e a permissão com o nível;
- **marcações** contra as arestas `ACCESSES` em vigor no fim da janela:
  - **com permissão:** o par tem `ACCESSES`;
  - **sem permissão no grafo:** acessou sem `ACCESSES`, em vermelho. É o caso que mais interessa à segurança;
  - **permissão sem uso:** a aresta `ACCESSES` sem nenhum acesso na janela, tracejada e esmaecida;
- **corte e total:** os pares vêm do último acesso mais recente para o mais antigo, até o limite, e a tela diz "mostrando N de M" quando há corte. Os acessos sem ator (uma identidade que o grafo não conhece) são contados à parte;
- **tentativas negadas:** uma chamada negada (`AccessDenied` e outras, `data_access.outcome: failure`) é uma tentativa, e não um acesso. Ela não entra nos pares, no total nem na comparação com a permissão. A tela mostra "N tentativas negadas" e lista os pares com os erros, sem desenhar aresta. Um fato sem o resultado conta como acesso.

Nada disso é gravado: buscar outra entidade tira os acessos da tela. No cenário sintético, com fim às 03:12 do dia do alerta, o `comprovantes-pagamentos` tem 3 pares e 102 acessos: a `api-checkout-role` (40 leituras) e a `worker-conciliacao-role` (60 exclusões) com permissão, a `api-antifraude-role` (1 leitura) sem permissão no grafo, e um acesso sem ator. À parte vêm 2 tentativas negadas da `api-antifraude-role`, com `AccessDenied`.

No grafo da resposta do agente (tela Investigar), o menu de um nó de dados ou de identidade tem **Ver acessos observados**, com o instante e a proposta da sessão e a janela de 1 dia. A consulta vai ao portal direto, sem passar pelo agente.

A API é `GET /api/entities/observed-access?id=…&window=P1D&at=…`, com o papel de leitor.

## Sugestões de potes de ouro

Os potes de ouro são declarados por pessoas em `ontology/crown_jewels.yaml`. Na tela de caminhos de ataque, o bloco **Sugestões de potes de ouro** aponta os bancos e buckets que nenhum pote designa e que parecem merecer um. Cada candidato vem com os sinais que valem para ele, e cada sinal com a sua evidência:

- **classificação:** o `data_classification` do inventário é `restricted`, `confidential` ou `pii`;
- **risco da unidade de negócio:** a unidade do recurso, ou o próprio recurso, tem um risco aberto de gravidade alta ou crítica;
- **escrita:** pelo menos 2 identidades com `ACCESSES` de nível `write`;
- **uso observado:** nos 30 dias até o instante escolhido, pelo menos 3 identidades acessaram, ou houve uma tentativa negada;
- **nome:** o nome tem uma das palavras configuradas (`pagamento`, `cliente`, `backup` e outras), sem diferença de acento e de maiúsculas.

Os limites e as palavras ficam em `context/crown_jewel_suggestions.yaml`. Os sinais são contados, e não pesados: a lista vai do candidato com mais sinais para o com menos, com "N de M" quando há corte. Nada disso usa modelo de linguagem, e nada é gravado.

O botão **Propor** aparece só para o testador. Ele abre o Editor com a declaração esboçada no fim de `crown_jewels.yaml`. A pessoa completa o motivo, o dono e o impacto, e salva: isso cria uma proposta de edição, que passa pelo teste e pela aprovação como qualquer outra. Ao salvar, o servidor calcula os sinais de novo e grava em `evidence.suggested_by`. Ele recusa a proposta se o recurso já não é candidato, ou se a edição não o designa.

No cenário sintético, às 03:12 do dia do alerta, são 5 sugestões:

| Recurso | Sinais |
|---|---|
| `db-pagamentos-dev` | risco da unidade, nome |
| `db-rotas` | risco da unidade, escrita |
| `etiquetas-logistica` | classificação (`pii`), risco da unidade |
| `backup-2019` | nome |
| `lake-vendas` | classificação (`confidential`) |

A API é `GET /api/crown-jewels/suggestions?at=…&limit=20`, com o papel de leitor.

## Busca de entidade

A busca acha um trecho do ID ou do nome em qualquer posição, sem diferença de maiúsculas, e mostra os exatos primeiro, com "N de M". Ela não lê o grafo inteiro: cada nó guarda o ID e o nome em minúsculas (`search_id` e `search_name`), com um índice de texto do Neo4j em cada. A carga grava essas chaves e cria os índices. As chaves não aparecem no detalhe do nó, nas respostas da API, na tela Cypher nem na exportação.

Um grafo carregado antes dessa mudança ganha as chaves e os índices sem recarregar:

```bash
.venv/bin/python -m context.search_index
```

O comando pode rodar de novo sem efeito.

## Aprovação

A aprovação grava direto e já vale, com commit automático. Por isso o portal recusa a aprovação quando:

- a proposta não está pendente, ou depende de outra que ainda não foi aprovada;
- é uma relação nova e falta o nome final;
- algum caso de teste ainda não rodou com a proposta na versão vigente da ontologia (o hash de `ontology/` no último commit);
- algum caso falhou com a proposta e não há justificativa. A justificativa fica na proposta, no commit e na auditoria.

Os trabalhos longos (pôr em teste, aprovar, rodar todos os casos, rodar o agente) devolvem um `job_id` e rodam em segundo plano. Se a API reiniciar no meio, o trabalho aparece como `interrupted` e pode ser repetido.

## Editor e proposta de edição

O editor abre `ontology.yaml`, `patterns/*.yaml` e, só para leitura, os adaptadores: estes mudam só pelas propostas da descoberta, que trazem evidência dos dados.

Cada sessão do editor abre uma conexão WebSocket com a API, que copia a pasta da ontologia para uma pasta temporária e inicia ali o `python -m cogl.lsp`. O token vai na primeira mensagem, e não na URL. Os limites são 4 sessões ao mesmo tempo e 10 minutos parada.

O `crown_jewels.yaml` também tem os erros enquanto se digita: a sessão leva ao servidor a gramática dos potes de ouro (`context/grammar/crown_jewels.schema.yaml`). São os erros de forma e o autocomplete das chaves. O id repetido continua aparecendo só ao salvar. A lista de gramáticas da sessão é fixa no portal e o navegador não a troca.

Salvar não grava na ontologia. Cria uma proposta `edt-<hash>`, da espécie `edit`, com:

- o texto novo de cada arquivo;
- a versão de partida;
- como evidência, o diff, os avisos de lint e os defeitos do grafo que entram e saem com a edição (`cogl compare`).

Uma edição com erro não vira proposta. Em teste, ela não grava nada no grafo: a travessia, os casos e o agente rodam sobre uma cópia da ontologia editada.

A aprovação de uma edição é recusada em dois casos:

- **A ontologia mudou depois que a edição foi salva.** A edição precisa ser refeita sobre a versão vigente.
- **Algum adaptador deixa de passar no validador.**

Aprovada, a edição sobe a versão da ontologia e não reprocessa fontes. Se mudar a chave, o `storage` ou o índice de um tipo, a resposta avisa que é preciso recarregar e mostra o comando.

O comando `python3 -m discovery` também lista, aprova e rejeita propostas de edição.

## Assistente de Cypher

Na tela Cypher, quem não sabe Cypher escreve a pergunta em português ("quais workloads rodam no cluster eks-pagamentos?") e clica em **Gerar consulta**. O assistente devolve:

- a consulta, que vai para o editor;
- uma explicação passo a passo do que ela faz;
- as suposições (por exemplo, "só as relações em vigor") e os tipos e relações da ontologia que ela usa.

**Nada roda sozinho.** O assistente não tem acesso ao Neo4j nem ao Elasticsearch. A consulta só roda quando a pessoa clica em Executar, pelo mesmo caminho da consulta digitada: sessão de leitura, bloqueios, 10 s, 1.000 linhas, "N de M" e auditoria. **Desfazer** volta ao texto anterior do editor.

**O que vai ao modelo:** o guia da ontologia vigente (tipos, relações, atributos, onde cada coisa fica) e a pergunta. Em **Refinar**, vão também a consulta do editor e a mensagem de erro da última execução. As linhas do resultado nunca vão, e a API recusa um pedido que traga campos a mais. A pergunta pode conter um identificador, como um IP ou um nome, e sai da máquina para a API da Anthropic: só dados sintéticos até o aval da segurança.

**Conferência:** antes de entregar, o servidor confere a consulta com os mesmos bloqueios do `POST /api/cypher` e com os rótulos e as relações da ontologia. Uma consulta com um nome que não existe volta ao modelo com a sugestão do mais próximo (`ACCESS` → `ACCESSES`), até 3 vezes. Se ainda falhar, a tela mostra a consulta com o aviso "não passou na conferência" e a lista dos problemas.

**Perguntas fora do grafo:** achados, incidentes, riscos, fluxos e acessos observados ficam no Elasticsearch. O assistente diz em qual índice está a resposta e indica a tela Investigar, sem mudar o editor. Numa pergunta mista, a consulta responde a parte do grafo, e a explicação diz o que ficou de fora.

**Papel e limites:** testador, o mesmo da tela Cypher. Cada pedido tem até 5 rodadas e 45 s, e fica na auditoria com a ação `cypher_assist`, a pergunta, a consulta entregue, o modelo e os tokens. Sem `ANTHROPIC_API_KEY`, o campo fica desabilitado com o motivo, e o editor continua funcionando. O modelo é o mesmo dos outros agentes (`ANTHROPIC_MODEL`).

**Testes:**

- `tests/test_cypher_assistant.py` roda sem chave e sem rede. Ele repete respostas gravadas de uma execução real sobre os dados sintéticos (`tests/data/cypher_assistant/`) e casos roteirizados (nome errado corrigido, correção que não converge, tempo esgotado). As bases são trocadas por objetos que falham se forem tocados.
- `tests/test_cypher_assistant_live.py` faz perguntas de referência à API e roda as consultas nos dados sintéticos. Ele se pula sem a chave ou sem as bases.
- Quando a ontologia muda e uma gravação usa um nome que deixou de existir, o teste pede para regravar:

```bash
.venv/bin/python -m tests.record_cypher_assistant
```

## Verificação do Cypher somente leitura

A consulta Cypher livre do portal depende de o Neo4j recusar escrita numa sessão de leitura, porque a edição community tem uma conta só, com acesso total (design, P4). O script abaixo confere isso contra o banco local:

```bash
.venv/bin/python -m portal.checks.neo4j_read_only
```

Resultado em 29/11/2026, com o driver `neo4j` 5.28.8 e o Neo4j 5.26.34 community:

| Tentativa numa sessão `READ` | Resultado |
|---|---|
| `CREATE` | recusada, `Neo.ClientError.Statement.AccessMode` |
| `MERGE` | recusada, `Neo.ClientError.Statement.AccessMode` |
| `SET` | recusada, `Neo.ClientError.Statement.AccessMode` |
| `DELETE` | recusada, `Neo.ClientError.Statement.AccessMode` |
| `REMOVE` | recusada, `Neo.ClientError.Statement.AccessMode` |
| `CALL db.createLabel(...)` (procedimento que escreve) | recusada, `Neo.ClientError.Statement.AccessMode` |
| Consulta longa com `timeout` de 1 s | interrompida após 1,2 s, `Neo.ClientError.Transaction.TransactionTimedOutClientConfiguration` |

Antes e depois das tentativas, o grafo tinha os mesmos 132 nós e 236 arestas, sem nenhum nó ou propriedade de marcação.

Conclusão: o modo de leitura basta para impedir escrita, inclusive por procedimento. Mesmo assim, o portal mantém duas barreiras a mais antes de a consulta chegar ao banco:

- uma lista de permissão de procedimentos (`db.labels`, `db.relationshipTypes`, `db.schema.visualization`), porque há procedimentos de leitura que expõem mais do que o grafo, como a configuração do servidor;
- o bloqueio de `LOAD CSV`, que lê arquivos e URLs, e dos comandos de administração (`SHOW`, `USE`, `TERMINATE` e afins).

Cada consulta tem limite de 10 segundos e de 1.000 linhas. Toda consulta, aceita ou recusada, é gravada inteira na auditoria.

A consulta livre mostra o grafo cru, inclusive as arestas em teste. A tela avisa isso.

Dois cuidados de implementação apareceram na verificação:

- O `timeout` vai no decorador `neo4j.unit_of_work(timeout=...)` da função de transação. `neo4j.Query` com `timeout` só vale em `session.run`, e não em `execute_read`.
- O driver registra no log um aviso para cada rótulo ou propriedade desconhecida. O driver do portal abre com `notifications_min_severity="OFF"`, para que esses avisos não encham o log da API.

## Agente e envio de dados ao LLM

O agente usa o Claude pela API da Anthropic, com `claude-opus-5-5` como modelo padrão. Os valores vêm de `ANTHROPIC_API_KEY` e `ANTHROPIC_MODEL` no `.env`.

- **Sem a chave, o agente fica desligado.** O portal mostra o motivo, e os outros testes continuam disponíveis.
- **Ferramentas.** São três, todas somente leitura: `resolve_observable`, `traverse` e `search_facts`. A proposta não é argumento das ferramentas: o servidor a fixa em cada execução.
- **Limites.** No máximo 15 rodadas de ferramenta e 3 minutos por execução.
- **Registro.** A transcrição completa e o uso de tokens ficam no índice `portal-tests`.
- **Recusa do modelo.** Com os modelos que aceitam, a chamada pede o fallback do servidor para recusas (`fallbacks: "default"`).

**Eventos de segurança.** O agente de investigação e a triagem têm a ferramenta `search_events`. Ela lê os eventos (processos, conexões, logins, acessos) das entidades já encontradas, numa janela de até 7 dias e com até 50 eventos, sempre com o total. A fonte vem de `EVENTS_SOURCE`:
- `synthetic`, o padrão quando `data/synthetic/events.json` existe;
- `secops`, que nesta fase recusa com "fonte de eventos não configurada".

O modelo não escreve a consulta da fonte: a ferramenta traduz cada entidade para os campos do evento pelo tipo. No agente de investigação, a busca de eventos pede um plano com a base `events`. A ferramenta não está no servidor MCP.

**Atenção:** rodar o agente envia à API da Anthropic o resultado das ferramentas, ou seja, IDs, nomes e achados do grafo e do Elasticsearch. No spike os dados são sintéticos. **Com dados reais, isso só pode ser ligado depois do aval de segurança.**

### Execução real no cenário do IP

Rodada em 29/11/2026 com `.venv/bin/python -m portal.checks.agent_ip_scenario`, sobre a cópia da avaliação da descoberta, que não tem `USES_IDENTITY`. A pergunta foi a mesma nas duas execuções. Na segunda, o servidor fixou a proposta que recria a relação, em teste.

| | Sem a proposta | Com a proposta |
|---|---|---|
| Modelo | `claude-opus-5-5` | `claude-opus-5-5` |
| Rodadas de ferramenta | 3 (`resolve_observable`, `traverse`, `search_facts`) | 3 (as mesmas) |
| Tokens de entrada / saída | 11.718 / 2.510 | 13.084 / 3.440 |
| Tempo | 32 s | 33 s |
| Identidade (`api-checkout-role`) | não citada | citada, com a role que ela pode assumir |
| Alcance (`db-pagamentos`, `comprovantes-pagamentos`, `logs-centralizados`) | não citado | citado, com o achado aberto de cada recurso |

**Resposta sem a proposta.** O plano identifica o workload, o cluster, a conta, a imagem, o repositório, a BU e o dono. Aponta os achados da imagem como hipótese de entrada e propõe contenção e correção. Sobre o alcance, diz que a etapa "não encontrou nada" e que isso não prova que o impacto é pequeno. Recomenda conferir à mão a service account e o CloudTrail.

**Resposta com a proposta.** O plano tem tudo o que a anterior tem e acrescenta:
- a revogação das sessões da `api-checkout-role` e da `conciliacao-cross-role`;
- o bloqueio imediato do bucket de comprovantes, que tem um achado crítico;
- uma tabela do alcance, com o caminho e o achado de cada recurso;
- o aviso ao time dono do bucket de logs, que é de outra unidade.

O bucket `logs-centralizados` aparece nas duas respostas. Na primeira, só como alvo do incidente anterior (INC-SYNT-0001), que vem dos fatos, e não como alcance.

As duas respostas citaram só IDs que as ferramentas devolveram. Nenhuma chamada de ferramenta deu erro.

## Auditoria e resultados

A auditoria grava pessoa, papel, ação, alvo, resultado (`ok`, `refused`, `error`), horário e commit no índice `portal-audit`, que só recebe inclusões. Ela registra:

- toda ação que altera estado;
- toda consulta Cypher;
- toda recusa, inclusive de quem não tem papel;
- a abertura do editor.

| Índice | O que guarda |
|---|---|
| `portal-tests` | As execuções de casos e do agente. |
| `portal-jobs` | O estado dos trabalhos em segundo plano. |

A variável `PORTAL_TESTS_INDEX` separa os resultados de uma cópia de teste dos resultados reais.

## Testes

| Comando | O que cobre |
|---|---|
| `.venv/bin/python -m unittest discover -s tests -t .` | A suíte do projeto, com os testes da API do portal: token e papéis, auditoria, grafo, Cypher, propostas, casos, julgamento, agente com cliente falso, edição e a ponte do editor. Os que precisam do Neo4j e do Elasticsearch são pulados sem eles. |
| `.venv/bin/python -m unittest tests.test_portal_ui` | As telas no Chrome, com os três usuários, sem gravar nada no repositório. Precisa do portal, do Keycloak e do Chrome. |
| `.venv/bin/python -m portal.checks.walkthrough --shots DIR` | O percurso ponta a ponta no navegador, sobre uma cópia do projeto. Precisa da porta 8010 livre. Ver `docs/spike/descobertas.md`. |
