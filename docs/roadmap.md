# Roadmap

O que vem pela frente no grafo de contexto, em ordem de prioridade. Cada item nasce aqui como uma ideia. Quando chega a vez dele, vira uma ou mais changes do OpenSpec (`openspec/changes/<nome>`), que são implementadas e arquivadas.

## Como usar

1. **Uma ideia nova entra aqui**, na seção que couber, com o estado **ideia**. Dela registramos o porquê e de onde veio: uma conversa, um experimento, uma lacuna apontada pelo agente.
2. **Quando decidimos fazer**, o item vira **planejado** e ganha um nome de change.
3. **A proposta OpenSpec** (`/opsx:propose`) cria a change, e o item passa a **proposta escrita**, com o link para ela. Um item grande pode virar mais de uma change.
4. **Na implementação** (`/opsx:apply`), o estado é **em andamento**.
5. **Depois de arquivada** (`/opsx:archive`), o item passa a **concluído** e desce para o fim do arquivo, com a data.

**Estados:** ideia → planejado → proposta escrita → em andamento → concluído.

**Tamanho:** P (um dia), M (alguns dias), G (uma semana ou mais, provavelmente mais de uma change).

## Visão geral

| ID | Item | Estado | Tamanho | Change |
|---|---|---|---|---|
| R1 | Caminhos de ataque: exposição, potes de ouro e caminhos | concluído | G | [attack-paths](../openspec/changes/archive/2026-12-01-attack-paths/proposal.md) |
| R16 | Agente de investigação generalista | fases 1 e 2 concluídas; fase 3 como ideia | G | [investigation-agent](../openspec/changes/archive/2026-12-01-investigation-agent/proposal.md) (fase 1 de 3) |
| R2 | Arquivar as changes prontas e publicar o branch | concluído | P | — |
| R3 | Desambiguar o alvo pelo escopo no adaptador (`scope_field`) | concluído | M | [adapter-scope-field](../openspec/changes/archive/2026-12-01-adapter-scope-field/proposal.md) |
| R4 | Limites e totais ("N de M") em todo resultado cortado | concluído | M | [bounded-lists](../openspec/changes/archive/2026-12-01-bounded-lists/proposal.md) |
| R5 | Cálculos pesados em segundo plano | concluído | M | [background-computations](../openspec/changes/archive/2026-12-01-background-computations/proposal.md) |
| R6 | Integração contínua (CI) | concluído | M | [ci](../openspec/changes/archive/2026-12-01-ci/proposal.md) |
| R7 | Exposição a partir de fontes reais | concluído em 2026-12-16 | G | [exposure-adapters](../openspec/changes/archive/2026-12-16-exposure-adapters/proposal.md) |
| R8 | Fluxos de rede: fatos, destinos externos e conexões | concluído | G | [network-flows](../openspec/changes/archive/2026-12-01-network-flows/proposal.md) |
| R9 | Eventos do SecOps na investigação | fase 1 concluída; fase 2 depende do aval da segurança | G | [secops-events](../openspec/changes/archive/2026-12-09-secops-events/proposal.md) (fase 1 de 2) |
| R10 | Padrões de triagem para outros observáveis | concluído | M | [more-triage-patterns](../openspec/changes/archive/2026-12-01-more-triage-patterns/proposal.md) |
| R11 | Sugestão de potes de ouro | concluído | M | [crown-jewel-suggestions](../openspec/changes/archive/2026-12-09-crown-jewel-suggestions/proposal.md) |
| R12 | Novas capacidades no servidor MCP | concluído | M | [mcp-triage-and-paths](../openspec/changes/archive/2026-12-09-mcp-triage-and-paths/proposal.md) |
| R13 | Carga em fluxo | concluído | M | [streaming-load](../openspec/changes/archive/2026-12-09-streaming-load/proposal.md) |
| R14 | Busca de entidade com índice de texto | concluído | P | [entity-search-index](../openspec/changes/archive/2026-12-09-entity-search-index/proposal.md) |
| R15 | Servidor de linguagem com as gramáticas do projeto | concluído | M | [lsp-registered-grammars](../openspec/changes/archive/2026-12-09-lsp-registered-grammars/proposal.md) |
| R17 | Movimento lateral nos caminhos de ataque | concluído | M | [lateral-movement](../openspec/changes/archive/2026-12-01-lateral-movement/proposal.md) |
| R18 | Resolução por endereço e instante nos adaptadores da COGL | concluído | M | [adapter-time-resolution](../openspec/changes/archive/2026-12-09-adapter-time-resolution/proposal.md) |
| R19 | Agentes guiados pela ontologia | concluído | M | [ontology-grounded-agents](../openspec/changes/archive/2026-12-01-ontology-grounded-agents/proposal.md) |
| R20 | Mapa de cobertura do ATT&CK | concluído | M | [attack-coverage](../openspec/changes/archive/2026-12-01-attack-coverage/proposal.md) |
| R21 | Padrões das técnicas cobertas do ATT&CK | concluído (dois lotes) | M | [attack-covered-patterns](../openspec/changes/archive/2026-12-02-attack-covered-patterns/proposal.md), [more-technique-patterns](../openspec/changes/archive/2026-12-02-more-technique-patterns/proposal.md) |
| R22 | Logs de acesso a dados | concluído | M | [data-access-logs](../openspec/changes/archive/2026-12-09-data-access-logs/proposal.md) |
| R23 | Configuração de recursos e do provedor de identidade | concluído em 2026-12-17 (duas fases) | G | [resource-config](../openspec/changes/archive/2026-12-16-resource-config/proposal.md), [identity-provider-config](../openspec/changes/archive/2026-12-17-identity-provider-config/proposal.md) |
| R24 | Métricas de uso e de custo | ideia | M | `usage-metrics` |
| R25 | Conferir o que fica no grafo e o que fica no Elasticsearch | concluído | P | [storage-split-check](../openspec/changes/archive/2026-12-09-storage-split-check/proposal.md) |
| R26 | Acessos observados na tela, ao lado da permissão | concluído | M | [observed-access-view](../openspec/changes/archive/2026-12-09-observed-access-view/proposal.md) |
| R27 | Bases públicas de logs reais para testar o pipeline | concluído (segunda fatia) | M | [public-datasets](../openspec/changes/archive/2026-12-09-public-datasets/proposal.md) |
| R28 | Assistente de Cypher em linguagem natural | concluído | M | [cypher-assistant](../openspec/changes/archive/2026-12-09-cypher-assistant/proposal.md) |
| R29 | Chamadas negadas no adaptador de CloudTrail | concluído | P | [cloudtrail-denied-calls](../openspec/changes/archive/2026-12-09-cloudtrail-denied-calls/proposal.md) |
| R30 | Uma pessoa em vários provedores de identidade | ideia | M | `person-identity-linking` |

