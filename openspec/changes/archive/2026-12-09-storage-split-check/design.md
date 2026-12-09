# Design

## Context

- A ontologia já declara onde fica cada raiz (`storage: graph` ou `storage: facts`), e os tipos que vêm de log (`Finding`, `Incident`, `NetworkFlow`, `DataAccess`, `Risk`) e as relações deles (`AFFECTS`, `INVOLVES`, `FLOWS_FROM`, `REFERS_TO`, `TOUCHES`, `PERFORMED_BY`) já estão em `facts`. A verificação que falta não é na ontologia, e sim em quem escreve arestas no grafo: os adaptadores e os passos de carga próprios (`context/flows.py`).
- A descoberta já distingue log de eventos (`discovery/relationships.py`, `is_event_log`: fato com `actor`) e não propõe os pares dele como arestas. O validador não sabe disso, e um adaptador editado à mão passaria.
- A única relação do grafo que hoje resume eventos é a `CONNECTS_TO` (R8): uma aresta por origem, destino, porta e protocolo, com os nós `ExternalEndpoint` para os destinos fora das redes conhecidas.
- Medida na carga sintética atual: 138 nós, 2 `ExternalEndpoint`. A maior média de arestas por nó de origem é a do `HAS_ADDRESS` (4,2; máximo 10). `CONNECTS_TO` tem 3 arestas saindo de 2 nós.
- A carga já imprime um resumo JSON (`context/load.py`) com contagens por banco e com os defeitos do verificador do grafo. Um defeito não desfaz a carga.

## Goals / Non-Goals

**Goals:**
- Recusar na validação um log de eventos que declare relações do grafo.
- Uma conferência somente leitura, com limites, que mostra as contagens dos dois bancos e avisa o crescimento por evento.
- A conferência no resumo da carga e como passo do CI.
- Números de `CONNECTS_TO` e `ExternalEndpoint` com fluxos espalhados, no relatório de volume, para decidir o futuro do resumo.

**Non-Goals:**
- Mudar o resumo `CONNECTS_TO` ou os nós `ExternalEndpoint`. Se a medida pedir, isso fica para outra change.
- Uma palavra nova na linguagem para marcar relações de resumo. A conferência mede todas as relações do grafo do mesmo jeito.
- Comparar crescimento entre duas cargas (histórico). A conferência olha uma carga de cada vez.

## Decisions

**1. A regra fica na COGL, com o critério da descoberta.** `validate_adapter` recusa `relationships` não vazio quando `fact.actor` existe. A função `is_event_log(adapter)` passa para a COGL (`cogl/checks.py`), e a descoberta a importa de lá. Assim, quem valida e quem propõe usam o mesmo critério.
- *Alternativa:* recusar relações em todo adaptador com `fact`. Foi descartada porque quebraria a proposta pendente `reg-b1b6748731` (`LOCATED_IN` no `tenable_cs`), que é estrutura vinda de uma fonte de achados e não cresce com eventos.

**2. Média de arestas por nó de origem, por relação.** É uma medida que não depende do tamanho do grafo: com mais entidades, a média de uma relação de estrutura fica parada, e a de uma relação por evento sobe com o volume. O limite padrão é 20, quase cinco vezes a maior média de hoje, e pode ser trocado por opção (`--max-average`). O aviso traz também o máximo, para mostrar um nó concentrador.
- *Alternativa:* comparar o total de arestas com o total de fatos. Foi descartada porque o número de fatos cresce de qualquer jeito, então a razão não separa estrutura de evento.

**3. Fração de `ExternalEndpoint`.** Os destinos externos são nós que nascem dos fluxos, e não do inventário. Com flow logs reais eles podem dominar o grafo. O limite padrão é 25% dos nós e pode ser trocado (`--max-external`).

**4. Onde roda.**
- `python3 -m context.storage_check [--json] [--max-average N] [--max-external F]` imprime as contagens e os avisos e termina com 1 quando há aviso.
- A carga chama a mesma função e põe o resultado em `summary["storage"]`. Um aviso não muda `consistent`.
- O CI ganha o passo "Storage split" depois de "Generate and load the synthetic data".

**5. Medida dos fluxos.**
- O `scale.py` ganha `--flow-destinations N`: cada cópia recebe N fluxos a mais, das mesmas origens dos fluxos do cenário (em rodízio), cada um para um destino externo diferente (faixa 198.18.0.0/15) com uma porta de uma lista curta. Não há sorteio: o resultado é sempre o mesmo. O cenário tem só 6 fluxos, então trocar os destinos deles não mostraria crescimento.
- A medida roda com N = 10, 1.000 e 10.000 numa escala pequena e registra no relatório de volume:
  - o total de `CONNECTS_TO`;
  - a média por origem;
  - os `ExternalEndpoint` e a fração deles;
  - o tempo da carga.

## Risks / Trade-offs

- **Um limite fixo pode avisar um grafo real legítimo.** Por exemplo, um cluster com centenas de workloads em `RUNS_ON` invertido. → Os limites são opções. O aviso não desfaz a carga e só faz o CI falhar sobre os dados sintéticos.
- **A regra do `actor` depende de o adaptador declarar `actor`.** Um log sem `actor` passaria. → É o mesmo critério da descoberta e da tela de acessos observados. A conferência de crescimento pega o que a regra deixar passar.
- **A medida dos fluxos é sintética.** → Os números servem para ver a forma do crescimento. A decisão final pode esperar uma base pública de flow logs (ver a pesquisa de dados reais no roadmap).
