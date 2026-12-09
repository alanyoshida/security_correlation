# technique-patterns Specification

## Purpose
Padrões de investigação por técnica do ATT&CK (`ontology/patterns/T*.yaml`): de qual tipo cada um parte, o que responde sobre exposição, código, identidade, alcance e potes de ouro, e a regra de que cada padrão tem um caso de teste sobre os dados sintéticos e é nomeado pela entrada da técnica no mapa de cobertura.

## Requirements

### Requirement: Aplicação exposta explorada
O padrão `T1190` SHALL começar num `Compute` e responder:
- por onde a internet chega a ele: ponto de entrada ou exposição direta, em vigor no horário;
- qual imagem e qual repositório ele roda;
- com qual identidade age, em quem ela se transforma, o que alcança e quais potes de ouro.

Os fatos SHALL trazer os achados do recurso, da imagem e do repositório, os incidentes do recurso e os achados do alcance.

#### Scenario: api-checkout de produção
- **WHEN** o padrão roda a partir do `api-checkout` da conta `pagamentos-prod`, no horário do alerta
- **THEN** aparecem o `lb-api-checkout` como ponto de entrada, o repositório `api-checkout` com o achado `ACH-SYNT-00001` e o pote de ouro "Dados de cartão" no alcance

#### Scenario: Ponto de entrada fechado antes do alerta
- **WHEN** o padrão roda a partir do `api-checkout` de `pagamentos-dev`, cujo balanceador foi fechado antes do alerta
- **THEN** os saltos de ponto de entrada e de exposição ficam vazios

#### Scenario: Exposição direta
- **WHEN** o padrão roda a partir do `bastion-pagamentos`
- **THEN** a exposição direta chega à internet, sem ponto de entrada

### Requirement: Saída de dados por outro protocolo
O padrão `T1048` SHALL começar num `NetworkAddress` e responder:
- qual recurso tinha o endereço no horário;
- com quais destinos externos ele falou no dia que termina no horário;
- o que a identidade dele alcança e quais potes de ouro.

Os fatos SHALL trazer os fluxos do recurso e os achados do alcance.

#### Scenario: IP do cenário
- **WHEN** o padrão roda a partir do IP do cenário na rede `vpc-pagamentos-prod`, no horário do alerta
- **THEN** aparecem o `api-checkout` de produção, o destino externo `203.0.113.50` e os fluxos `flow-0001` a `flow-0004`

### Requirement: Credenciais em arquivos
O padrão `T1552.001` SHALL começar num `Repository` e responder:
- quais imagens são feitas dele e quais recursos as rodam, em quais contas;
- com qual identidade esses recursos agem, as credenciais dela, em quem se transforma e o que alcança.

Os fatos SHALL trazer os achados do repositório e das imagens, os incidentes dos recursos e os achados do alcance.

#### Scenario: Repositório api-checkout
- **WHEN** o padrão roda a partir do repositório `api-checkout`
- **THEN** aparecem o `api-checkout` de produção e o de desenvolvimento, os achados de segredo no código do repositório e o incidente `INC-SYNT-0001` (credencial exposta em log)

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

### Requirement: Serviços remotos
O padrão `T1021` SHALL começar num `Compute` e responder:
- com quais recursos internos ele falou no dia que termina no horário;
- qual código roda em cada um, com qual identidade e o que ela alcança.

Os fatos SHALL trazer os fluxos do recurso de origem e os achados e incidentes dos vizinhos e das imagens deles.

#### Scenario: api-checkout fala com o api-antifraude
- **WHEN** o padrão roda a partir do `api-checkout` de produção, no horário do alerta
- **THEN** aparecem o `api-antifraude` como vizinho, a `api-antifraude-role` e o `db-pagamentos` no alcance dela

### Requirement: Caso de teste e mapa para cada padrão de técnica
Cada padrão de técnica SHALL ter um caso em `cases/` sobre os dados sintéticos, com os saltos e os fatos do gabarito do gerador, e SHALL ser nomeado pela entrada da técnica no mapa de cobertura. A classificação da técnica no mapa não muda por ter padrão.

#### Scenario: Casos na suíte
- **WHEN** a suíte de casos roda sobre os dados sintéticos
- **THEN** os casos dos nove padrões de técnica passam

#### Scenario: Mapa nomeia os padrões
- **WHEN** a conferência do mapa roda (`python -m context.attack_coverage --check`)
- **THEN** as entradas `T1190`, `T1048`, `T1552.001`, `T1530`, `T1021`, `T1078`, `T1199`, `T1552.005` e `T1485` nomeiam o padrão de mesmo ID
- **AND** a `T1530`, a `T1021`, a `T1078`, a `T1199`, a `T1552.005` e a `T1485` continuam "só contexto"

### Requirement: Contas válidas
O padrão `T1078` SHALL começar numa `Identity` e responder:
- em qual conta ela está, quais credenciais autenticam como ela e quais recursos agem com ela;
- se a internet chega a esses recursos;
- quem pode se transformar nela, em quem ela se transforma, o que alcança, em quais contas e quais potes de ouro.

Os fatos SHALL trazer os incidentes da identidade e das credenciais e os achados do alcance.

#### Scenario: Pessoa com chave de acesso
- **WHEN** o padrão roda a partir de `ana.exemplo`
- **THEN** aparecem a chave `AKIASYNTEXEMPLO00001`, o `comprovantes-pagamentos` no alcance e o pote de ouro "Dados de cartão"

#### Scenario: Identidade de workload exposta
- **WHEN** o padrão roda a partir da `api-checkout-role` de `pagamentos-prod`
- **THEN** aparecem o `api-checkout` como recurso que age com ela, o `lb-api-checkout` como ponto de entrada, a `conciliacao-cross-role` entre as identidades em que se transforma e o `logs-centralizados` no alcance

### Requirement: Relação de confiança
O padrão `T1199` SHALL começar numa `Identity` e responder:
- em qual conta ela está;
- quem pode assumi-la, de quais contas, quais recursos agem com essas identidades e se a internet chega a eles;
- o que ela alcança, em quais contas e quais potes de ouro.

Os fatos SHALL trazer os incidentes da identidade e de quem a assume, os achados do alcance e os dos recursos que a assumem.

#### Scenario: Role que lê logs de outra conta
- **WHEN** o padrão roda a partir da `conciliacao-cross-role`
- **THEN** aparecem a `api-checkout-role` entre quem a assume, o `api-checkout` exposto pelo `lb-api-checkout`, o `logs-centralizados` no alcance e a conta `plataforma-shared` no escopo do alcance

### Requirement: API de metadados da instância
O padrão `T1552.005` SHALL começar num `Compute` e responder:
- por onde a internet chega a ele e qual código ele roda;
- qual identidade ele usa e quais credenciais autenticam como ela;
- em quem essa identidade se transforma, o que alcança, em quais contas e quais potes de ouro.

Os fatos SHALL trazer os achados do recurso, da imagem e do repositório, os incidentes da identidade e os achados do alcance.

#### Scenario: api-checkout de produção
- **WHEN** o padrão roda a partir do `api-checkout` de `pagamentos-prod`, no horário do alerta
- **THEN** aparecem o `lb-api-checkout`, a `api-checkout-role`, a `conciliacao-cross-role`, o `logs-centralizados` na conta `plataforma-shared` e o pote de ouro "Dados de cartão"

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
