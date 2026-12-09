# Proposal: acessos observados na tela, ao lado da permissão (R26)

## Why

Desde o R22, o grafo guarda só a permissão: `ACCESSES` diz que uma identidade *pode* acessar um bucket ou banco. Quem *de fato* acessou fica no Elasticsearch, como fato `DataAccess`, e hoje só aparece como lista de fatos de um padrão. A pessoa que investiga não vê as duas coisas juntas. Por isso não enxerga de relance o caso que mais interessa à segurança: o acesso que aconteceu sem permissão no grafo. Também não vê a permissão que nunca é usada.

## What Changes

- **Uma consulta nova no portal, de acessos observados de uma entidade.** Para um recurso de dados ou uma identidade, numa janela de tempo, o portal agrega os `DataAccess` do Elasticsearch por par identidade → recurso. Cada par traz:
  - quantos acessos houve;
  - o primeiro e o último acesso;
  - a contagem por operação (`read`, `write`, `delete`, `list`).

  A agregação é feita pelo Elasticsearch, nunca evento por evento. Nada é gravado no Neo4j.
- **A comparação com a permissão vem pronta.** Cada par é marcado como:
  - **com permissão:** há uma aresta `ACCESSES` em vigor entre a identidade e o recurso;
  - **sem permissão no grafo:** não há essa aresta.

  As arestas `ACCESSES` da entidade que não tiveram nenhum acesso na janela voltam também, marcadas como **permissão sem uso**.
- **Sempre com janela, corte e total.**
  - A janela termina num instante e tem um tamanho: 1 hora, 1 dia, 7 dias ou 30 dias, nunca mais.
  - Os pares são limitados, e a resposta diz o total ("N de M").
  - Um acesso cujo ator ou alvo o grafo não conhece aparece como nó só da tela, marcado como desconhecido.
  - A resposta também conta os acessos sem ator: o R22 já carrega o fato mesmo quando a identidade não corresponde a nada no grafo.
- **A tela Grafo ganha "Acessos observados".**
  - Num recurso de dados ou numa identidade, a pessoa escolhe a janela e o instante.
  - O portal desenha os acessos como arestas `ACCESSED`, com um estilo próprio, que não se confunde com as arestas do grafo nem com as de uma proposta em teste.
  - O detalhe da aresta mostra a origem (o log, índice `data_access`), as contagens, as datas e a marcação.
  - Uma legenda resume quantos pares caíram em cada marcação.
- **O grafo da tela Investigar ganha a mesma ação.** No menu do nó, "Ver acessos observados" usa o instante da sessão e a janela de 1 dia.
- **Fora do escopo:**
  - a travessia, os caminhos de ataque e o Cypher continuam sem ver os acessos, porque eles não estão no Neo4j;
  - o agente e o servidor MCP não ganham ferramenta nova; o agente já busca os acessos pela busca de fatos.

## Capabilities

### New Capabilities
- `observed-access`: a consulta de acessos observados de uma entidade numa janela. Cobre a agregação por par, a marcação contra a permissão `ACCESSES`, os limites e totais, e os atores ou alvos desconhecidos.

### Modified Capabilities
- `graph-visualization`: a tela Grafo mostra os acessos observados ao lado das arestas do grafo, com estilo, detalhe e legenda próprios.
- `result-graph`: o grafo explorável da resposta do agente ganha a ação de trazer os acessos observados de um nó, no instante da sessão.

## Impact

- **API do portal:** um endpoint novo de leitura, `GET /api/entities/observed-access`, com o papel `reader`. Ele usa o Elasticsearch (índice `data_access`, com o filtro de dados em teste que as outras buscas já usam) e o Neo4j (só leitura, para as arestas `ACCESSES` e os nós).
- **Web:**
  - `GraphView`: um estilo novo de aresta e as linhas do detalhe;
  - `GraphScreen`: o controle da janela e a legenda;
  - `ExplorableGraph`: a ação no menu do nó.
- **Testes:**
  - da API, com o cenário sintético do R22: a madrugada do alerta, a `api-checkout-role` e a `worker-conciliacao-role`;
  - de interface, nas telas Grafo e Investigar.
- **Documentação:** `docs/portal.md` (tela Grafo) e o roadmap: o R26 passa para concluído.
- **Cenário sintético:** ganha um evento planejado. Às 03:11 do dia do alerta, a `api-antifraude-role`, que só tem permissão no `db-pagamentos`, lê um objeto do `comprovantes-pagamentos`. Hoje todo acesso do cenário tem permissão, e esse é o caso que a tela precisa mostrar. Os testes e os casos que contam os acessos do bucket são atualizados, e também o número da ilustração do site.
- **Sem mudança** na ontologia, nos adaptadores, na carga nem no Neo4j.
