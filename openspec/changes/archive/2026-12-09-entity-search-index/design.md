# Design

## Context

- `search_entities` (`portal/api/graph.py`) faz duas consultas com `toLower(n.id) CONTAINS toLower($q) OR toLower(n.name) CONTAINS toLower($q)`: uma para a página, ordenada com os exatos primeiro, e outra para o total.
- Os índices de hoje: a restrição de unicidade `entity_id` (RANGE em `Entity.id`) e `address_value` (RANGE em `NetworkAddress.value`). Nenhum serve para `CONTAINS`.
- O Neo4j é a 5.26 Community. Ela tem índices de texto (`CREATE TEXT INDEX`), que atendem `CONTAINS` e `ENDS WITH` sobre uma propriedade de um rótulo, mas fazem distinção entre maiúsculas e minúsculas. O Neo4j não indexa expressões como `toLower(n.id)`.
- Três pontos gravam nós, todos com `UNWIND $rows AS l MERGE (n:Entity {id: l.id}) SET n += l.props SET n:<rótulos>`: `load_graph` e `load_crown_jewels` (`context/load.py`) e `flows.write_graph`.
- O verificador do grafo não acusa propriedades a mais. O `node_view`, as ferramentas do MCP e do agente, os caminhos de ataque, a exportação e a tela Cypher devolvem todas as propriedades do nó.

## Goals / Non-Goals

**Goals:**
- A mesma busca, com os mesmos resultados, atendida por índice.
- As chaves gravadas em todo ponto que escreve nós, e preenchidas num grafo já carregado.
- As chaves fora do que a tela e a exportação mostram.

**Non-Goals:**
- Busca por palavras, com relevância ou com erros de digitação (índice full-text do Lucene). Ela mudaria o que casa: com o analisador padrão, `heckout` não acharia `api-checkout-role`.
- Busca em outras propriedades, como `value`, `arn` ou `namespace`.
- Mudar a tela ou a API: o contrato de `GET /api/entities` fica igual.

## Decisions

**1. Chaves em minúsculas com índice de texto, e não índice full-text.**
- O índice de texto atende `CONTAINS` em qualquer posição, que é o comportamento de hoje.
- O full-text quebra o texto em palavras e só acha começos de palavra sem um curinga à esquerda, que é caro. A busca mudaria para quem usa.
- As chaves são `search_id = toLower(id)` e `search_name = toLower(coalesce(name, ''))`, gravadas no mesmo `SET` de cada escrita de nó. Uma linha de Cypher (`SEARCH_SET`) é reaproveitada pelos três pontos, para nenhum esquecer.

**2. União de duas buscas indexadas.** Um `OR` entre duas propriedades costuma levar o planejador a ler todos os nós. A consulta passa a ser:

```
CALL { MATCH (n:Entity) WHERE n.search_id CONTAINS $q RETURN n
       UNION
       MATCH (n:Entity) WHERE n.search_name CONTAINS $q RETURN n }
```

seguida do filtro por tipo, da ordenação (os exatos primeiro, depois nome e ID) e do limite. O total usa a mesma união com `count`. O `$q` chega já em minúsculas. A comparação exata continua com `n.id = $original OR n.name = $original`. Um teste confere com `EXPLAIN` que o plano usa os dois índices.

**3. As chaves saem nos dois clientes do Neo4j.**
- `context/search_index.py` define `SEARCH_PROPS`.
- Quase todo o projeto lê o Neo4j pelo cliente HTTP (`context.stores.Graph.cypher`): o portal, o MCP, as ferramentas do agente, os caminhos de ataque, o verificador e a exportação. A tela Cypher usa o driver Bolt (`readonly_cypher.to_json`).
- Os dois tiram `SEARCH_PROPS` de todo nó do resultado. Assim nenhum caminho mostra as chaves, sem depender de cada um lembrar.
- Uma consulta ainda pode usar `n.search_id` no `WHERE`, porque o filtro roda dentro do Neo4j.
- *Alternativa:* esconder só no `node_view`. Foi descartada porque o MCP, o agente, os caminhos de ataque e a tela Cypher devolvem o nó inteiro sem passar por ele.

**4. Índices e preenchimento.**
- `search_index.ensure(graph)` cria os índices `entity_search_id` e `entity_search_name` (`IF NOT EXISTS`). A carga chama essa função junto com os índices que já existem.
- `python3 -m context.search_index` roda o `ensure` e preenche as chaves dos nós que não as têm ou que estão desatualizadas. É idempotente.

## Risks / Trade-offs

- **Um quarto ponto de escrita, no futuro, pode esquecer as chaves.** → O teste de carga confere que nenhum nó `Entity` fica sem chave, e o `SEARCH_SET` compartilhado deixa o caminho certo à mão.
- **O nome de uma entidade pode mudar sem uma carga.** Hoje isso não acontece: só a carga e a recarga por fonte escrevem nós, e as duas passam pelo `SET`.
- **Espaço em disco:** os índices de texto ocupam mais que os de faixa. Com 118 mil nós e chaves curtas, isso é pequeno. A medida de volume registra o tamanho.
- **Texto com 1 caractere:** a API já exige 2, e o índice de texto atende bem a partir de aí.