**Decisões que são suas, fora das changes:**
- **As propostas pendentes da descoberta** (`proposals/pending/`) esperam revisão e aprovação ou rejeição. Ninguém aprova em nome do aprovador.
- **Dados reais** dependem do aval da segurança. Até lá, tudo roda nos dados sintéticos, e os itens R7 e R9 só chegam até o ensaio.

---

## Agora

### R1. Caminhos de ataque
**Estado:** concluído em 2026-12-01 · **Change:** [attack-paths](../openspec/changes/archive/2026-12-01-attack-paths/proposal.md) · **Tamanho:** G

A ontologia passa a representar duas coisas que hoje não tem:
- **a exposição à internet:** o nó `Internet`, a porta de entrada `EntryPoint` e as arestas `EXPOSES` e `ROUTES_TO`;
- **os potes de ouro:** declarados em `crown_jewels.yaml`, mudando só por proposta.

Os caminhos de ataque vão da internet ao pote de ouro, passando por recursos com achados exploráveis. Cada caminho tem uma nota explicada, aparece numa tela própria e entra na triagem.

**De onde veio:** na triagem com o modelo real, o agente apontou que a ontologia não tem exposição nem o que é mais importante proteger.

### R2. Arquivar a change da triagem e publicar o branch
**Estado:** concluído em 2026-12-01 · **Tamanho:** P

- **Arquivar:** a change `triage-and-pattern-assistant` está implementada (24 de 24 tarefas) e falta arquivá-la, o que leva as specs `triage-assistant` e `pattern-assistant` para `openspec/specs/`.
- **Publicar:** o branch `triage-and-pattern-assistant` e os commits `ee7b12a` e `1c4f654` do `master` ainda não estão no GitHub.

Isso é arrumação, não precisa de change.

## Próximo

### R16. Agente de investigação generalista
**Estado:** fases 1 e 2 concluídas em 2026-12-01 ([investigation-agent](../openspec/changes/archive/2026-12-01-investigation-agent/proposal.md), [investigation-delegation](../openspec/changes/archive/2026-12-01-investigation-delegation/proposal.md)); fase 3 como ideia · **Change:** `investigation-agent`, em fases · **Tamanho:** G · **Depende de:** R4 (limites), para as consultas livres

**A ideia:** um agente de conversa que recebe qualquer pergunta sobre os dados e tenta ao máximo respondê-la:
- **procura os dados** com as ferramentas que já existem: ontologia, padrões, travessia, fatos e caminhos de ataque;
- **consulta livre** quando nenhum padrão serve: Cypher só de leitura e consultas limitadas ao Elasticsearch;
- **pergunta ao usuário** quando há ambiguidade, e continua a conversa com a resposta;
- **delega** a agentes especialistas: triagem, rascunho de padrão e um especialista em consultas (Cypher e Elasticsearch);
- **responde** com a evidência conferida, as consultas que rodou e o que não conseguiu responder;
- **mostra o grafo do que encontrou** junto da resposta. Por exemplo:
  - "quais as service accounts deste recurso": o recurso e as identidades ligadas por `USES_IDENTITY`;
  - "quais as vulnerabilidades deste recurso": o recurso e os achados ligados por `AFFECTS`.

  Os fatos vivem no Elasticsearch, não no grafo, então entram como nós do resultado, com outra cor e a aresta tracejada. Cada grafo é montado pelo servidor a partir do que as ferramentas devolveram, nunca desenhado pelo modelo.

  O grafo da resposta é **explorável**:
  - clicar num nó expande o próximo nível, com os vizinhos em vigor no horário da conversa e a proposta em teste escolhida, pela mesma API da tela Grafo;
  - um nó com muitos vizinhos mostra o total e o filtro por relação;
  - num recurso, dá para trazer também os achados, incidentes e riscos;
  - num fato, aparecem os alvos dele;
  - a expansão não passa pelo agente: não gasta tokens nem manda dados à API da Anthropic;
  - um botão "perguntar sobre este nó" leva o nó de volta à conversa, quando a pessoa quer que o agente continue dali.

**Fases** (cada uma pode ser uma change):
1. **Conversa, consultas e grafo do resultado.** Uma tela de conversa com sessões guardadas, as ferramentas atuais mais Cypher e Elasticsearch só de leitura, a pergunta ao usuário e o grafo do que foi encontrado em cada resposta. As citações são conferidas como na triagem.
2. **Delegação.** A triagem, o assistente de padrões e o especialista em consultas viram ferramentas do agente principal. Cada um roda com as suas ferramentas e limites e devolve um resultado estruturado, num só nível de delegação, com orçamento total de rodadas, tempo e tokens.
3. **Fontes externas por MCP.** O agente vira cliente de outros servidores MCP, como o do SecOps (R9). O próprio agente também poderia ser exposto pelo nosso servidor MCP (R12).

**De onde veio:** a conversa depois dos caminhos de ataque (2026-11-30).

### R3. Desambiguar o alvo pelo escopo no adaptador
**Estado:** concluído em 2026-12-01 · **Change:** [adapter-scope-field](../openspec/changes/archive/2026-12-01-adapter-scope-field/proposal.md) · **Tamanho:** M

**O problema:** o adaptador `tenable_vm` liga o achado à VM pelo nome, sem conta nem projeto. No GCP o nome só é único dentro do projeto, e com muitos projetos 7,1% dos achados ficaram sem alvo no teste de volume.

**A ideia:** acrescentar à COGL um `scope_field` no adaptador, por exemplo `scope_field: cloud.account.id`, que restringe os candidatos aos do escopo do documento. É uma mudança da linguagem.

**De onde veio:** [experiments/volume/RELATORIO.md](../experiments/volume/RELATORIO.md), problema 1.

