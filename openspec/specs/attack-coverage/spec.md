# attack-coverage Specification

## Purpose
Diz, técnica por técnica da matriz de cloud do ATT&CK, o que o grafo e os fatos carregados conseguem investigar e quais dados faltam, numa página gerada do mapa e conferida contra a ontologia e os padrões. Serve para escolher os próximos padrões e as próximas fontes de dados.

## Requirements

### Requirement: Mapa de cobertura da matriz de cloud
O projeto SHALL manter um mapa de cobertura com todas as técnicas e subtécnicas da matriz IaaS do ATT&CK, na versão declarada no arquivo, e com as técnicas de fora da matriz que já têm padrão. Cada entrada SHALL trazer:
- o ID, o nome e as táticas;
- uma classificação: `covered`, `context_only` ou `needs_data`;
- as relações da ontologia que a investigação usaria;
- os dados que faltam;
- os padrões existentes;
- uma nota.

#### Scenario: Todas as entradas da matriz
- **WHEN** a conferência lê o mapa da versão 20
- **THEN** ele tem as 101 entradas da matriz IaaS, sem ID repetido, mais o `T1071`, marcado como de fora da matriz

#### Scenario: Técnica coberta
- **WHEN** a pessoa procura o `T1190` (exploração de aplicação exposta)
- **THEN** ele aparece como coberto, com as relações de exposição e os achados com exploit público

### Requirement: Dados que faltam num vocabulário fechado
Os dados que faltam SHALL vir de um vocabulário declarado no próprio mapa, em que cada tipo de dado diz o que é e a qual item do roadmap pertence. Uma entrada `context_only` ou `needs_data` MUST citar ao menos um tipo de dado; uma entrada `covered` MUST NOT citar nenhum.

#### Scenario: Dado fora do vocabulário
- **WHEN** uma entrada cita um dado que não está no vocabulário
- **THEN** a conferência falha e diz qual entrada e qual dado

#### Scenario: Técnica que depende de eventos
- **WHEN** a pessoa procura o `T1110.003` (password spraying)
- **THEN** ele aparece como `needs_data`, com os eventos de autenticação como dado que falta

### Requirement: Referências conferidas contra a ontologia e os padrões
A conferência SHALL falhar quando:
- uma relação citada não existe na ontologia em vigor;
- um padrão citado não existe em `ontology/patterns/`;
- um padrão de técnica do ATT&CK em `ontology/patterns/` não aparece no mapa;
- uma entrada com padrão está como `needs_data`.

#### Scenario: Padrão novo sem entrada no mapa
- **WHEN** alguém acrescenta um padrão `T1530` em `ontology/patterns/` e não atualiza o mapa
- **THEN** a conferência falha e aponta o `T1530`

### Requirement: Página gerada do mapa
A página `docs/cobertura-attack.md` SHALL ser gerada do mapa, com:
- o total por classificação e por tática;
- a tabela de cada tática;
- os dados que faltam, ordenados pelo número de técnicas que cada um destravaria.

A conferência SHALL falhar se a página não corresponde ao mapa.

#### Scenario: Página desatualizada
- **WHEN** o mapa muda e a página não é gerada de novo
- **THEN** a conferência falha e diz o comando que gera a página

#### Scenario: Prioridade das fontes
- **WHEN** a pessoa abre a página
- **THEN** a seção de dados que faltam lista os eventos de API da cloud no topo, com o número de técnicas que dependem deles e o item do roadmap

### Requirement: Técnicas atendidas pela configuração de recursos
O mapa de cobertura SHALL refletir que a configuração dos recursos está nos dados carregados. As técnicas cujo sinal está na configuração MUST NOT citar mais `resource_config` como dado que falta, e as lacunas de modelo resolvidas MUST sair do mapa: os tipos `Snapshot` e `Backup` e a região como atributo do recurso. Uma técnica que ainda depende de saber quem fez a mudança SHALL continuar citando os eventos de API.

#### Scenario: Snapshot criado
- **WHEN** a pessoa procura o `T1578.001` (criar snapshot)
- **THEN** ele não cita mais o tipo `Snapshot` como lacuna nem `resource_config` como dado que falta, e usa a relação `SNAPSHOT_OF`

#### Scenario: Log desligado
- **WHEN** a pessoa procura o `T1685.002` (desligar ou alterar log da nuvem)
- **THEN** ele não cita mais `resource_config` como dado que falta e continua citando os eventos de API, para saber quem desligou

### Requirement: Técnicas atendidas pela configuração do provedor de identidade
O mapa de cobertura SHALL refletir que a configuração do provedor de identidade está nos dados carregados. As técnicas cujo sinal está nessa configuração MUST NOT citar mais `identity_provider_config` como dado que falta, e a lacuna de modelo "atributo de conta padrão ou root na Identity" MUST sair do mapa. Uma técnica que ainda depende dos logins ou da emissão de tokens SHALL continuar citando os eventos de autenticação.

#### Scenario: MFA modificado
- **WHEN** a pessoa procura o `T1556.006` (MFA)
- **THEN** ele não cita mais `identity_provider_config` como dado que falta, usa as relações `AUTHENTICATED_BY` e `APPLIES_TO` e continua citando os eventos de autenticação

#### Scenario: Conta padrão
- **WHEN** a pessoa procura o `T1078.001` (contas padrão)
- **THEN** ele não cita mais a lacuna de modelo da conta padrão
