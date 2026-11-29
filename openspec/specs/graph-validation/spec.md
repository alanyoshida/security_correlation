# graph-validation Specification

## Purpose

Confere os nós e as arestas carregados contra a ontologia, para que dados que a contradizem sejam conhecidos antes de uma investigação se apoiar neles.

## Requirements

### Requirement: Nós conferidos contra os tipos
O verificador SHALL acusar nó de tipo que a ontologia não declara, nó de tipo abstrato ou de mixin, nó sem uma propriedade obrigatória, e propriedade com valor fora da faixa declarada.

#### Scenario: Tipo desconhecido
- **WHEN** existe um nó cujo tipo não está em `types`
- **THEN** o verificador acusa o nó e o tipo

#### Scenario: Nó de tipo abstrato
- **WHEN** existe um nó cujo tipo é `Compute`, marcado `abstract: true`
- **THEN** o verificador acusa o nó

#### Scenario: Propriedade obrigatória ausente
- **WHEN** um nó `Image` não tem `digest`
- **THEN** o verificador acusa o nó e a propriedade

#### Scenario: Valor fora da lista
- **WHEN** um nó `Scope` tem `level` com um valor que não está em `ScopeLevel`
- **THEN** o verificador acusa o nó, a propriedade e o valor

### Requirement: Arestas conferidas contra as relações
O verificador SHALL acusar aresta de relação que a ontologia não declara, aresta cuja origem ou cujo destino é de tipo não permitido, aresta que aponta para nó inexistente, e aresta de uma relação declarada com `storage: facts`.

#### Scenario: Relação desconhecida
- **WHEN** existe uma aresta cujo tipo não está em `relationships`
- **THEN** o verificador acusa a aresta

#### Scenario: Origem de tipo não permitido
- **WHEN** uma aresta `RUNS_ON` parte de um nó `Bucket`
- **THEN** o verificador acusa a aresta e diz os tipos permitidos

#### Scenario: Destino por mixin
- **WHEN** uma relação aceita um mixin como origem e a aresta parte de um nó cujo tipo aplica esse mixin
- **THEN** o verificador não acusa nada

#### Scenario: Relação de fatos gravada no grafo
- **WHEN** existe no grafo uma aresta `AFFECTS`
- **THEN** o verificador acusa a aresta

### Requirement: Propriedades de toda aresta
O verificador SHALL acusar aresta sem `source`, aresta sem `since`, `since` ou `until` que não é data e hora, `until` anterior a `since`, e `confidence` fora do intervalo de 0 a 1.

#### Scenario: Aresta sem origem do dado
- **WHEN** uma aresta não tem `source`
- **THEN** o verificador acusa a aresta

#### Scenario: Fim antes do início
- **WHEN** uma aresta tem `until` anterior a `since`
- **THEN** o verificador acusa a aresta

#### Scenario: Início que não é data
- **WHEN** uma aresta tem `since` com o texto "ontem"
- **THEN** o verificador acusa a aresta e o valor

#### Scenario: Confiança fora da faixa
- **WHEN** uma aresta tem `confidence` igual a 1.5
- **THEN** o verificador acusa a aresta

### Requirement: Regras e restrições declaradas são aplicadas
O verificador SHALL aplicar aos dados todas as `rules`, `unique_keys`, `required_from` e `single_source` declaradas na ontologia, sem código específico por regra.

#### Scenario: Ligação inferida sem confiança
- **WHEN** uma aresta tem `source: inferred` e não tem `confidence`
- **THEN** o verificador acusa a aresta e cita a regra pela descrição

#### Scenario: Duas imagens com o mesmo digest
- **WHEN** dois nós `Image` têm o mesmo `digest`
- **THEN** o verificador acusa os dois nós

#### Scenario: Recurso sem escopo
- **WHEN** um nó descendente de `Resource` não tem aresta `LOCATED_IN` vigente
- **THEN** o verificador acusa o nó

#### Scenario: Endereço com dois donos ao mesmo tempo
- **WHEN** dois recursos têm arestas `HAS_ADDRESS` para o mesmo endereço com períodos que se sobrepõem
- **THEN** o verificador acusa o endereço e as duas arestas

### Requirement: Sem alarme falso nos dados válidos
O verificador SHALL NOT acusar nada no grafo carregado a partir dos dados sintéticos do projeto, nem em variações válidas dele.

#### Scenario: Grafo sintético
- **WHEN** o verificador roda sobre o grafo carregado pelos dados sintéticos
- **THEN** o relatório não tem defeito

#### Scenario: Aresta encerrada
- **WHEN** uma aresta tem `until` posterior a `since`
- **THEN** o verificador não acusa nada

### Requirement: Relatório por classe de defeito
O verificador SHALL produzir um relatório com a contagem por classe de defeito e, para cada defeito, o nó ou a aresta, a regra violada e o valor encontrado. Ele SHALL poder ser executado por comando, e a carga SHALL executá-lo ao terminar e incluir a contagem no resumo. Defeito nos dados SHALL NOT desfazer a carga.

#### Scenario: Execução por comando
- **WHEN** uma pessoa executa o verificador sobre o grafo
- **THEN** recebe a contagem por classe e a lista de defeitos, e o código de saída é diferente de zero se houver algum

#### Scenario: Resumo da carga
- **WHEN** a carga termina
- **THEN** o resumo traz quantos defeitos foram encontrados, por classe, e os dados carregados continuam no grafo

### Requirement: Cobertura medida
O verificador SHALL detectar por completo as 18 classes de defeito definidas em `experiments/semantic-standards/PROTOCOLO.md`, medidas com defeitos plantados no grafo sintético, e SHALL aprovar todos os controles sem defeito.

#### Scenario: Defeitos plantados
- **WHEN** cada uma das 18 classes de defeito é plantada no grafo sintético, em vários lugares
- **THEN** o verificador acusa todos os grafos com defeito

#### Scenario: Controles
- **WHEN** o verificador roda sobre o grafo original e sobre variações válidas
- **THEN** nenhum é acusado
