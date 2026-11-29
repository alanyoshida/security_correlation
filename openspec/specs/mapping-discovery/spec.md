# mapping-discovery Specification

## Purpose

Examina os campos de uma fonte bruta no Elastic e propõe a qual tipo existente da ontologia cada campo de identificação pertence, com a evidência medida contra as entidades do grafo.

## Requirements

### Requirement: Perfil de campos da fonte
A descoberta SHALL produzir, para cada campo de um índice bruto, o perfil: forma predominante dos valores, número de valores distintos, parcela de documentos sem o campo e uma amostra de valores. O perfil MUST ser determinístico para os mesmos dados.

#### Scenario: Forma reconhecida
- **WHEN** um campo contém valores no formato de ARN da AWS
- **THEN** o perfil registra a forma `arn_aws` e a parcela de valores que segue esse formato

#### Scenario: Mesmos dados, mesmo perfil
- **WHEN** a descoberta roda duas vezes sobre os mesmos índices
- **THEN** os dois perfis são idênticos

### Requirement: Campos sem poder de identificação são descartados
A descoberta SHALL descartar como candidato a ID todo campo cujo número de valores distintos ou cuja razão entre distintos e documentos esteja abaixo dos limites configurados, e MUST registrar o descarte e o motivo.

#### Scenario: Campo de baixa cardinalidade
- **WHEN** um campo tem só os valores `prod` e `dev`
- **THEN** o campo não gera proposta e aparece no relatório como descartado por cardinalidade

### Requirement: Taxa de casamento contra o grafo
Para cada campo candidato, a descoberta SHALL medir a parcela de valores distintos que casam com IDs de entidades do grafo, por tipo, primeiro por igualdade exata e depois por cada normalização da lista fechada, e MUST guardar qual normalização produziu cada taxa.

#### Scenario: Casamento depois de normalizar
- **WHEN** o campo `asset.cloud.instance_id` traz `i-...` e o grafo guarda ARNs de instância
- **THEN** a taxa exata é zero, a taxa com a normalização de ID de instância para ARN é registrada, e a proposta usa essa normalização

### Requirement: Proposta de mapeamento para tipo existente
A descoberta SHALL propor o mapeamento de um campo para um tipo existente quando a melhor taxa de casamento atinge o limite configurado e só um tipo atinge esse limite. A descoberta MUST NOT propor tipos novos.

#### Scenario: Mapeamento forte
- **WHEN** 95% dos valores distintos de um campo casam com IDs de `VirtualMachine`
- **THEN** a descoberta gera uma proposta de mapeamento do campo para `VirtualMachine`, com a taxa, a normalização, amostras de casamento e os valores que não casaram

#### Scenario: Taxa abaixo do limite
- **WHEN** a melhor taxa de um campo fica entre o limite fraco e o limite de proposta
- **THEN** o campo aparece no relatório como candidato fraco e não gera proposta

### Requirement: Ambiguidade entre tipos é declarada
Quando mais de um tipo atinge o limite de casamento para o mesmo campo, a descoberta SHALL marcar o campo como ambíguo, listando os tipos e as taxas, e MUST NOT escolher um deles.

#### Scenario: Nome curto que casa com vários tipos
- **WHEN** os valores de um campo casam com nomes de `Repository` e de `Workload` em taxas parecidas
- **THEN** a descoberta registra o campo como ambíguo entre os dois tipos e não gera proposta de mapeamento

### Requirement: Campo já mapeado não é reproposto
A descoberta SHALL ignorar os campos que o adaptador da fonte já mapeia e os que têm proposta rejeitada com o mesmo conteúdo.

#### Scenario: Campo coberto pelo adaptador
- **WHEN** o adaptador do Snyk já mapeia `project.name` para `Repository`
- **THEN** a descoberta não gera proposta para esse campo
