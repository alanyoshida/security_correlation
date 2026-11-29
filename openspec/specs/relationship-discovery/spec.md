# relationship-discovery Specification

## Purpose

Propõe ligações entre entidades quando dois campos de identificação aparecem juntos nos documentos de uma fonte, separando a regra que só alimenta uma relação já existente da relação que a ontologia ainda não tem.

## Requirements

### Requirement: Pares de campos que coocorrem
A descoberta SHALL considerar como candidatos a relação os pares de campos do mesmo documento que estejam mapeados no adaptador ou em proposta de mapeamento, e MUST medir em quantos documentos os dois aparecem com valores que casam com entidades.

#### Scenario: Par com suporte
- **WHEN** 40 documentos de um inventário trazem um workload e uma identidade que casam com entidades do grafo
- **THEN** o par entra como candidato com suporte 40

#### Scenario: Suporte insuficiente
- **WHEN** um par aparece casado em menos documentos que o suporte mínimo configurado
- **THEN** o par não gera proposta e aparece no relatório como descartado por suporte

### Requirement: Regra para relação existente
Quando a ontologia já tem uma relação cujos lados aceitam os tipos do par e o grafo já a usa entre esses tipos (ou ainda não tem nenhuma aresta dela), a descoberta SHALL propor só a regra de adaptador que cria essas arestas, e MUST NOT propor relação nova.

#### Scenario: Relação já declarada
- **WHEN** o par liga `Workload` a `WorkloadIdentity` e a ontologia declara `USES_IDENTITY` de `Compute` para `Identity`
- **THEN** a proposta é uma regra de adaptador para `USES_IDENTITY`

#### Scenario: Tipos compatíveis, mas uso diferente
- **WHEN** o par liga computações às identidades que elas usam, e a única relação compatível é `ACCESSES` (Identidade para Recurso), que o grafo só usa de identidades para dados
- **THEN** a descoberta não propõe regra para `ACCESSES` e propõe uma relação nova

#### Scenario: Arestas que já existem no grafo
- **WHEN** as arestas que a regra criaria já existem no grafo vindas de outra fonte
- **THEN** a proposta informa a sobreposição com a fonte existente e quantas arestas seriam novas

### Requirement: Proposta de relação nova
Quando nenhuma relação da ontologia aceita os tipos do par, a descoberta SHALL propor uma relação nova com os tipos de origem e destino, o sentido, a cardinalidade observada e um nome provisório, e MUST marcar o nome como pendente de decisão humana.

#### Scenario: Ligação que a ontologia não tem
- **WHEN** uma fonte liga workloads a bancos e nenhuma relação aceita `Workload` para `Database`
- **THEN** a descoberta propõe uma relação nova de `Workload` para `Database`, com o nome marcado como provisório

#### Scenario: Tipos de origem e destino generalizados
- **WHEN** a mesma ligação aparece de `Workload` e de `Function` para `Database`
- **THEN** a proposta usa o ancestral comum mais específico (`Compute`) como origem e lista os subtipos observados

### Requirement: Sentido da relação vem dos dados
A descoberta SHALL indicar o sentido proposto pela cardinalidade observada e MUST registrar a cardinalidade nos dois sentidos como evidência.

#### Scenario: Muitos para um
- **WHEN** cada workload aponta para um cluster e cada cluster recebe vários workloads
- **THEN** a proposta registra a cardinalidade muitos para um e o sentido do workload para o cluster

### Requirement: Inferência não fica visível antes da aprovação
A descoberta SHALL NOT gravar nada nos armazenamentos. Arestas de uma proposta só SHALL existir no grafo marcadas como `in_trial`, quando alguém põe a proposta em teste, e MUST ficar invisíveis para investigações que não informem aquela proposta.

#### Scenario: Descoberta não escreve no grafo
- **WHEN** a descoberta termina com propostas de relação pendentes
- **THEN** o número de arestas no grafo é o mesmo de antes da descoberta

#### Scenario: Proposta em teste não aparece para os outros
- **WHEN** uma proposta de relação está em teste e alguém investiga sem informar a proposta
- **THEN** a investigação não percorre nenhuma aresta dessa proposta
