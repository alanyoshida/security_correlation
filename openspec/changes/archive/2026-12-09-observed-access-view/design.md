# Design

## Context

- **Os fatos `DataAccess`** ficam no índice `data_access` desde o R22. Cada um tem:
  - `context.target.id`: o recurso;
  - `context.actor.id`: a identidade, que pode faltar quando ela é desconhecida;
  - `data_access.operation`, `@timestamp`, `context.source` e `context.load_state` (em teste ou não).
- **A permissão** é a aresta `ACCESSES` (Identity → Resource), com `level` e vigência (`since`, `until`) no Neo4j.
- **O portal já tem os pedaços parecidos:**
  - `GET /api/entities/neighbors` (`portal/api/graph.py`), com `node_view` e `edge_view`;
  - `GET /api/entities/facts` (`portal/api/investigate.py`), que usa `trial_filter` (`context/tools.py`) para os fatos em teste;
  - `GraphView` desenha arestas `fact` e `trial` com classes do Cytoscape;
  - `ExplorableGraph` tem o menu do nó, com "Expandir vizinhos", "Ver fatos" e "Perguntar".
- **Na tela Grafo** não existe campo de horário: os vizinhos vêm sem `at`.
- **No cenário sintético,** todo acesso tem permissão. As leituras de rotina da `notifica-pagamento-role` também têm, porque ela tem `ACCESSES` `read` no bucket.

## Goals / Non-Goals

**Goals:**
- Uma consulta de leitura que faz o trabalho pesado no Elasticsearch: a agregação, a contagem e os totais. O portal só junta o resultado com o grafo.
- O mesmo formato de nós e arestas que a tela já desenha, para reaproveitar `GraphView`.

**Non-Goals:**
- Julgar o nível da permissão contra a operação, por exemplo uma exclusão com permissão `read`. O par mostra os dois lado a lado; a regra de "além do nível" fica para depois.
- Seguir `CAN_ASSUME`: um acesso feito por uma role assumida não herda a permissão de quem assumiu. A comparação é com a aresta direta.
- Paginação dos pares: há corte e total, mas não há "próxima página".

## Decisions

### Um endpoint de leitura: `GET /api/entities/observed-access`

**Parâmetros:**
- `id`: a entidade;
- `window`: `PT1H`, `P1D`, `P7D` ou `P30D`, com `P1D` como padrão;
- `at`: opcional;
- `proposal`: opcional;
- `limit`: padrão 50, máximo 200.

**Antes de buscar,** o endpoint lê o nó no Neo4j:
- se ele não for `DataStore` nem `Identity`, responde 422;
- é o rótulo do nó que diz se a busca é por `context.target.id` ou por `context.actor.id`.

*Alternativa:* estender `/api/entities/neighbors` com um parâmetro. Foi descartada porque mistura grafo e log na mesma resposta, e a regra do R22 é manter os dois separados até a tela.

### Agregação `composite` no Elasticsearch

**A busca,** com `size: 0`, filtra:
- a entidade;
- a janela, com `@timestamp` dentro de `[início, fim]`;
- os fatos em teste, com `trial_filter`.

**As agregações:**
- **`pairs`:** `composite` por `context.actor.id` e `context.target.id`. Cada par tem as subagregações `min` e `max` de `@timestamp`, `terms` de `data_access.operation` e `terms` de `context.source`;
- **`pair_count`:** `cardinality` de `actor|target`, por script, para o total de pares;
- **`without_actor`:** `missing` de `context.actor.id`.

**O corte:** o portal ordena os pares pelo último acesso e corta em `limit`. O total vem de `pair_count`, e o total de acessos vem do `hits.total` da janela. O `composite` lê todos os pares, de 1.000 em 1.000. Para uma entidade só, numa janela de no máximo 30 dias, o número de pares é pequeno (o lado fixo é um só).

*Alternativa:* `terms` com `order` pelo `max` de `@timestamp`. Foi descartada porque o `terms` aninhado em dois níveis torna o total de pares aproximado e o corte por par confuso.

### Janela sem instante: termina no último acesso

Sem `at`, o portal faz antes uma busca com `size: 1`, ordenada por `@timestamp desc`, sobre a entidade, e usa esse instante como fim da janela. Sem nenhum acesso, a resposta vem vazia, com `window: null`.

*Por que não "agora":* o cenário é sintético e datado, e mesmo com dados reais a pergunta costuma ser sobre o último período de atividade.