### R4. Limites nas listas que ainda não têm
**Estado:** concluído em 2026-12-01 · **Change:** [bounded-lists](../openspec/changes/archive/2026-12-01-bounded-lists/proposal.md) · **Tamanho:** M

**O problema:** o IP sem rede devolveu 2.000 candidatos na escala de 1.000. O servidor MCP corta pelo tamanho da resposta, mas o endpoint de travessia do portal devolve todos.

**A ideia:** é uma regra do projeto que todo resultado cortado venha com o total encontrado e o que ficou de fora, e que a tela mostre "mostrando N de M" de forma visível. Já fazem isso a vizinhança, as ferramentas dos agentes e os caminhos de ataque. Faltam:

| Onde | Corte | O que aparece hoje |
|---|---|---|
| Candidatos de um IP sem rede (travessia) | nenhum | todos, sem limite |
| Fatos da tela Travessia | 200 por grupo, 8 listados | "(200)" quando há mais |
| Tela Cypher | 1.000 linhas no servidor, 200 na tela | só um aviso de "cortado" |
| Busca de entidade | 20 | nada |
| Defeitos na tela Ontologia | 50 listados | nada |
| Lista de triagens e rascunhos | 100 | nada |
| Resultados guardados dos agentes | 500 | nada |
| Busca por nome de recurso (travessia) | nenhum | todos, sem limite |

**De onde veio:** relatório de volume, problema 6.

### R5. Cálculos pesados em segundo plano
**Estado:** concluído em 2026-12-01 · **Change:** [background-computations](../openspec/changes/archive/2026-12-01-background-computations/proposal.md) · **Tamanho:** M

**O problema:** com 118 mil nós, os defeitos do grafo levam 12 s por chamada, porque leem o grafo inteiro, e a descoberta leva 38 s. Os caminhos de ataque (R1) tendem ao mesmo.

**A ideia:** calcular esses três depois de cada carga, como trabalho em segundo plano, e guardar o resultado com a versão da ontologia. O portal passa a mostrar o último resultado e quando ele foi calculado.

**De onde veio:** relatório de volume, problema 5; fora do escopo do R1.

### R6. Integração contínua
**Estado:** concluído em 2026-12-01 · **Change:** [ci](../openspec/changes/archive/2026-12-01-ci/proposal.md) · **Tamanho:** M

**O problema:** hoje as suítes (cerca de 300 testes do projeto e 184 da COGL, `refdocs --check`, `tsc`) só rodam à mão.

**A ideia:** rodá-las a cada push, com o Neo4j e o Elasticsearch em serviços do CI e os dados sintéticos gerados no próprio job. Os testes da interface (Playwright e Keycloak) e os que chamam a API da Anthropic ficam de fora ou num job separado.

## Depois

### R7. Exposição a partir de fontes reais
**Estado:** concluído em 2026-12-16 · **Change:** [exposure-adapters](../openspec/changes/archive/2026-12-16-exposure-adapters/proposal.md) · **Tamanho:** G · Dados reais dependem do aval da segurança; o fim da exposição pelo histórico de configuração veio no R23, fase 1

**A ideia:** um adaptador por fonte, gerando as mesmas arestas `EXPOSES` e `ROUTES_TO` dos dados sintéticos:
- **Cartography:** load balancers, listeners e security groups com regras `0.0.0.0/0`;
- **CSPM:** buckets e bancos públicos, IPs públicos;
- **Kubernetes:** os objetos `Ingress` e os `Service` do tipo `LoadBalancer`.

**O primeiro passo** é o ensaio com o Cartography contra o cluster kind, que já existe. Dados reais precisam do aval da segurança.

### R8. Fluxos de rede
**Estado:** concluído em 2026-12-01 · **Change:** [network-flows](../openspec/changes/archive/2026-12-01-network-flows/proposal.md) · **Tamanho:** G · O movimento lateral nos caminhos ficou para o R17

**O problema:** a ontologia não tem fluxos de rede.

**A ideia:**
- uma relação entre recursos (por exemplo `CONNECTS_TO`), com porta, protocolo e período, vinda de flow logs ou das regras de security group entre recursos;
- um salto opcional no padrão `CAMINHO-ATAQUE`, de um recurso explorável para outro;
- na triagem, a resposta a "para onde o endereço se conectou".

**De onde veio:** a lacuna de modelo que o agente apontou na triagem; fora do escopo do R1.

### R9. Eventos do SecOps na investigação
**Estado:** fase 1 concluída em 2026-12-09, com eventos sintéticos ([secops-events](../openspec/changes/archive/2026-12-09-secops-events/proposal.md)); fase 2 (a consulta real ao SecOps, a ferramenta no MCP e o mapa de cobertura) depende do aval da segurança · **Change:** `secops-events`, em fases · **Tamanho:** G

**O problema:** a seção `activity` dos padrões (o que procurar nos eventos) é só texto, e o agente não consulta eventos. A triagem responde "quem é e o que alcança", mas não "o que aconteceu".

**A ideia:** uma ferramenta somente leitura que consulta os eventos do Google SecOps no período do alerta, guiada pela seção `activity`. Precisa de acesso ao SecOps e do aval da segurança. Pode começar com eventos sintéticos.

**No mapa de cobertura do ATT&CK** ([cobertura-attack.md](cobertura-attack.md)), os eventos do SecOps são três dos dados que faltam: eventos de API da cloud (`cloud_api_events`, de que 58 técnicas da matriz de cloud dependem), eventos de autenticação (`auth_events`) e telemetria de host (`host_telemetry`). Os eventos de API são a fonte que mais destrava técnicas.

**De onde veio:** a conversa sobre o agente de triagem.

### R10. Padrões de triagem para outros observáveis
**Estado:** concluído em 2026-12-01 · **Change:** [more-triage-patterns](../openspec/changes/archive/2026-12-01-more-triage-patterns/proposal.md) · **Tamanho:** M

**Antes** havia só `TRIAGEM-IP` e `TRIAGEM-RECURSO`; agora há também `TRIAGEM-IDENTIDADE`, `TRIAGEM-CREDENCIAL` e `TRIAGEM-IMAGEM`.

**A ideia:** padrões de triagem para identidade (quem é, o que assume, o que alcança, quem a usa), credencial e imagem (onde roda, de qual repositório vem). O assistente de padrões pode rascunhá-los, e eles entram pelas propostas de edição.

