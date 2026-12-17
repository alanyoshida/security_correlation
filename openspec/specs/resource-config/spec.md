# resource-config Specification

## Purpose
Traz a configuração dos recursos e o histórico dela para a investigação: cada mudança de configuração vira um fato, com o valor de antes e o de depois; snapshots e backups viram nós do grafo, ligados ao recurso que copiam; e o recurso ganha a região. Responde técnicas cujo sinal está na configuração, como logs desligados, snapshot compartilhado, backup apagado e recurso numa região fora do uso.

## Requirements

### Requirement: Mudança de configuração como fato
Cada item do histórico de configuração de um recurso SHALL virar um fato do tipo `ConfigChange`, guardado só no Elasticsearch, no índice `config_changes`. O fato SHALL trazer o recurso como alvo, o instante da mudança, a configuração que mudou, o valor de antes, o de depois, a conta e a região. Um item cujo recurso não está no grafo SHALL entrar nas pendências da fonte, como em qualquer adaptador.

#### Scenario: Logs de um bucket desligados
- **WHEN** a carga lê o item que desliga os logs de acesso do bucket `logs-centralizados`
- **THEN** existe um fato `ConfigChange` com o bucket como alvo, a configuração de logs, o valor de antes ligado e o de depois desligado

#### Scenario: Recurso fora do grafo
- **WHEN** um item de configuração cita um recurso que o grafo não conhece
- **THEN** o fato fica sem alvo e a pendência da fonte registra o ID do recurso

### Requirement: Nenhuma aresta a partir de uma mudança de configuração
Uma mudança de configuração MUST NOT criar aresta no grafo. O grafo SHALL guardar o estado atual da topologia e os períodos de validade; a sequência de mudanças SHALL ficar nos fatos.

#### Scenario: Carga do histórico
- **WHEN** a carga do adaptador de configuração termina
- **THEN** as únicas arestas com uma fonte de configuração são `SNAPSHOT_OF`, `BACKUP_OF` e o `LOCATED_IN` dos snapshots e backups na conta

### Requirement: Snapshots e backups no grafo
Um snapshot ou um backup de um recurso SHALL ser um nó do grafo, do tipo `Snapshot` ou `Backup`, ambos guardiões de dados (`DataStore`). O nó SHALL ligar-se ao recurso copiado por `SNAPSHOT_OF` ou `BACKUP_OF`, com o início da validade no instante da criação e o fim no instante da remoção, quando houver. O nó SHALL ser criado a partir do histórico de configuração, com a fonte, e sair do grafo quando a fonte deixar de trazê-lo.

#### Scenario: Snapshot compartilhado do banco
- **WHEN** a carga lê o item de criação do snapshot do `db-pagamentos`
- **THEN** o grafo tem um nó `Snapshot` com `SNAPSHOT_OF` até o `db-pagamentos`
- **AND** o nó é um guardião de dados, alcançável pelas mesmas travessias que um bucket ou um banco

#### Scenario: Backup apagado
- **WHEN** a carga lê o item que apaga um backup do `db-pagamentos`
- **THEN** a aresta `BACKUP_OF` desse backup tem `until` no instante da remoção

### Requirement: Região do recurso
Um recurso SHALL poder ter o atributo `region`, vindo do inventário para os recursos que ele traz e do histórico de configuração para os snapshots e backups criados pelo adaptador. Cada fato `ConfigChange` SHALL trazer a região do item. Uma região fora das usadas pela organização SHALL ser visível na investigação como atributo do recurso.

#### Scenario: Recurso numa região fora do uso
- **WHEN** o inventário traz um bucket em `ap-southeast-3`
- **THEN** o nó do bucket tem `region` igual a `ap-southeast-3`
- **AND** o fato `ConfigChange` da criação dele tem a mesma região

### Requirement: Histórico de configuração nos dados sintéticos
Os dados sintéticos SHALL ter um histórico de configuração com resposta esperada, que inclui:
- o security group do load balancer de desenvolvimento, aberto e fechado em 2026-11-15;
- os logs de acesso do bucket `logs-centralizados` desligados antes do horário do alerta;
- um snapshot do `db-pagamentos` compartilhado com outra conta;
- um backup do `db-pagamentos` apagado;
- uma regra de ciclo de vida que apaga os objetos de um bucket;
- um bucket numa região fora do uso.

#### Scenario: Resposta esperada
- **WHEN** a carga dos dados sintéticos termina
- **THEN** os fatos `ConfigChange`, os snapshots, os backups e a região esperados estão carregados, sem pendências da fonte de configuração

### Requirement: Mudanças de configuração ao alcance dos agentes
Os agentes de investigação SHALL poder buscar as mudanças de configuração: pela busca livre de fatos, com o índice `config_changes`, e entre os fatos dos alvos de uma travessia. A busca SHALL respeitar os limites e totais das outras buscas de fatos.

#### Scenario: Busca livre no índice de configuração
- **WHEN** o agente busca no índice `config_changes` as mudanças do bucket `logs-centralizados`
- **THEN** a resposta traz o fato dos logs desligados, com o total encontrado

### Requirement: Mudança da configuração de identidade como fato
Uma mudança da configuração de identidade SHALL virar um fato `ConfigChange` no mesmo índice `config_changes`, com alvo numa identidade, numa conta ou projeto, num provedor de identidade ou numa política de acesso. O fato SHALL trazer o provedor e o tipo do objeto no lugar do tipo de recurso, o instante, a configuração, o valor de antes e o de depois.

#### Scenario: Política de senha de um provedor afrouxada
- **WHEN** a carga lê a captura do Keycloak com a política de senha mais fraca
- **THEN** existe um fato `ConfigChange` no índice `config_changes` com o provedor Keycloak como alvo, a configuração `password_policy` e os dois valores
