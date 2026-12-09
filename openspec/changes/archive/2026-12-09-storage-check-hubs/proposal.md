# Proposal

## Why

A conferência da divisão entre os bancos (R25, `context.storage_check`) avisa quando uma relação passa de 20 arestas em média por nó de origem. Na medida de volume do R14, na escala de 1.000, ela deu dois falsos positivos:
- `EXPOSES`: 4.000 arestas saem do único nó `Internet`;
- `AUTHENTICATES_AS`: 1.000 arestas.

São hubs legítimos: um nó que concentra a estrutura e cresce com o número de entidades, e não com eventos. Com um inventário real, `Internet → EXPOSES` passaria do limite já no primeiro dia, o passo do CI deixaria de ter valor e a conferência viraria ruído. A correção precisa vir antes de rodar a conferência com dados reais (R27).

## What Changes

- **Nova medida por relação:** a conferência divide as arestas pelo maior entre o número de origens distintas e o número de destinos distintos.
  - Uma relação de estrutura, mesmo com um hub, fica perto de 1. É o caso de `EXPOSES` com 1 origem e 4.000 destinos.
  - Arestas repetidas entre os mesmos nós, como uma aresta por evento, fazem o número subir.
- **Limite:** o limite padrão continua sendo 20, e a opção continua existindo, com o novo significado.
- **O que a conferência mostra:** continua mostrando, para cada relação, as origens, os destinos, a média por origem e o máximo, só como informação.
- **O aviso de `ExternalEndpoint` não muda.** É ele que pega o crescimento por nós que nascem de eventos, como os destinos dos fluxos.

## Capabilities

### New Capabilities
(nenhuma)

### Modified Capabilities
- `storage-split`: o requisito "Relação que cresce com eventos" passa a medir arestas pelo maior entre origens e destinos distintos, com um cenário de hub que não avisa.

## Impact

- `context/storage_check.py`: a consulta de graus ganha a contagem de destinos distintos, e `evaluate` e `report` usam a medida nova.
- `tests/test_storage_check.py`: os cenários de hub e de arestas repetidas.
- `docs/roteiro-investigacao.md` (o texto da conferência) e `docs/roadmap.md` (a nota do falso positivo vira resolvida).
- O passo do CI e o resumo da carga continuam iguais.