### R11. Sugestão de potes de ouro
**Estado:** concluído em 2026-12-09 · **Change:** [crown-jewel-suggestions](../openspec/changes/archive/2026-12-09-crown-jewel-suggestions/proposal.md) · **Tamanho:** M · **Depende de:** R1

**Feito:** a tela de caminhos lista os bancos e buckets sem pote, com cinco sinais e a evidência de cada um (classificação, risco da unidade, escrita, uso observado e nome). A sugestão vira proposta só quando uma pessoa a completa no Editor e salva; o servidor recalcula os sinais em `evidence.suggested_by`. Ficou de fora: propostas pendentes criadas sozinhas, porque a declaração precisa de motivo, dono e impacto.

**A ideia original:** os potes de ouro continuam declarados por pessoas, mas o sistema sugere candidatos como propostas pendentes, cada um com a evidência. Os sinais seriam:
- classificação de dados vinda das fontes;
- riscos ligados à unidade de negócio;
- muitas identidades com escrita no recurso;
- nomes e tags.

As sugestões passam pela mesma revisão da edição.

### R12. Novas capacidades no servidor MCP
**Estado:** concluído em 2026-12-09 · **Change:** [mcp-triage-and-paths](../openspec/changes/archive/2026-12-09-mcp-triage-and-paths/proposal.md) · **Tamanho:** M · **Depende de:** R1

**Hoje** o servidor MCP tem as quatro ferramentas de investigação.

**A ideia:** expor também os caminhos de ataque e talvez a triagem, com o mesmo limite e a mesma auditoria. Isso muda o contrato do MCP, então pede uma spec própria.

**Feito:** o servidor MCP tem seis ferramentas. `attack_paths` devolve os caminhos que passam pelas entidades ou, sem entidades, os de maior prioridade, com filtro por pote de ouro. `crown_jewel_suggestions` devolve as sugestões de potes de ouro com os sinais. As duas respeitam a proposta fixada, inclusive os potes de uma edição. A triagem chega pelos padrões `TRIAGEM-*` com `traverse`, e as instruções do servidor dizem isso. O assistente de triagem do portal ficou de fora, porque chama um modelo de linguagem.

### R13. Carga em fluxo
**Estado:** concluído em 2026-12-09 · **Change:** [streaming-load](../openspec/changes/archive/2026-12-09-streaming-load/proposal.md) · **Tamanho:** M

**O problema:** a carga monta tudo em memória antes de gravar. Ela usa uns 7 KB por documento: 1,7 GB de pico na escala de 1.000 e 8,1 GB no flaws.cloud (1,17 milhão de chamadas), que parou com 6 GB de limite.

**A ideia:** ler cada fonte bruta em fluxo e adaptar e gravar em lotes, com a memória presa ao tamanho do lote. O índice das entidades continua inteiro na memória, porque o grafo é pequeno.

**De onde veio:** relatório de volume, problema 7, e a segunda fatia do R27 (2026-12-09, [relatório](../experiments/public-datasets/RELATORIO.md)), que tinha registrado o mesmo problema como R30. Os dois foram juntados aqui.

### R14. Busca de entidade com índice de texto
**Estado:** concluído em 2026-12-09 · **Change:** [entity-search-index](../openspec/changes/archive/2026-12-09-entity-search-index/proposal.md) · **Tamanho:** P

**O problema:** a busca de entidade do portal usa `CONTAINS` sem índice, então cresce com o grafo.

**A ideia:** um índice de texto no Neo4j para `id` e `name`. Isso ficou mais visível agora que a travessia sugere entidades enquanto a pessoa digita.

**De onde veio:** relatório de volume ("o que cresce com o total").

### R15. Servidor de linguagem com as gramáticas do projeto
**Estado:** concluído em 2026-12-09 · **Change:** [lsp-registered-grammars](../openspec/changes/archive/2026-12-09-lsp-registered-grammars/proposal.md) · **Tamanho:** M

**O problema:** o servidor de linguagem da COGL só analisa `ontology.yaml`, `adapters/*.yaml` e `patterns/*.yaml`. Os arquivos do projeto com gramática própria, como `crown_jewels.yaml`, os casos e as propostas, não têm erro enquanto se digita. O erro só aparece ao salvar.

**A ideia:** a COGL aceitaria uma lista de gramáticas extras na configuração do servidor, com o padrão de arquivo de cada uma, e daria pelo menos os erros de forma e o autocomplete das chaves.

**Feito:** o servidor aceita gramáticas extras nas opções de inicialização (`grammars`, com o tipo, o JSON Schema e os padrões de arquivo). Os arquivos delas têm os erros de YAML e de forma enquanto se digita, o autocomplete das chaves e a descrição ao passar o mouse. A extensão do VS Code tem `cogl.grammars`, e o projeto declara em `.vscode/settings.json` os potes de ouro, os casos e as propostas. No Editor do portal, o `crown_jewels.yaml` tem os erros enquanto se digita. Ficou de fora: as conferências de significado (como o id repetido), que continuam ao salvar.

**De onde veio:** a tarefa 4.3 de `attack-paths`.

### R17. Movimento lateral nos caminhos de ataque
**Estado:** concluído em 2026-12-01 · **Change:** [lateral-movement](../openspec/changes/archive/2026-12-01-lateral-movement/proposal.md) · **Tamanho:** M · **Depende de:** R1, R8

**A ideia:** com as conexões `CONNECTS_TO` do R8, o padrão `CAMINHO-ATAQUE` ganha um salto opcional: de um recurso exposto e explorável para outro recurso com que ele fala. A partir dele seguem a identidade e o alcance desse segundo recurso. A nota precisa de um fator para o salto lateral.

**De onde veio:** ficou fora do escopo do R8.

### R18. Resolução por endereço e instante nos adaptadores da COGL
**Estado:** concluído em 2026-12-09 · **Change:** [adapter-time-resolution](../openspec/changes/archive/2026-12-09-adapter-time-resolution/proposal.md) · **Tamanho:** M

**O problema:** os adaptadores da COGL resolvem a entidade de um documento por um campo e uma chave, sem tempo. Por isso os fluxos de rede do R8 entram por uma etapa própria (`context/flows.py`), e não por um adaptador declarado.

