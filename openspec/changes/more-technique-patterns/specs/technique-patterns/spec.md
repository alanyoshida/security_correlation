## ADDED Requirements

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

Os fatos SHALL trazer os achados e incidentes dos dados alcançados e os incidentes da identidade.

#### Scenario: Worker que escreve nos dados de pagamento
- **WHEN** o padrão roda a partir da `worker-conciliacao-role`
- **THEN** aparecem o `db-pagamentos` e o `comprovantes-pagamentos` no alcance a dados, o pote de ouro "Dados de cartão" e o `worker-conciliacao` como recurso que age com ela

## MODIFIED Requirements

### Requirement: Caso de teste e mapa para cada padrão de técnica
Cada padrão de técnica SHALL ter um caso em `cases/` sobre os dados sintéticos, com os saltos e os fatos do gabarito do gerador, e SHALL ser nomeado pela entrada da técnica no mapa de cobertura. A classificação da técnica no mapa não muda por ter padrão.

#### Scenario: Casos na suíte
- **WHEN** a suíte de casos roda sobre os dados sintéticos
- **THEN** os casos dos nove padrões de técnica passam

#### Scenario: Mapa nomeia os padrões
- **WHEN** a conferência do mapa roda (`python -m context.attack_coverage --check`)
- **THEN** as entradas `T1190`, `T1048`, `T1552.001`, `T1530`, `T1021`, `T1078`, `T1199`, `T1552.005` e `T1485` nomeiam o padrão de mesmo ID
- **AND** a `T1530`, a `T1021`, a `T1078`, a `T1199`, a `T1552.005` e a `T1485` continuam "só contexto"