### Comparação com `ACCESSES` numa consulta só

Com os pares em mãos, uma consulta Cypher de leitura traz as arestas `ACCESSES` em vigor no fim da janela (`since <= fim` e `until` nulo ou depois do fim), do lado fixo da entidade:
- recurso: todas as arestas que chegam nele;
- identidade: todas as que saem dela.

A consulta segue a regra `visible()` das outras, para os dados em teste. Com isso:
- par com aresta → **com permissão**, com o nível;
- par sem aresta → **sem permissão no grafo**;
- aresta sem par → **permissão sem uso**, devolvida em `unused`.

Os nós de todos os IDs envolvidos vêm na mesma consulta, pelo `id`. Um ID que não tem nó vira um nó só da tela: `{id, type: null, unknown: true}`.

### Resposta no formato do grafo da tela

```
{ node, window: {start, end, size}, total_pairs, shown, limit, total_accesses, without_actor,
  summary: {permitted, not_permitted, unused},
  nodes: [...], edges: [{relationship: "ACCESSED", from, to, observed: true, count,
  first, last, operations: {read: n, ...}, sources: [...], permission: "permitted"|"not_permitted",
  level}], unused: [{relationship: "ACCESSES", from, to, level, since, until}] }
```

### Desenho

- **`GraphView`:**
  - uma classe `observed` para as arestas observadas: pontilhada, com a cor de destaque da tela, espessura por faixa do `count` (1–9, 10–99, 100+) e rótulo `ACCESSED ×N`;
  - uma classe `not-permitted`, para o par sem permissão no grafo: a mesma aresta, na cor de erro;
  - uma classe `unused`, para a aresta `ACCESSES` sem uso: a aresta do grafo com a linha em traço longo e opacidade menor.
- **O detalhe da aresta** ganha as linhas: origem ("log · data_access"), acessos, primeiro, último, operações e permissão.
- **`GraphScreen`:** quando a entidade escolhida é `DataStore` ou `Identity`, aparece um bloco "Acessos observados" com:
  - o fim da janela (`datetime-local`, vazio por padrão) e o tamanho;
  - o botão de busca;
  - a legenda com as contagens e "N de M".

  A tela decide pelo `type` do nó e pela hierarquia que já tem da ontologia. O resultado entra no grafo com `add()`, que já evita duplicar nós.
- **`ExplorableGraph`:** a ação "Ver acessos observados" no menu do nó, com `at` e `proposal` da sessão e `window=P1D`.

### O evento novo do cenário, sem renumerar os outros

`data_access_records` numera os eventos depois de ordenar por horário. Um evento às 03:11 entraria no meio da ordem e mudaria o ID dos 12 eventos seguintes, alguns citados pelos casos. Por isso a leitura da `api-antifraude-role` entra depois da numeração, com o próximo ID livre, `ct-data-0113`. Os IDs existentes não mudam.

O total de acessos do bucket na janela de 1 dia do alerta passa de 101 para 102. Mudam junto:
- `expected_data_access` e os testes que contam;
- os casos do `T1530` e do `T1485` cuja lista de fatos esperados inclui os acessos do bucket. Eles são rodados e regravados;
- a ilustração do site ("101 acessos").

## Risks / Trade-offs

- **[Uma entidade com muitos pares lê o `composite` inteiro]** → a janela é de no máximo 30 dias e o lado fixo é um só. O limite de pares devolvidos é 200, e o total vem do `cardinality`, que é aproximado acima de 3.000 pares: a tela diz "cerca de" nesse caso.
- **[A comparação usa o fim da janela]** → uma permissão retirada no meio da janela aparece como "sem permissão no grafo" para acessos que, na hora, tinham permissão. O detalhe da aresta mostra a vigência da permissão usada. O caso é raro no dado de hoje e fica registrado.
- **[Cor e traço podem se confundir com a aresta em teste]** → a aresta observada usa um traço pontilhado e uma cor própria, e a legenda da tela explica os quatro estilos.
- **[Regravar casos]** → só os casos do `T1530` e do `T1485` mudam, e a diferença é um fato a mais. O diff dos YAML fica no PR para revisão.

## Migration Plan

Não há migração de dados: a consulta lê o que o R22 já carrega. Depois do merge, `python -m synthetic.generate` e `python -m context.load` trazem o evento novo. Sem regerar, a tela funciona, apenas sem o caso "sem permissão".