**A ideia:** uma normalização ou chave do tipo "endereço nesta rede neste instante" na linguagem, para que uma fonte de fluxos ou de logs com IP seja só um adaptador.

**De onde veio:** a decisão de design do R8.

**Feito:** a COGL ganhou `address` na entidade, com `network`, `at` e `external`; `summary` na regra; e `links` e `title` no fato. Uma entidade com `address` resolve para o recurso que tinha o IP naquele instante. Um endereço interno sem dono fica pendente como `no_holder`. Os fluxos entram pelo adaptador `vpc_flow`, e `context/flows.py` saiu. A carga nova deu os mesmos fatos, nós externos e arestas `CONNECTS_TO` da carga anterior, e os fatos de fluxo agora também levam o dono e a BU do alvo. A descoberta ainda não propõe entidades por endereço.

### R19. Agentes guiados pela ontologia
**Estado:** concluído em 2026-12-01 · **Change:** [ontology-grounded-agents](../openspec/changes/archive/2026-12-01-ontology-grounded-agents/proposal.md) · **Tamanho:** M

**O problema:** o agente de investigação e o especialista em consultas usam a ontologia só se o modelo resolver chamar `describe_ontology`. Nas verificações com o modelo real, às vezes ele foi direto ao Cypher. E a ferramenta não diz o bastante para decidir **onde** e **como** consultar: o índice de cada tipo de fato, o campo que liga o fato ao grafo, os atributos e a vigência das arestas, as convenções do Cypher, as descrições inteiras e os padrões. Uma consulta com uma relação que não existe volta vazia, em vez de dar erro.

**A ideia:**
1. **A ontologia sempre no contexto:** um resumo gerado das declarações (`ontology.yaml`, padrões, potes de ouro) entra no prompt de sistema, na parte cacheada. Ele acompanha cada aprovação e, com uma edição em teste, mostra a ontologia editada.
2. **Planejar antes de consultar:** o agente declara quais tipos e relações a pergunta envolve, em qual base cada um está e qual caminho usa (um padrão, a travessia, o Cypher ou a busca nos fatos). O plano aparece na resposta.
3. **Conferir a consulta contra a ontologia antes de rodar:** rótulos e relações do Cypher, e índices e campos da busca, checados contra as declarações. Um nome desconhecido volta como erro, com a sugestão do nome certo.
4. **O mesmo para os especialistas.**

**De onde veio:** a conversa de 2026-12-01, depois da delegação.

### R20. Mapa de cobertura do ATT&CK
**Estado:** concluído em 2026-12-01 · **Change:** [attack-coverage](../openspec/changes/archive/2026-12-01-attack-coverage/proposal.md) · **Tamanho:** M

**A ideia:** classificar cada técnica da matriz de cloud (IaaS) do ATT&CK pelo que o grafo e os fatos conseguem investigar (coberta, só contexto ou precisa de dados) e dizer quais dados faltam. O mapa fica em `docs/attack-coverage/coverage.yaml`, e a página [cobertura-attack.md](cobertura-attack.md) é gerada dele e conferida no CI.

**De onde veio:** a pergunta de 2026-12-01 sobre escrever padrões para todas as técnicas do ATT&CK.

### R21. Padrões das técnicas cobertas do ATT&CK
**Estado:** concluído · **Changes:** [attack-covered-patterns](../openspec/changes/archive/2026-12-02-attack-covered-patterns/proposal.md), [more-technique-patterns](../openspec/changes/archive/2026-12-02-more-technique-patterns/proposal.md) · **Tamanho:** M · **Depende de:** R20

**A ideia:** escrever, em lotes, os padrões das técnicas que o mapa marca como cobertas ou de contexto útil, cada um com um caso de teste e o valor esperado no gabarito, como os padrões de triagem. Os primeiros candidatos são `T1190`, `T1048`, `T1552.001`, `T1530` e `T1021`. Se o cenário sintético não tiver dados para uma técnica, isso aparece na hora, e decidimos se vale gerar dados.

**De onde veio:** o R20, etapa 2.

**O que foi feito (primeiro lote):** os padrões `T1190`, `T1048`, `T1552.001`, `T1530` e `T1021`, cada um com um caso em `cases/` e o gabarito em `expected_techniques` (`synthetic/generate.py`). Nenhum precisou de dado sintético novo. O mapa nomeia os cinco, e a `T1530` e a `T1021` continuam "só contexto". 

**O que foi feito (segundo lote, [more-technique-patterns](../openspec/changes/archive/2026-12-02-more-technique-patterns/proposal.md)):** os padrões `T1078` (a partir da identidade), `T1199` (os dois lados da confiança), `T1552.005` (da instância exposta até a identidade que os metadados entregam) e `T1485` (os dados que a identidade pode destruir). Cada um tem um caso em `cases/` e o gabarito em `expected_techniques`. Os quatro continuam "só contexto" no mapa.

**Pendências deixadas pelo segundo lote:**
- **Plantar um achado de SSRF.** O cenário não tem esse achado, então o caso da `T1552.005` não mostra a falha que dá nome à técnica. O achado iria no repositório ou na imagem do `api-checkout`. Plantá-lo obriga a regravar os casos de `T1190` e `T1552.001` e a conferir o gabarito dos caminhos de ataque.
- **Filtrar o alcance pelo nível de acesso.** A `T1485` mostra leitura e escrita juntas. Separar as duas exige que a travessia filtre pelo atributo `level` da aresta, ou que a ferramenta `traverse` mostre esse atributo.

### R22. Logs de acesso a dados
**Estado:** concluído · **Change:** [data-access-logs](../openspec/changes/archive/2026-12-09-data-access-logs/proposal.md) · **Tamanho:** M

**A ideia:** carregar leituras e escritas em buckets e bancos (S3 access logs, Data Access logs, auditoria de banco) como fatos ligados ao recurso e à identidade. É o dado que falta para dizer se alguém de fato leu um pote de ouro (`T1530`, `T1213`, `T1485`).

**De onde veio:** o mapa de cobertura (R20), dado `data_access_logs`.

