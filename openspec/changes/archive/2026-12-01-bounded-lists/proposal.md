# Proposal

## Why

Em vários lugares o portal corta resultados sem dizer quantos existem. Na tela Travessia, um grupo de fatos com 1.400 achados aparece como "(200)", e quem lê conclui que são 200. A tela Cypher só diz "cortado". A busca de entidade devolve 20 sem avisar se havia mais. Dois lugares nem têm limite: os candidatos de um IP sem rede (2.000 na escala de 1.000, no teste de volume) e a busca de recurso por nome.

É o item R4 do roadmap. A regra do projeto passa a ser: todo resultado cortado vem com o total real e com quanto ficou de fora, e a tela mostra isso de forma visível.

## What Changes

- **Travessia** (`POST /api/traversal`, usado também pelos casos):
  - os candidatos ganham um limite de 50, com o total;
  - cada grupo de fatos traz o total real (`fact_totals`), e não só o tamanho da lista devolvida.

  A tela mostra "mostrando 8 de 1.400", com a opção de ver todos os devolvidos.
- **Busca de entidade** (`GET /api/entities`): devolve o total de entidades que casam com a busca. A tela de grafo e as sugestões da travessia mostram "N de M".
- **Tela Cypher** (`POST /api/cypher`): quando a consulta passa de 1.000 linhas, o servidor conta o total com uma consulta de contagem no mesmo tempo limite. Se não couber, diz "mais de 1.000". A tela mostra quantas linhas exibe, quantas o servidor devolveu e o total.
- **Defeitos** (tela Ontologia): a lista mostra "50 de N defeitos". A contagem por classe, que já é completa, fica.
- **Triagens e rascunhos** (`GET /api/agent/runs`): devolve o total de execuções guardadas, e a tela mostra "N de M" no seletor.
- **Um componente de tela** para o aviso "mostrando N de M", usado em todos esses lugares, para o corte nunca ser só um número.

Fora do escopo: o agente de investigação, que já nasce com essa regra na proposta dele, e as telas que já informam o total (vizinhança, caminhos de ataque, ferramentas dos agentes).

## Capabilities

### New Capabilities

- `result-totals`: a regra de que todo resultado cortado traz o total e o que ficou de fora, e como cada tela do portal mostra isso.

### Modified Capabilities

Nenhuma. As specs atuais não dizem nada sobre limites. Elas continuam valendo, e o comportamento novo fica todo em `result-totals`.

## Impact

- **API:**
  - `portal/api/graph.py` (travessia, busca de entidade, Cypher);
  - `context/investigate.py` (totais dos fatos e limite dos candidatos);
  - `portal/api/assistants.py` (lista de execuções);
  - `portal/api/results.py` (o total na busca dos resultados).
- **Web:**
  - um componente novo, `Shown.tsx`;
  - as telas Travessia, Grafo, Cypher, Ontologia e Triagem.
- **Testes:** da API (totais e limites) e da tela.
- **Compatibilidade:** os campos novos são acréscimos. O único corte novo é o dos candidatos, que antes não tinha limite.
