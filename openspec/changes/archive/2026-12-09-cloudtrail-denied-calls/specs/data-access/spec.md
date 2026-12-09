## MODIFIED Requirements

### Requirement: Acesso a dados como fato
Cada evento de acesso a um bucket ou banco SHALL virar um fato `DataAccess` no índice `data_access`, com:
- a operação normalizada (`read`, `write`, `delete` ou `list`) e a ação original da fonte;
- o instante;
- a origem (IP e user agent), quando a fonte traz;
- a fonte;
- o recurso acessado como alvo;
- a identidade que agiu como ator.

#### Scenario: Exclusão no bucket de comprovantes
- **WHEN** a carga lê um evento `DeleteObject` da `worker-conciliacao-role` no `comprovantes-pagamentos` às 03:08 do dia do alerta
- **THEN** existe um fato `DataAccess` com a operação `delete`, a ação `DeleteObject`, o `comprovantes-pagamentos` como alvo e a `worker-conciliacao-role` como ator

#### Scenario: Auditoria de banco
- **WHEN** a carga lê da auditoria do `db-pagamentos` um `DELETE` feito pela `worker-conciliacao-role`
- **THEN** existe um fato `DataAccess` com a operação `delete`, o `db-pagamentos` como alvo e a `worker-conciliacao-role` como ator

## ADDED Requirements

### Requirement: Resultado da chamada
Todo fato `DataAccess` SHALL trazer o resultado (`success` ou `failure`) e, quando a fonte traz, o código do erro. Um evento sem resultado na fonte SHALL ficar sem o campo, e as consultas SHALL contá-lo como bem-sucedido.

#### Scenario: Leitura negada
- **WHEN** a carga lê um `GetObject` da `api-antifraude-role` no `comprovantes-pagamentos` com `event.outcome: failure` e o erro `AccessDenied`
- **THEN** existe um fato `DataAccess` com a operação `read`, o resultado `failure` e o erro `AccessDenied`
