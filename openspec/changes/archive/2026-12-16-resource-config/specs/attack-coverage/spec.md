## ADDED Requirements

### Requirement: Técnicas atendidas pela configuração de recursos
O mapa de cobertura SHALL refletir que a configuração dos recursos está nos dados carregados. As técnicas cujo sinal está na configuração MUST NOT citar mais `resource_config` como dado que falta, e as lacunas de modelo resolvidas MUST sair do mapa: os tipos `Snapshot` e `Backup` e a região como atributo do recurso. Uma técnica que ainda depende de saber quem fez a mudança SHALL continuar citando os eventos de API.

#### Scenario: Snapshot criado
- **WHEN** a pessoa procura o `T1578.001` (criar snapshot)
- **THEN** ele não cita mais o tipo `Snapshot` como lacuna nem `resource_config` como dado que falta, e usa a relação `SNAPSHOT_OF`

#### Scenario: Log desligado
- **WHEN** a pessoa procura o `T1685.002` (desligar ou alterar log da nuvem)
- **THEN** ele não cita mais `resource_config` como dado que falta e continua citando os eventos de API, para saber quem desligou
