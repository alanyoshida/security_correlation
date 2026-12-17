## 1. Ontologia

- [x] 1.1 `ontology/ontology.yaml`:
  - tipo de fatos `ConfigChange` (D2);
  - tipos `Snapshot` e `Backup` filhos de `DataStore`;
  - relações `SNAPSHOT_OF` e `BACKUP_OF`;
  - atributo opcional `region` em `Resource`.

  Conferir com `python -m ontology.validate`, os testes da ontologia e a conferência do que fica no grafo e no Elasticsearch (R25).
- [x] 1.2 Adaptadores `ontology/adapters/aws_config.yaml` (fatos, sem relações) e `config_inventory.yaml` (`create` do snapshot e do backup, `SNAPSHOT_OF`, `BACKUP_OF` e `LOCATED_IN`, com `since` e `until`), aceitos pelo validador.

## 2. Coletor do histórico

- [x] 2.1 `context/config_history.py`:
  - diferença de cada item para o anterior, por configuração nomeada (D2), com `change.before` vazio no primeiro item;
  - períodos de vida de snapshots e backups (`config_inventory`);
  - períodos de exposição a partir dos security groups (D4), só para `0.0.0.0/0` e `::/0`.

  Testes de unidade sem os stores: regra fechada, regra reaberta (dois períodos), regra só com rede interna, recurso desligado do grupo, snapshot apagado, primeiro item.
- [x] 2.2 Onde o coletor roda (D1): o gerador grava as fontes derivadas; `python -m context.config_history` reescreve os índices derivados a partir de `raw-aws_config_items` e reprocessa as três fontes. Declarar num lugar só as fontes que só alimentam um coletor, e fazer a descoberta pulá-las. Testes do comando e da descoberta.

## 3. Dados sintéticos

- [x] 3.1 Gerador:
  - região no inventário de cada recurso, com um bucket numa região fora do uso (o ARN de um bucket não tem região, então o sorteio dos achados não muda);
  - itens do AWS Config do cenário: o security group e o load balancer de desenvolvimento (abertos, fechados em 2026-11-15), o security group e a instância do bastion, a retenção de backup do `db-pagamentos` zerada, os logs do `logs-centralizados` desligados, o snapshot do `db-pagamentos` compartilhado, um backup apagado e uma regra de ciclo de vida;
  - a exposição de nuvem deixa de ser escrita pelo gerador e passa a vir do coletor;
  - a resposta esperada no gabarito.

  Guardar o estado do banco antes e conferir depois que a exposição continua a mesma, com as mesmas prioridades dos caminhos de ataque.
- [x] 3.2 Testes com os stores:
  - fatos `ConfigChange` com alvo, antes e depois;
  - pendência de um recurso fora do grafo;
  - snapshot e backup com `SNAPSHOT_OF` e `BACKUP_OF`, e `until` no backup apagado;
  - nenhuma aresta de configuração fora dessas;
  - a exposição fechada com `until` vinda do histórico;
  - a região na instância e no fato.

## 4. Agentes e cobertura

- [x] 4.1 `context/toolbox.py`: `config_changes` na busca livre de fatos; `ConfigChange` entre os fatos de uma travessia, com limites e totais. Rever os testes das sugestões de pote de ouro com o snapshot do banco. Testes nos testes do agente de investigação e do MCP.
- [x] 4.2 `docs/attack-coverage/coverage.yaml`: tirar `resource_config` das técnicas atendidas, tirar as lacunas de modelo resolvidas (tipos `Snapshot` e `Backup`, região) e citar `SNAPSHOT_OF` e `BACKUP_OF` onde a investigação os usa. Regenerar `docs/cobertura-attack.md` e conferir com `python -m context.attack_coverage --check`.
- [x] 4.3 `experiments/aws-rehearsal/translate.py`: a região que o Cartography grava vira `region`. Registrar no relatório que o AWS Config do Moto não guarda histórico.

## 5. Documentação e verificação

- [x] 5.1 `docs/roteiro-investigacao.md` (o histórico de configuração e de onde vem o fim de uma exposição), a página da ontologia, se houver, e o roadmap com o R23 em andamento, fase 1 desta change.
- [x] 5.2 `openspec validate resource-config --strict`, a suíte da COGL e a suíte completa do projeto.

## Workflow follow-up

- Arquivar a change, sincronizar as specs e abrir o PR, quando pedido.
- Fase 2 do R23: a configuração do provedor de identidade.
- Padrões de técnica sobre o histórico (logs desligados, snapshot compartilhado, backup apagado), se o mapa de cobertura mostrar que valem.
