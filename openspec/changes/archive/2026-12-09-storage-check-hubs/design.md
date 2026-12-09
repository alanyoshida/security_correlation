# Design

## Context

- `context/storage_check.py` mede por relação `edges / sources`, a média por nó de origem.
- Na escala de 1.000:
  - `EXPOSES` tem 4.000 arestas saindo de 1 origem, a `Internet`, para 4.000 recursos;
  - `AUTHENTICATES_AS` tem 1.000 arestas de credenciais compartilhadas entre as cópias.

  As duas passam de 20 sem crescer com eventos.
- Os nós que nascem de eventos são só os `ExternalEndpoint`, que vêm dos fluxos, e já têm um aviso próprio, por fração do grafo.

## Goals / Non-Goals

**Goals:**
- Nenhum aviso para hubs de estrutura.
- Continuar avisando arestas repetidas entre os mesmos nós, que é a forma de "uma aresta por evento".

**Non-Goals:**
- Detectar crescimento de nós de qualquer tipo, por comparação entre cargas. A conferência olha uma carga de cada vez.
- Mudar o aviso de `ExternalEndpoint`, o passo do CI ou o resumo da carga.

## Decisions

**1. Razão `arestas / max(origens distintas, destinos distintos)`.**

| Caso | Arestas | Origens | Destinos | Razão |
|---|---|---|---|---|
| Hub de estrutura, um nó com muitos destinos distintos | 4.000 | 1 | 4.000 | 1 |
| Muitas arestas repetidas entre poucos nós | 2.000 | 10 | 20 | 100 |
| `HAS_ADDRESS` do cenário (endereços reatribuídos) | 55 | 13 | 53 | ≈ 1 |

- *Alternativa:* uma lista de exceções, com `Internet` e `EXPOSES`. Foi descartada porque cada inventário real tem os seus hubs, como um cluster grande ou uma conta com muitos recursos, e a lista nunca estaria completa.
- *Alternativa:* a mediana por origem em vez da média. Foi descartada porque, com uma relação de uma origem só, a mediana é o próprio hub.

**2. Uma consulta a mais conta os destinos distintos.** A consulta de graus por origem continua igual, com as origens, as arestas e o máximo. Uma segunda consulta, `MATCH (:Entity)-[r]->(b:Entity) RETURN type(r), count(DISTINCT b)`, traz os destinos, que se juntam por relação.

**3. O campo do aviso muda de nome** (`edges_per_source` passa a `edges_per_node`). A mensagem diz a razão, as origens e os destinos. O resumo da carga guarda só as mensagens, então nada mais muda.

## Risks / Trade-offs

- **Uma relação por evento entre nós sempre novos** (cada evento cria um nó de destino) fica com razão 1 e não é avisada por esta medida. → Hoje isso só acontece com os `ExternalEndpoint`, que têm aviso próprio. A regra da COGL do R25 impede que um log de eventos crie arestas por adaptador.