**O que foi feito:**
- o tipo de fato `DataAccess`, no índice `data_access`, com o recurso como alvo e a identidade como ator;
- na COGL, três palavras opcionais: `field` na relação de fatos (`PERFORMED_BY` busca pelo ator), `actor` no fato do adaptador e `within` no grupo de fatos do padrão. Também a normalização `assumed_role_arn`;
- duas fontes sintéticas com adaptadores, `cloudtrail_data` (S3) e `db_audit` (RDS), com a história da madrugada do alerta;
- os grupos de acesso nos padrões `T1530` e `T1485`, com os casos regravados;
- no mapa, a `T1530`, a `T1213.006` e a `T1491` passam a cobertas;
- na descoberta, uma fonte cujo adaptador declara um ator é tratada como log: ela não gera proposta de relação de grafo, e o relatório registra o descarte com o motivo `event_log`.

**Fica para depois:**
- mostrar os acessos na tela de exploração e no grafo da resposta do agente, ao lado da permissão. Isso virou o R26;
- uma fonte de log nova, sem adaptador ainda, não é reconhecida como log pela descoberta, que volta a propor relações a partir dela. Hoje a proteção depende de alguém escrever o adaptador com o ator.

**Decisão (2026-12-02):** os acessos ficam só no Elasticsearch, como fatos com o recurso como alvo e a identidade como ator. Nada vai para o Neo4j, nem um resumo: o volume de logs não deve crescer o banco de grafo. Se um dia o grafo precisar do acesso real, um resumo limitado por par de identidade e recurso vira uma decisão separada.

**Decisão (2026-12-09):** o grafo guarda quem *pode* acessar (a permissão, `ACCESSES`), e o Elasticsearch guarda quem *de fato* acessou (o log, `DataAccess`). O motivo principal é o significado, mais que o volume:
- a carga deduplica as arestas por par, então uma relação vinda do log seria uma aresta por par de identidade e recurso, e não uma por evento;
- o problema é que `ACCESSES` é permissão, e os padrões e os caminhos de ataque a percorrem como permissão. Uma aresta vinda do log misturaria "acessou" com "pode acessar", e um acesso indevido apareceria nos caminhos como se fosse uma permissão concedida;
- uma aresta vinda do log também guardaria só o primeiro acesso, sem fim (`until` vazio), e ficaria no grafo depois que o acesso parasse.

Quem acessou vem de uma busca no Elasticsearch. A tela pode desenhar esses acessos sem gravá-los no Neo4j (R26).

### R23. Configuração de recursos e do provedor de identidade
**Estado:** concluído; fase 1 (recursos) em 2026-12-16 e fase 2 (provedor de identidade) em 2026-12-17 · **Change:** [resource-config](../openspec/changes/archive/2026-12-16-resource-config/proposal.md), [identity-provider-config](../openspec/changes/archive/2026-12-17-identity-provider-config/proposal.md) · **Tamanho:** G

**Fases:**
1. **Recursos** (`resource-config`): o histórico de configuração como fato `ConfigChange`, snapshots e backups no grafo, a região do recurso e o fim da exposição tirado do histórico.
2. **Provedor de identidade** (`identity-provider-config`): o Keycloak, o Google Workspace e o Entra ID do ambiente, mais o IAM da AWS. Entram no grafo os provedores, a federação com as contas, as pessoas com o MFA, as roles de SSO e as políticas de acesso condicional, e cada mudança dessa configuração vira um fato `ConfigChange`. O exportador do Keycloak foi provado no Keycloak local; os do Workspace, do Entra e do IAM dependem de acesso real.

**A ideia:** trazer a configuração e o histórico de configuração dos recursos (AWS Config, Asset Inventory: logs ligados, gatilhos, snapshots, backups, região) e a do provedor de identidade (MFA, acesso condicional, federação). Pede tipos novos na ontologia, como cofre de segredos, snapshot e backup, que o mapa lista como lacunas de modelo.

**De onde veio:** o mapa de cobertura (R20), dados `resource_config` e `identity_provider_config`.

### R24. Métricas de uso e de custo
**Estado:** ideia · **Change sugerida:** `usage-metrics` · **Tamanho:** M

**A ideia:** métricas de CPU, rede e custo por recurso, para as técnicas de impacto que só aparecem no consumo: negação de serviço e uso indevido de recursos (`T1496`, `T1498`, `T1499`).

**De onde veio:** o mapa de cobertura (R20), dado `metrics`.


### R25. Conferir o que fica no grafo e o que fica no Elasticsearch
**Estado:** concluído em 2026-12-09 · **Change:** [storage-split-check](../openspec/changes/archive/2026-12-09-storage-split-check/proposal.md) · **Tamanho:** P

**A regra:** o Neo4j guarda a estrutura (entidades e relações que mudam pouco, como quem pode acessar o quê); o Elasticsearch guarda os logs e os fatos (achados, incidentes, riscos, fluxos, acessos), que são muitos e chegam o tempo todo.

**A ideia:** conferir, tipo a tipo e relação a relação, se cada coisa está no lugar certo, e transformar a regra em verificação:
- na ontologia, todo tipo e relação que vem de log ou evento declara `storage: facts`;
- uma conferência na carga ou no CI compara o número de nós e arestas do Neo4j com o tamanho dos índices de fatos, e avisa quando o grafo cresce com o volume de eventos e não com o número de entidades;
- rever os resumos que já estão no grafo, a começar pelas arestas `CONNECTS_TO` dos fluxos (R8): com flow logs reais, o número de pares de origem, destino, porta e protocolo pode ser grande, principalmente para destinos externos. Medir no teste de volume e decidir se o resumo fica, ganha um corte ou sai do grafo.

**De onde veio:** a conversa sobre o R22 (2026-12-02), com a preocupação de não levar logs ao banco de grafo.

**Resultado da medida (2026-12-09):** com 10.000 destinos externos diferentes, 98% dos nós do grafo viram `ExternalEndpoint` e as duas origens concentram 8.337 arestas `CONNECTS_TO` ([relatório de volume](../experiments/volume/RELATORIO.md)). O resumo entre recursos internos fica. O dos destinos externos precisa mudar antes de receber flow logs reais. As opções estão no relatório: só nos fatos, corte com total, ou agregar por rede. A escolha fica para uma change própria, de preferência depois de medir com o LANL (R27).

