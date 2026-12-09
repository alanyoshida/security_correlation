## MODIFIED Requirements

### Requirement: Dados de armazenamento em cloud
O padrão `T1530` SHALL começar num `DataStore` e responder:
- se ele está exposto à internet e se guarda um pote de ouro;
- quais identidades o alcançam, quem pode se transformar nelas e os recursos e credenciais que agem com elas;
- quais desses recursos estão expostos à internet.

Os fatos SHALL trazer os achados e incidentes do armazenamento, os achados dos recursos que agem com essas identidades e os acessos ao armazenamento no dia anterior ao instante da investigação.

#### Scenario: Bucket de comprovantes
- **WHEN** o padrão roda a partir do `comprovantes-pagamentos`
- **THEN** aparecem a exposição direta, o pote de ouro "Dados de cartão", a chave `AKIASYNTEXEMPLO00001` entre as credenciais e o achado `ACH-SYNT-00006`

#### Scenario: Incidente anterior do bucket de etiquetas
- **WHEN** o padrão roda a partir do `etiquetas-logistica`
- **THEN** a exposição fica vazia e os fatos trazem o incidente `INC-SYNT-0004`

#### Scenario: Leituras da madrugada do alerta
- **WHEN** o padrão roda a partir do `comprovantes-pagamentos` às 03:12 do dia do alerta
- **THEN** os acessos trazem as leituras da `api-checkout-role` e as exclusões da `worker-conciliacao-role` daquela madrugada, com o total, e não as leituras de rotina de dias antes

### Requirement: Destruição de dados
O padrão `T1485` SHALL começar numa `Identity` e responder:
- quais bancos e buckets ela e as identidades em que se transforma alcançam;
- em quais contas estão, de quem são e quais guardam um pote de ouro;
- quais recursos agem com ela e quais credenciais autenticam como ela.

Os fatos SHALL trazer os achados e incidentes dos dados alcançados, os incidentes da identidade, os acessos que ela fez e os acessos aos dados alcançados, esses dois no dia anterior ao instante da investigação.

#### Scenario: Worker que escreve nos dados de pagamento
- **WHEN** o padrão roda a partir da `worker-conciliacao-role`
- **THEN** aparecem o `db-pagamentos` e o `comprovantes-pagamentos` no alcance a dados, o pote de ouro "Dados de cartão" e o `worker-conciliacao` como recurso que age com ela

#### Scenario: Exclusões feitas pela worker
- **WHEN** o padrão roda a partir da `worker-conciliacao-role` às 03:12 do dia do alerta
- **THEN** os acessos dela trazem as exclusões no `comprovantes-pagamentos` e no `db-pagamentos`, com o total, e os acessos aos dados alcançados trazem também as leituras da `api-checkout-role`
