## MODIFIED Requirements

### Requirement: Agregado por par identidade e recurso
O resultado SHALL vir agregado por par identidade → recurso, nunca evento por evento, contando só os acessos bem-sucedidos. Cada par traz o número de acessos, o primeiro e o último acesso na janela, a contagem por operação (`read`, `write`, `delete`, `list`) e as fontes dos eventos.

#### Scenario: Quem acessou o bucket de comprovantes na madrugada
- **WHEN** a pessoa pede os acessos observados do `comprovantes-pagamentos` na janela de 1 dia que termina às 03:12 do dia do alerta
- **THEN** vem um par da `api-checkout-role`, com 40 leituras, e um par da `worker-conciliacao-role`, com 60 exclusões
- **AND** cada par traz o primeiro e o último acesso e a fonte `cloudtrail_data`

## ADDED Requirements

### Requirement: Tentativas negadas à parte
As tentativas negadas (fatos `DataAccess` com resultado `failure`) SHALL vir à parte, agregadas por par identidade → recurso, com a contagem, a primeira e a última tentativa na janela e os códigos de erro. Elas MUST NOT entrar nos pares, no total de acessos nem na comparação com a permissão. A tela SHALL mostrar o número de tentativas negadas e a lista dos pares, sem desenhar aresta.

#### Scenario: Leituras negadas no bucket de comprovantes
- **WHEN** a pessoa pede os acessos observados do `comprovantes-pagamentos` na janela de 1 dia que termina às 03:12 do dia do alerta
- **THEN** os pares e o total de 102 acessos são os mesmos de antes, e vem à parte um par negado da `api-antifraude-role`, com 2 tentativas e o erro `AccessDenied`

#### Scenario: Nenhuma tentativa negada
- **WHEN** a entidade não tem tentativas negadas na janela
- **THEN** a lista de tentativas negadas vem vazia, com total 0
