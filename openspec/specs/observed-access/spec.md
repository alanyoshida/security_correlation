# observed-access Specification

## Purpose

Mostra, para um recurso de dados ou uma identidade, quem de fato acessou o quê numa janela de tempo: os fatos `DataAccess` do Elasticsearch agregados por par identidade → recurso e comparados com a permissão `ACCESSES` do grafo, sem gravar nada no Neo4j.

## Requirements

### Requirement: Acessos observados de uma entidade
O portal SHALL responder, para uma entidade e uma janela de tempo, quem de fato acessou o quê, a partir dos fatos `DataAccess` do Elasticsearch: para um recurso de dados (bucket ou banco), os acessos em que ele é o alvo; para uma identidade, os acessos em que ela é o ator. A consulta MUST NOT gravar nada no Neo4j nem no Elasticsearch.

#### Scenario: O que a identidade fez
- **WHEN** a pessoa pede os acessos observados da `worker-conciliacao-role` na janela de 1 dia que termina às 03:12 do dia do alerta
- **THEN** vêm os pares dela com o `comprovantes-pagamentos` e com o `db-pagamentos`, e nenhum par de outra identidade

#### Scenario: Entidade que não é dado nem identidade
- **WHEN** a pessoa pede os acessos observados de um workload
- **THEN** o portal recusa o pedido e diz que a consulta vale só para recursos de dados e identidades

### Requirement: Agregado por par identidade e recurso
O resultado SHALL vir agregado por par identidade → recurso, nunca evento por evento, contando só os acessos bem-sucedidos. Cada par traz o número de acessos, o primeiro e o último acesso na janela, a contagem por operação (`read`, `write`, `delete`, `list`) e as fontes dos eventos.

#### Scenario: Quem acessou o bucket de comprovantes na madrugada
- **WHEN** a pessoa pede os acessos observados do `comprovantes-pagamentos` na janela de 1 dia que termina às 03:12 do dia do alerta
- **THEN** vem um par da `api-checkout-role`, com 40 leituras, e um par da `worker-conciliacao-role`, com 60 exclusões
- **AND** cada par traz o primeiro e o último acesso e a fonte `cloudtrail_data`

### Requirement: Comparação com a permissão
Cada par SHALL ser marcado contra a relação de permissão `ACCESSES` do grafo, em vigor no fim da janela:
- **com permissão:** existe a aresta `ACCESSES` da identidade para o recurso; o par traz o nível dela;
- **sem permissão no grafo:** não existe essa aresta.

Junto com os pares, a resposta SHALL trazer as arestas `ACCESSES` da entidade que não tiveram nenhum acesso na janela, marcadas como **permissão sem uso**. A resposta SHALL dizer quantos pares e arestas caíram em cada marcação.

#### Scenario: Leitura sem permissão
- **WHEN** a `api-antifraude-role`, que só tem permissão no `db-pagamentos`, lê um objeto do `comprovantes-pagamentos` dentro da janela
- **THEN** o par dela com o bucket vem marcado como sem permissão no grafo

#### Scenario: Acessos com permissão
- **WHEN** os acessos do `comprovantes-pagamentos` na janela de 1 dia são comparados com o grafo
- **THEN** os pares da `api-checkout-role` (nível `read`) e da `worker-conciliacao-role` (nível `write`) vêm marcados com permissão

#### Scenario: Permissão que ninguém usou
- **WHEN** a janela de 1 dia do `comprovantes-pagamentos` não tem nenhum acesso da `ana.exemplo`, que tem `ACCESSES` de leitura no bucket
- **THEN** a aresta da `ana.exemplo` vem como permissão sem uso

#### Scenario: Janela maior muda a marcação
- **WHEN** a janela do `comprovantes-pagamentos` passa para 7 dias
- **THEN** as leituras de rotina da `notifica-pagamento-role` entram como par com permissão, e ela deixa de aparecer como permissão sem uso

### Requirement: Janela de tempo
A consulta SHALL usar sempre uma janela que termina num instante, com um destes tamanhos: 1 hora, 1 dia, 7 dias ou 30 dias; um tamanho fora dessa lista MUST ser recusado. Sem instante, a janela termina no acesso mais recente da entidade. Um acesso depois do fim da janela MUST NOT entrar. A resposta SHALL dizer o início e o fim efetivos da janela.

#### Scenario: Acesso depois do alerta fica de fora
- **WHEN** a janela de 1 dia do `comprovantes-pagamentos` termina às 03:12 do dia do alerta
- **THEN** a leitura da `api-checkout-role` às 03:30 não entra na contagem

#### Scenario: Sem instante
- **WHEN** a pessoa pede os acessos do `comprovantes-pagamentos` sem dizer o instante
- **THEN** a janela termina no acesso mais recente do bucket, e a resposta diz o início e o fim usados

#### Scenario: Tamanho fora da lista
- **WHEN** a pessoa pede uma janela de 90 dias
- **THEN** o portal recusa o pedido e diz os tamanhos aceitos

### Requirement: Corte e total
Os pares SHALL vir do mais recente para o mais antigo pelo último acesso, até um limite, com o total de pares e o total de acessos na janela, para a tela mostrar "N de M".

#### Scenario: Mais pares que o limite
- **WHEN** há mais pares na janela do que o limite pedido
- **THEN** vêm os pares mais recentes até o limite, com o total de pares encontrados

### Requirement: Atores e alvos fora do grafo
Um par cujo ator ou alvo não é uma entidade do grafo SHALL vir com o ID e marcado como desconhecido, para a tela desenhar um nó só dela. Os acessos carregados sem ator, porque a identidade não correspondia a nada no grafo, SHALL ser contados à parte como "sem ator", com o total da janela.

#### Scenario: Leitura de uma role desconhecida
- **WHEN** a janela de 1 dia do `comprovantes-pagamentos` inclui a leitura da `relatorios-legado-role`, que o grafo não conhece
- **THEN** a resposta conta 1 acesso sem ator, e nenhum par inventa uma identidade para ele

### Requirement: Dados em teste e permissão de leitura
A consulta SHALL seguir a mesma regra das outras buscas de fatos: sem proposta escolhida, os fatos `in_trial` ficam de fora; com uma proposta, os dela entram. A consulta SHALL exigir o papel `reader`.

#### Scenario: Pessoa sem login
- **WHEN** alguém sem sessão pede os acessos observados
- **THEN** o portal responde que é preciso entrar, sem dados

### Requirement: Tentativas negadas à parte
As tentativas negadas (fatos `DataAccess` com resultado `failure`) SHALL vir à parte, agregadas por par identidade → recurso, com a contagem, a primeira e a última tentativa na janela e os códigos de erro. Elas MUST NOT entrar nos pares, no total de acessos nem na comparação com a permissão. A tela SHALL mostrar o número de tentativas negadas e a lista dos pares, sem desenhar aresta.

#### Scenario: Leituras negadas no bucket de comprovantes
- **WHEN** a pessoa pede os acessos observados do `comprovantes-pagamentos` na janela de 1 dia que termina às 03:12 do dia do alerta
- **THEN** os pares e o total de 102 acessos são os mesmos de antes, e vem à parte um par negado da `api-antifraude-role`, com 2 tentativas e o erro `AccessDenied`

#### Scenario: Nenhuma tentativa negada
- **WHEN** a entidade não tem tentativas negadas na janela
- **THEN** a lista de tentativas negadas vem vazia, com total 0
