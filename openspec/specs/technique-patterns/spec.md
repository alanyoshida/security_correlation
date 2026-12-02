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

Os fatos SHALL trazer os achados e incidentes do armazenamento e os achados dos recursos que agem com essas identidades.

#### Scenario: Bucket de comprovantes
- **WHEN** o padrão roda a partir do `comprovantes-pagamentos`
- **THEN** aparecem a exposição direta, o pote de ouro "Dados de cartão", a chave `AKIASYNTEXEMPLO00001` entre as credenciais e o achado `ACH-SYNT-00006`

#### Scenario: Incidente anterior do bucket de etiquetas
- **WHEN** o padrão roda a partir do `etiquetas-logistica`
- **THEN** a exposição fica vazia e os fatos trazem o incidente `INC-SYNT-0004`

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
- **THEN** os casos dos cinco padrões passam

#### Scenario: Mapa nomeia os padrões
- **WHEN** a conferência do mapa roda (`python -m context.attack_coverage --check`)
- **THEN** as entradas `T1190`, `T1048`, `T1552.001`, `T1530` e `T1021` nomeiam o padrão de mesmo ID, e a `T1530` e a `T1021` continuam "só contexto"
