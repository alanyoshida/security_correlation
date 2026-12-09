# crown-jewel-suggestions Specification

## Purpose

Apontar bancos e buckets que parecem potes de ouro e não foram declarados, com a evidência de cada sinal, para que uma pessoa decida se os declara pela proposta de edição de sempre.

## Requirements

### Requirement: Sinais de um candidato
Para cada `Database` ou `Bucket` que nenhum pote de ouro designa, o sistema SHALL calcular os cinco sinais configurados em `context/crown_jewel_suggestions.yaml` (classificação dos dados, risco da unidade de negócio, identidades com escrita, uso observado e nome), cada um com a evidência. Um recurso sem nenhum sinal MUST NOT ser candidato, e o cálculo MUST NOT usar modelo de linguagem.

#### Scenario: Recurso com classificação e risco
- **WHEN** o sistema calcula as sugestões do cenário sintético
- **THEN** o `etiquetas-logistica` vem com os sinais de classificação (`pii`) e de risco da unidade (o risco alto "Vazamento de endereços de clientes" da Logística)

#### Scenario: Recurso já declarado
- **WHEN** o sistema calcula as sugestões do cenário sintético
- **THEN** o `db-pagamentos` e o `comprovantes-pagamentos`, que o pote "Dados de cartão" designa, não aparecem

### Requirement: Ordem e corte com total
As sugestões SHALL vir do candidato com mais sinais para o com menos e, no empate, pelo nome. Quando há corte, a resposta SHALL trazer o total de candidatos, e a tela SHALL mostrar "N de M".

#### Scenario: Corte
- **WHEN** a tela pede no máximo 2 sugestões no cenário sintético
- **THEN** vêm 2 candidatos, com o total de candidatos do gabarito

### Requirement: Sugestão vira proposta só por uma pessoa
O sistema MUST NOT criar proposta a partir de uma sugestão sozinho. Uma pessoa com papel de editor SHALL poder abrir a sugestão no editor com a declaração esboçada (o recurso em `designates`) e salvar a edição como uma proposta comum.

Ao salvar, o servidor SHALL recalcular os sinais do recurso e SHALL guardá-los em `evidence.suggested_by`. Ele MUST recusar a edição que cita uma sugestão de um recurso que não é mais candidato.

#### Scenario: Proposta a partir da sugestão
- **WHEN** um editor abre a sugestão do `etiquetas-logistica`, completa motivo, dono e impacto e salva
- **THEN** existe uma proposta de edição pendente do `crown_jewels.yaml` com `evidence.suggested_by` trazendo os sinais calculados no servidor, e o arquivo não muda até a aprovação

#### Scenario: Leitor não propõe
- **WHEN** um usuário só com papel de leitor vê as sugestões
- **THEN** ele vê os candidatos e os sinais, mas não o botão Propor, e a API recusa a edição

### Requirement: Gabarito no cenário sintético
O cenário sintético SHALL trazer `data_classification` no `etiquetas-logistica` (`pii`) e no `lake-vendas` (`confidential`), e o gabarito SHALL listar os candidatos e os sinais esperados, calculados pelo gerador a partir do próprio plano.

#### Scenario: Gabarito
- **WHEN** o sistema calcula as sugestões depois da carga do cenário sintético
- **THEN** os candidatos e os sinais são os do gabarito
