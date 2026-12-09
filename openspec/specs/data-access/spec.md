# data-access Specification

## Purpose

Mostra quem de fato leu, escreveu, apagou ou listou dados em buckets e bancos: os logs de acesso como fatos no Elasticsearch, ligados ao recurso e à identidade pelos IDs do grafo, sem gravar nada no Neo4j.

## Requirements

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

### Requirement: Resultado da chamada
Todo fato `DataAccess` SHALL trazer o resultado (`success` ou `failure`) e, quando a fonte traz, o código do erro. Um evento sem resultado na fonte SHALL ficar sem o campo, e as consultas SHALL contá-lo como bem-sucedido.

#### Scenario: Leitura negada
- **WHEN** a carga lê um `GetObject` da `api-antifraude-role` no `comprovantes-pagamentos` com `event.outcome: failure` e o erro `AccessDenied`
- **THEN** existe um fato `DataAccess` com a operação `read`, o resultado `failure` e o erro `AccessDenied`

### Requirement: Logs de acesso fora do grafo
A carga dos logs de acesso MUST NOT criar nós nem arestas no Neo4j. O total de nós e arestas do grafo MUST ser o mesmo com e sem essas fontes.
A descoberta da ontologia MUST NOT propor relações de grafo a partir de uma fonte de log, isto é, de um adaptador cujo fato declara um ator. O relatório da descoberta registra o par descartado com o motivo `event_log`.

#### Scenario: Grafo igual com os logs
- **WHEN** o cenário sintético é carregado com as fontes `cloudtrail_data` e `db_audit`
- **THEN** o Neo4j tem os mesmos nós e arestas que teria sem elas, e só o índice `data_access` cresce

#### Scenario: Descoberta sem relação a partir dos logs
- **WHEN** a descoberta roda sobre as fontes brutas, com `cloudtrail_data` e `db_audit` entre elas
- **THEN** nenhuma proposta de relação vem dessas fontes, e o relatório mostra o descarte com o motivo `event_log`

### Requirement: Ator ou alvo desconhecido nas pendências
Um evento cuja identidade ou recurso não corresponde a nenhuma entidade do grafo SHALL ser carregado mesmo assim, sem o ator ou sem o alvo, e entrar nas pendências com a fonte, o campo e o valor.

#### Scenario: Identidade que o grafo não conhece
- **WHEN** um evento de leitura vem de uma role que não existe no grafo
- **THEN** o fato é carregado sem ator, e a role aparece nas pendências da fonte `cloudtrail_data`

### Requirement: Busca pelo recurso ou pela identidade
A busca de fatos SHALL achar os acessos tanto a partir do recurso acessado quanto a partir da identidade que agiu, pelos IDs que a travessia encontrou.

#### Scenario: Quem acessou o bucket
- **WHEN** um padrão busca os acessos do `comprovantes-pagamentos`
- **THEN** vêm os acessos de todas as identidades a esse bucket

#### Scenario: O que a identidade fez
- **WHEN** um padrão busca os acessos feitos pela `worker-conciliacao-role`
- **THEN** vêm os acessos dela a todos os bancos e buckets, e não os de outras identidades

### Requirement: Acessos na janela da investigação
Os acessos SHALL ser buscados só na janela que o padrão declara, terminando no instante da investigação, do mais recente para o mais antigo, com o limite e o total encontrado ("N de M").

#### Scenario: Leituras de rotina fora da janela
- **WHEN** a investigação do `comprovantes-pagamentos` roda às 03:12 do dia do alerta, com janela de um dia
- **THEN** vêm as leituras da madrugada e não as leituras de rotina de dias antes

#### Scenario: Mais acessos que o limite
- **WHEN** há mais acessos na janela do que o limite da busca
- **THEN** a resposta traz os mais recentes até o limite e o total encontrado