**Falso positivo encontrado e corrigido (2026-12-09, change [storage-check-hubs](../openspec/changes/archive/2026-12-09-storage-check-hubs/proposal.md)):** na escala de 1.000, a conferência avisa `EXPOSES` (4.000 arestas saindo do único nó `Internet`) e `AUTHENTICATES_AS` (1.000). São hubs legítimos, que crescem com as entidades. A média por nó de origem precisa de uma exceção para esses hubs, ou de outra medida, como arestas por entidade do grafo em vez de por origem. A conferência passou a dividir as arestas pelo maior entre origens e destinos distintos: o hub fica perto de 1, e arestas repetidas entre os mesmos nós continuam avisando.

### R26. Acessos observados na tela, ao lado da permissão
**Estado:** concluído em 2026-12-09 · **Change:** [observed-access-view](../openspec/changes/archive/2026-12-09-observed-access-view/proposal.md) · **Tamanho:** M

**A ideia:** a tela de exploração do grafo e o grafo da resposta do agente desenham, além da permissão que vem do Neo4j, os acessos que de fato aconteceram, montados na hora a partir do índice `data_access`. Nada disso é gravado no Neo4j. Com as duas relações na mesma tela, a comparação aparece sozinha:
- tem permissão e acessou;
- tem permissão e nunca usou;
- acessou sem permissão no grafo, que é o caso mais interessante para a segurança.

**Como:**
- **agregado, nunca evento por evento:** uma aresta por par de identidade e recurso, com a contagem, o primeiro e o último acesso e as operações. A agregação no Elasticsearch é a mesma que o agente já faz pela busca (por `context.actor.id` e `context.target.id`);
- **sempre numa janela de tempo**, a do instante da investigação ou uma escolhida na tela;
- **com corte e total:** se houver mais pares que o limite, a tela mostra "N de M";
- **com estilo diferente**, por exemplo uma aresta tracejada, para não se confundir com a relação do grafo, e com a origem (log) no detalhe da aresta;
- os nós de identidade e recurso são os do grafo, achados pelo ID. Um ator ou alvo que o grafo não conhece aparece como nó só da tela, marcado como desconhecido.

**O limite:** como os acessos não estão no Neo4j, a travessia e os caminhos de ataque não passam por eles. Um caminho do tipo "acessou A e depois B" precisa ser montado juntando o grafo e o Elasticsearch, e não sai de uma consulta Cypher. Para a investigação isso basta, porque a pergunta parte de um recurso ou de uma identidade, numa janela.

**De onde veio:** a conversa sobre o R22 (2026-12-09): o grafo fica com a permissão, e o acesso observado vem do log.

### R28. Assistente de Cypher em linguagem natural
**Estado:** concluído em 2026-12-09 · **Change:** [cypher-assistant](../openspec/changes/archive/2026-12-09-cypher-assistant/proposal.md) · **Tamanho:** M

**O problema:** a tela Cypher só serve a quem sabe Cypher e conhece os nomes da ontologia, a vigência das arestas e o que fica no grafo e o que fica no Elasticsearch.

**A ideia:** um campo na tela Cypher em que a pessoa escreve a pergunta em português. O assistente devolve a consulta, uma explicação e as suposições. A consulta vai para o editor, e só roda quando a pessoa clica em Executar.

**Como:**
- o contexto do modelo é o guia da ontologia vigente (R19), nunca as linhas do grafo nem os fatos;
- a consulta é conferida contra a ontologia antes da entrega, e volta ao modelo quando um nome não existe;
- a execução usa o mesmo caminho somente leitura de hoje, com limite de tempo, "N de M" e auditoria;
- uma pergunta sobre achados, incidentes ou fluxos recebe a indicação do índice e da tela Investigar, e não uma consulta inventada;
- papel testador, o mesmo da tela Cypher; sem `ANTHROPIC_API_KEY`, o assistente fica desligado;
- testes com respostas gravadas da API, e um teste ao vivo que se pula sem chave.

**De onde veio:** pedido de 2026-12-09, para quem investiga e não sabe Cypher.
---

## Concluído

| Item | Change | Data |
|---|---|---|
| Servidor MCP de investigação | `incident-mcp-server` (arquivada) | 2026-11-29 |
| Portal da ontologia | `ontology-portal` (arquivada) | 2026-11-29 |
| Linguagem da ontologia (COGL) e ferramentas | `ontology-language`, `cogl-tooling` (arquivadas) | 2026-11-29 |
| Descoberta da ontologia | `ontology-discovery` (arquivada) | 2026-11-29 |
| Assistente de triagem e de padrões, travessia a partir de qualquer recurso, zoom do grafo | `triage-and-pattern-assistant` (arquivada) | 2026-12-01 |
| Caminhos de ataque: exposição, potes de ouro e caminhos (R1) | `attack-paths` (arquivada) | 2026-12-01 |
| Totais em todo resultado cortado (R4) | `bounded-lists` (arquivada) | 2026-12-01 |
| Agente de investigação, fase 1 (R16) | `investigation-agent` (arquivada) | 2026-12-01 |
| Integração contínua (R6) | `ci` (arquivada) | 2026-12-01 |
| Agente de investigação, fase 2: delegação a especialistas (R16) | `investigation-delegation` (arquivada) | 2026-12-01 |
| Fluxos de rede (R8) | `network-flows` (arquivada) | 2026-12-01 |
| Alvo desambiguado pelo escopo no adaptador (R3) | `adapter-scope-field` (arquivada) | 2026-12-01 |
| Agentes guiados pela ontologia (R19) | `ontology-grounded-agents` (arquivada) | 2026-12-01 |
| Movimento lateral nos caminhos de ataque (R17) | `lateral-movement` (arquivada) | 2026-12-01 |
| Cálculos pesados em segundo plano (R5) | `background-computations` (arquivada) | 2026-12-01 |
| Padrões de triagem para identidade, credencial e imagem (R10) | `more-triage-patterns` (arquivada) | 2026-12-01 |
| Mapa de cobertura do ATT&CK (R20) | `attack-coverage` (arquivada) | 2026-12-01 |
| Padrões das técnicas cobertas do ATT&CK (R21) | `attack-covered-patterns` (arquivada) | 2026-12-02 |
| Padrões das técnicas, segundo lote (R21) | `more-technique-patterns` (arquivada) | 2026-12-02 |
| Assistente de Cypher em linguagem natural (R28) | `cypher-assistant` (arquivada) | 2026-12-09 |

