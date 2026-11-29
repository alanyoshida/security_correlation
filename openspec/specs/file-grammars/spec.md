# file-grammars Specification

## Purpose

Dá gramática formal aos adaptadores de fonte, aos padrões de investigação e às propostas, para que a forma desses arquivos seja documentada e conferida do mesmo jeito que a da ontologia.

## Requirements

### Requirement: Gramática publicada para cada tipo de arquivo
O projeto SHALL publicar uma gramática legível por máquina para a ontologia, para o adaptador de fonte, para o padrão de investigação e para a proposta. Cada gramática SHALL dizer as chaves aceitas, quais são obrigatórias e o tipo de valor de cada uma, com uma descrição por chave.

#### Scenario: Quatro gramáticas
- **WHEN** uma pessoa abre a pasta das gramáticas
- **THEN** encontra uma para cada tipo de arquivo, cada chave com descrição

#### Scenario: Gramática e documento de referência coerentes
- **WHEN** as chaves das gramáticas são comparadas com o documento de referência
- **THEN** as duas listas são iguais

### Requirement: Chaves em inglês
As chaves e os valores fixos dos adaptadores, dos padrões e das propostas SHALL estar em inglês, seguindo a tabela de correspondência publicada. Textos livres escritos por pessoas, como perguntas de um salto e justificativas, SHALL ser aceitos em qualquer idioma. Os arquivos SHALL ficar nas pastas `ontology/adapters/`, `ontology/patterns/` e `proposals/<estado>/`, com os estados `pending`, `approved`, `rejected` e `invalid`.

#### Scenario: Adaptador convertido
- **WHEN** um adaptador é lido
- **THEN** usa `source`, `index`, `entities`, `field`, `type`, `normalization`, `fact` e `relationships` no lugar das chaves em português

#### Scenario: Texto livre em português
- **WHEN** um salto de um padrão tem a pergunta escrita em português
- **THEN** o arquivo é aceito

### Requirement: Arquivo conferido contra a gramática
A validação SHALL recusar chave desconhecida, chave obrigatória ausente e valor de tipo errado em qualquer adaptador, padrão ou proposta, dizendo o arquivo, o caminho da chave e o motivo.

#### Scenario: Chave digitada errado
- **WHEN** um adaptador tem `normalizaton` no lugar de `normalization`
- **THEN** a validação acusa a chave desconhecida, o arquivo e o caminho

#### Scenario: Chave obrigatória ausente
- **WHEN** um salto de um padrão não tem `relationship`
- **THEN** a validação acusa a falta e o salto

#### Scenario: Valor fora da lista
- **WHEN** um salto declara `direction` com um valor diferente de `forward` e `reverse`
- **THEN** a validação acusa o valor e lista os aceitos

### Requirement: Um valor ou uma lista
Onde o formato atual aceita um valor ou uma lista de valores, a gramática SHALL aceitar as duas formas e recusar qualquer outra.

#### Scenario: Salto parte de um ponto
- **WHEN** um salto declara `starts_from: start`
- **THEN** o arquivo é aceito

#### Scenario: Salto parte de vários pontos
- **WHEN** um salto declara `starts_from: [identity, assumable_identities]`
- **THEN** o arquivo é aceito

#### Scenario: Forma inválida
- **WHEN** um salto declara `starts_from` com um número ou um mapa
- **THEN** a validação acusa o valor

### Requirement: Conferência de significado mantida
Depois da gramática, a validação SHALL continuar conferindo o que depende da ontologia: tipo e relação citados existem, o tipo é permitido no lado da relação, o salto parte de um ponto já alcançado, a normalização existe e a relação de fatos não é usada como aresta.

#### Scenario: Salto cita relação inexistente
- **WHEN** um padrão tem a forma certa e um salto cita uma relação que a ontologia não declara
- **THEN** a validação acusa a relação desconhecida e o salto

#### Scenario: Adaptador mapeia para tipo de fatos
- **WHEN** um adaptador declara uma entidade cujo tipo é de fatos
- **THEN** a validação acusa que o tipo não é entidade do grafo

### Requirement: Arquivos do projeto válidos
Todos os adaptadores, padrões e propostas do repositório, depois de convertidos, SHALL passar pela gramática e pela conferência de significado.

#### Scenario: Validação do repositório
- **WHEN** a validação roda sobre o repositório convertido
- **THEN** nenhum adaptador, padrão ou proposta é acusado

#### Scenario: Proposta gerada pela descoberta
- **WHEN** a descoberta gera uma proposta nova
- **THEN** o arquivo gravado passa pela gramática

### Requirement: Conversão dos arquivos existentes
O projeto SHALL oferecer um comando que converte ontologia, adaptadores, padrões, histórico e propostas do formato anterior para o novo, preservando comentários e a ordem das declarações sempre que possível. A conversão SHALL NOT aprovar, rejeitar nem mudar o estado de nenhuma proposta.

#### Scenario: Conversão do repositório
- **WHEN** o comando roda sobre os arquivos do formato anterior
- **THEN** todos os arquivos convertidos passam na validação, e o número de tipos, relações, adaptadores, padrões e propostas é o mesmo de antes

#### Scenario: Propostas pendentes
- **WHEN** as 7 propostas pendentes são convertidas
- **THEN** continuam pendentes, com a mesma evidência e a mesma assinatura de conteúdo recalculada de forma coerente

#### Scenario: Conversão repetida
- **WHEN** o comando roda sobre arquivos já convertidos
- **THEN** não altera nada e informa que não há o que converter

### Requirement: Pastas e comandos em inglês
As pastas do projeto e os comandos de linha de comando SHALL ter nomes em inglês. Nenhuma pasta do formato anterior (`ontologia/`, `contexto/`, `descoberta/`, `sintetico/`, `propostas/`, `dados/`, `experimentos/`) SHALL continuar existindo depois da migração.

#### Scenario: Ontologia no lugar novo
- **WHEN** uma pessoa procura a ontologia depois da migração
- **THEN** encontra `ontology/ontology.yaml`, e `ontologia/` não existe

#### Scenario: Comando renomeado
- **WHEN** uma pessoa roda a carga dos dados sintéticos pelo comando documentado
- **THEN** o comando é `python3 -m context.load` e a origem padrão é `data/synthetic`

#### Scenario: Proposta pendente no lugar novo
- **WHEN** a descoberta grava uma proposta nova
- **THEN** o arquivo fica em `proposals/pending/`
