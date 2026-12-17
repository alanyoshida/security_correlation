## Why

O grafo sabe o que existe e quem alcança o quê, mas não sabe como cada recurso está configurado nem como a configuração mudou. O mapa de cobertura do ATT&CK (R20) marca 15 técnicas com o dado `resource_config` faltando. Entre elas estão desligar logs (`T1685.002`), criar snapshot para levar dados (`T1578.001`), apagar backups (`T1490`), regra de ciclo de vida que apaga um bucket (`T1485.001`) e região fora do uso (`T1535`).

O R7 deixou uma lacuna: o Cartography só traz o estado de agora, então uma exposição que fechou some sem data de fim. O histórico de configuração do security group é o que dá essa data.

Esta change é a fase 1 do R23: a configuração dos recursos. A configuração do provedor de identidade (MFA, acesso condicional, federação) fica para a fase 2.

## What Changes

- **Mudança de configuração como fato.** Um tipo de fatos novo, `ConfigChange`, no índice `config_changes`, só no Elasticsearch. Cada fato é um item do histórico de configuração no formato do AWS Config: o recurso, o instante, a configuração que mudou, o valor de antes e o de depois. O alvo do fato é o recurso.
- **Coletor do histórico.** `context/config_history.py` lê os itens brutos do AWS Config (fonte `aws_config_items`) e calcula o que depende de mais de um item: a diferença de cada item para o anterior, os períodos de exposição e o período de vida de cada snapshot e backup.
- **Adaptadores `aws_config` e `config_inventory`.** O primeiro gera os fatos `ConfigChange`. O segundo cria os nós de snapshot e backup pela forma `create` do R7, ligados ao recurso de origem e à conta.
- **Snapshots e backups no grafo.** Tipos novos `Snapshot` e `Backup`, filhos de `DataStore`, porque guardam uma cópia dos dados. Relações novas `SNAPSHOT_OF` e `BACKUP_OF`, até o recurso copiado.
- **Região do recurso.** Atributo `region` em `Resource`, vindo do inventário e, nos snapshots e backups, do histórico.
- **Fim da exposição pelo histórico.** O coletor lê do histórico as regras abertas para a internet de cada security group e os recursos ligados a ele, e escreve os documentos de `cloud_exposure` com `rule_added_at` e `rule_removed_at`. Assim, uma exposição que fechou chega ao grafo com a data de fim, pelo adaptador do R7, sem mudar o adaptador.
- **Dados sintéticos.** O gerador passa a escrever o histórico de configuração do cenário: o security group do load balancer de desenvolvimento, aberto e fechado em 2026-11-15; os logs de um bucket desligados; um snapshot do `db-pagamentos` compartilhado; um backup apagado; uma regra de ciclo de vida e um bucket numa região fora do uso. A exposição de nuvem sintética passa a vir do coletor.
- **Ferramentas dos agentes.** O índice `config_changes` entra na busca livre de fatos e nos fatos de uma travessia.
- **Mapa de cobertura.** As técnicas que o dado novo atende mudam de estado, e as lacunas de modelo resolvidas (tipo `Snapshot`, tipo `Backup`, região) saem do mapa.

## Capabilities

### New Capabilities
- `resource-config`: o histórico de configuração dos recursos como fato, o coletor e os adaptadores `aws_config` e `config_inventory`, snapshots e backups no grafo e a região do recurso.

### Modified Capabilities
- `internet-exposure`: a exposição de nuvem dos dados sintéticos passa a vir do coletor sobre o histórico de configuração, e uma exposição encerrada tem a data de fim tirada desse histórico.
- `attack-coverage`: o dado `resource_config` passa a existir nos dados carregados, e o mapa registra as técnicas que ele atende.

## Impact

- **Ontologia:** `ontology/ontology.yaml` (tipos `ConfigChange`, `Snapshot` e `Backup`, relações `SNAPSHOT_OF` e `BACKUP_OF`, atributo `region`) e os adaptadores novos `ontology/adapters/aws_config.yaml` e `config_inventory.yaml`.
- **Código:** `context/config_history.py` (novo), a descoberta (pular a fonte bruta que só alimenta o coletor), `context/toolbox.py` (índice na busca de fatos), `synthetic/generate.py` (histórico de configuração, região no inventário e exposição de nuvem pelo coletor), `experiments/aws-rehearsal/translate.py` (região).
- **Docs:** `docs/attack-coverage/coverage.yaml`, a página gerada `docs/cobertura-attack.md`, `docs/roteiro-investigacao.md` e `docs/roadmap.md`.
- **Fora desta change:** a configuração do provedor de identidade (fase 2 do R23), o ensaio com uma conta real e o AWS Config do Moto, que não guarda histórico.