### R27. Bases públicas de logs reais para testar o pipeline
**Estado:** primeira e segunda fatias concluídas em 2026-12-09 · **Change:** [public-datasets](../openspec/changes/archive/2026-12-09-public-datasets/proposal.md) · **Tamanho:** M

**O problema:** tudo roda nos dados sintéticos, e os dados reais da empresa dependem do aval da segurança. Faltam logs reais para ver o pipeline diante de volume, formatos e ruído de verdade.

**A ideia:** usar bases públicas feitas para pesquisa. As páginas foram conferidas em 2026-12-09:

| Base | O que traz | Licença |
|---|---|---|
| [flaws.cloud CloudTrail](https://summitroute.com/blog/2020/10/09/public_dataset_of_cloudtrail_logs_from_flaws_cloud/) | 1,9 milhão de eventos CloudTrail reais de pessoas atacando um CTF (2017 a 2020), anonimizados | sem licença declarada: só baixar |
| [Splunk attack_data](https://github.com/splunk/attack_data) | logs por técnica ATT&CK, com CloudTrail (T1530, T1562.008 e outras) e Azure AD | Apache-2.0 |
| [Splunk BOTS v3](https://github.com/splunk/botsv3) | CloudTrail, S3 access logs, auditoria do RDS, VPC flow e GuardDuty no mesmo ambiente | CC0; vem pré-indexado no Splunk (2018) |
| [Invictus aws_dataset](https://github.com/invictus-ir/aws_dataset) | CloudTrail pequeno de uma simulação com o Stratus Red Team | MIT |
| [LANL multi-source](https://csr.lanl.gov/data/cyber1/) | 58 dias de autenticação, fluxos e DNS reais, com os eventos do red team | CC0, com cadastro; sem cloud |

**Como:**
- um script de download, e não cópia no repositório, para as bases sem licença ou grandes. Só as pequenas e com licença aberta podem virar fixture;
- os adaptadores de CloudTrail que já existem (`cloudtrail_data`) lidos sobre o formato `{Records: [...]}` dessas bases, com um adaptador novo para os eventos de gerenciamento;
- o attack_data como gabarito: cada pasta diz a técnica, e o teste confere se o pipeline chega nela;
- nenhuma base traz inventário de IAM. A permissão viria do próprio log (chamadas bem-sucedidas), marcada como observada, ou de rodar o Stratus Red Team ou o Grimoire numa conta AWS sandbox nossa;
- o flaws.cloud e o LANL têm atividade real de pessoas, ainda que anonimizada: ler os termos antes, citar a fonte e não levar a um LLM sem decidir isso antes.

**De onde veio:** pedido de 2026-12-09, para resolver a falta de dados reais. A medida dos fluxos do R25 pode usar o LANL.

**Primeira fatia (2026-12-09), só CloudTrail ([relatório](../experiments/public-datasets/RELATORIO.md)):**
- o adaptador `cloudtrail_data` leu o CloudTrail real do attack_data sem mudar, depois da conversão para o formato da integração do Elastic;
- o gabarito do T1530 foi encontrado: a tela de acessos observados mostra as 100 leituras do atacante no bucket;
- o flaws.cloud (1,9 milhão de registros) e o Invictus não têm nenhum evento de dados do S3: são quase só eventos de gerenciamento, e 78% das chamadas do flaws.cloud deram erro.

**Segunda fatia (concluída em 2026-12-09):** [cloudtrail-management-events](../openspec/changes/archive/2026-12-09-cloudtrail-management-events/proposal.md), o tipo de fato `ApiCall` e o adaptador `cloudtrail_management`:
- o flaws.cloud inteiro virou 1.174.060 fatos `ApiCall` (sem as cópias), carregados em 4 min 26 s, com a divisão entre os bancos sem avisos;
- 99,7% das chamadas do flaws.cloud não trazem o alvo em `resources`;
- a carga usou 8,1 GB de memória, porque lê a fonte bruta inteira: a carga em lotes ficou no R13.

**Próximas fatias:**
1. ~~um adaptador para os eventos de gerenciamento (IAM, STS, EC2), que é onde estão o volume e o ruído das bases~~ (segunda fatia);
2. o LANL (autenticação e fluxos), junto com a decisão do resumo dos destinos externos do `CONNECTS_TO` (R25);
3. o BOTS v3, se valer o trabalho de tirar os dados do Splunk.

### R29. Chamadas negadas no adaptador de CloudTrail
**Estado:** concluído em 2026-12-09 · **Change:** [cloudtrail-denied-calls](../openspec/changes/archive/2026-12-09-cloudtrail-denied-calls/proposal.md) · **Tamanho:** P

**O problema:** o adaptador `cloudtrail_data` não lê `event.outcome` nem o código do erro. A integração do Elastic traz as chamadas negadas junto com as outras, então uma leitura negada vira um fato `DataAccess` igual a uma leitura que aconteceu e aparece nos acessos observados como acesso. Nas bases públicas, 78% das chamadas do flaws.cloud deram erro.

**A ideia:** o fato guarda o resultado (`data_access.outcome`). Os acessos observados contam só os bem-sucedidos e mostram as tentativas negadas à parte, porque uma tentativa negada também é um sinal.

**De onde veio:** a primeira fatia do R27 (2026-12-09).

### R30. Uma pessoa em vários provedores de identidade
**Estado:** ideia · **Change sugerida:** `person-identity-linking` · **Tamanho:** M

**O problema:** a mesma pessoa aparece como uma identidade em cada provedor: no Keycloak, no Google Workspace, no Entra ID e como usuária do IAM da AWS. A triagem de uma dessas identidades não mostra as outras, e o alcance da pessoa fica dividido entre elas. Hoje o único elo é o `email` igual nos nós.

**A ideia:** uma decisão de identidade, com regra e confiança, que ligue as identidades da mesma pessoa. Poderia ser um nó de pessoa com uma aresta para cada identidade, ou uma relação entre as identidades. A decisão precisa de uma fonte de verdade, como o RH ou o diretório principal, e de um caminho para revisar ligações erradas.

**De onde veio:** a fase 2 do R23 (`identity-provider-config`, 2026-12-17).

