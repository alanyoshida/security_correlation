## ADDED Requirements

### Requirement: Pedir os acessos observados na tela Grafo
Na tela Grafo, num recurso de dados ou numa identidade, a pessoa SHALL poder pedir os acessos observados, escolhendo o tamanho da janela (1 hora, 1 dia, 7 dias ou 30 dias, com 1 dia como padrão) e o instante em que ela termina, que vazio significa o acesso mais recente da entidade. Os acessos observados MUST ser só da tela: buscar outra entidade os remove, e nada é gravado.

#### Scenario: Bucket de comprovantes na madrugada
- **WHEN** a pessoa busca o `comprovantes-pagamentos`, pede os acessos observados e escolhe o fim às 03:12 do dia do alerta
- **THEN** aparecem as arestas `ACCESSED` da `api-checkout-role`, da `worker-conciliacao-role` e da `api-antifraude-role`

#### Scenario: Entidade sem acesso possível
- **WHEN** a entidade escolhida é um workload
- **THEN** a ação de acessos observados não aparece

### Requirement: Estilo do acesso observado
Cada par SHALL aparecer como uma aresta `ACCESSED` da identidade para o recurso, com um estilo que não se confunde com as arestas do grafo nem com as de uma proposta em teste, e com espessura que acompanha o número de acessos. Um par sem permissão no grafo e uma permissão sem uso SHALL ter destaques próprios.

#### Scenario: Acesso sem permissão e permissão sem uso
- **WHEN** os acessos observados do `comprovantes-pagamentos` estão na tela, com fim às 03:12 e janela de 1 dia
- **THEN** a aresta da `api-antifraude-role` aparece destacada como sem permissão no grafo, e a aresta `ACCESSES` da `ana.exemplo` aparece destacada como permissão sem uso

### Requirement: Detalhe do acesso observado
O detalhe da aresta observada MUST mostrar a origem (o log, índice `data_access`), as fontes, o número de acessos, o primeiro e o último, a contagem por operação e a marcação contra a permissão, com o nível.

#### Scenario: Detalhe de um acesso observado
- **WHEN** a pessoa clica na aresta `ACCESSED` da `worker-conciliacao-role`
- **THEN** o detalhe mostra que a origem é o log, 60 exclusões, o primeiro e o último acesso e a permissão de nível `write`

### Requirement: Resumo dos acessos observados
A tela SHALL mostrar a janela usada (início e fim), "N de M" pares, quantos pares e arestas há em cada marcação (com permissão, sem permissão no grafo e permissão sem uso) e quantos acessos vieram sem ator.

#### Scenario: Resumo da madrugada
- **WHEN** os acessos observados do `comprovantes-pagamentos` estão na tela, com fim às 03:12 e janela de 1 dia
- **THEN** a tela mostra 3 pares (sem corte; com corte seria "mostrando N de M"), 2 com permissão, 1 sem permissão no grafo, as permissões sem uso e 1 acesso sem ator
