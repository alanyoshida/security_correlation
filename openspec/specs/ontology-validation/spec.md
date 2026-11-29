# ontology-validation Specification

## Purpose

Confere o arquivo da ontologia contra a linguagem antes que ele seja usado, para que um erro de escrita seja acusado com lugar e motivo em vez de passar em silêncio.

## Requirements

### Requirement: Palavra desconhecida é erro
O validador SHALL recusar qualquer chave que a linguagem não define, em qualquer nível do arquivo, e SHALL sugerir a palavra mais parecida quando houver uma.

#### Scenario: Palavra própria digitada errado
- **WHEN** um tipo declara `storge: graph`
- **THEN** o validador acusa a chave desconhecida, diz em qual tipo está e sugere `storage`

#### Scenario: Palavra da linguagem digitada errado
- **WHEN** um tipo declara `abstrct: true` ou `isa: Resource`
- **THEN** o validador acusa a chave desconhecida e sugere `abstract` ou `is_a`

### Requirement: Valor inválido é erro
O validador SHALL recusar valor de tipo errado ou fora da lista aceita em qualquer palavra da linguagem.

#### Scenario: Armazenamento que não existe
- **WHEN** um tipo declara `storage: graph2`
- **THEN** o validador acusa o valor e lista os armazenamentos aceitos

#### Scenario: Booleano escrito como texto
- **WHEN** uma relação declara `transitive: sim`
- **THEN** o validador acusa que o valor precisa ser verdadeiro ou falso

### Requirement: Referências precisam existir
O validador SHALL recusar referência a tipo, mixin, enum ou propriedade que não está declarado: em `is_a`, em `mixins`, em `from` e `to`, em `required_from`, em `range`, em `unique_keys` e nas condições das regras.

#### Scenario: Pai inexistente
- **WHEN** um tipo declara `is_a: Nonexistent`
- **THEN** o validador acusa o pai desconhecido e o tipo que o cita

#### Scenario: Relação aponta para tipo inexistente
- **WHEN** uma relação declara `from: [Nonexistent]`
- **THEN** o validador acusa o tipo desconhecido, a relação e o lado

#### Scenario: Faixa de valores inexistente
- **WHEN** uma propriedade declara `range: AccessLevl` e não há enum com esse nome
- **THEN** o validador acusa a faixa desconhecida

#### Scenario: Regra cita propriedade inexistente
- **WHEN** uma regra condicional cita em `slot_conditions` uma propriedade que o elemento não tem
- **THEN** o validador acusa a propriedade e a regra

### Requirement: Hierarquia sem ciclo
O validador SHALL recusar ciclo na hierarquia de tipos, passe ele ou não por um tipo raiz, e SHALL devolver o erro como os demais, sem interromper a execução com exceção.

#### Scenario: Ciclo que passa pela raiz
- **WHEN** `Finding` declara `is_a: CodeFinding` e `CodeFinding` declara `is_a: Finding`
- **THEN** o validador acusa o ciclo e lista os tipos envolvidos

#### Scenario: Ciclo entre tipos filhos
- **WHEN** `Compute` declara `is_a: VirtualMachine` e `VirtualMachine` declara `is_a: Compute`
- **THEN** o validador acusa o ciclo e lista os tipos envolvidos

### Requirement: Declarações obrigatórias e coerentes
O validador SHALL recusar raiz sem `storage` ou sem `key`, raiz de fatos sem `index`, relação sem `from` ou sem `to`, mixin com `storage` e tipo não raiz que redeclara `storage`, `key` ou `index`.

#### Scenario: Raiz sem armazenamento
- **WHEN** um tipo sem `is_a` não declara `storage`
- **THEN** o validador acusa a falta e o tipo

#### Scenario: Tipo de fatos sem índice
- **WHEN** uma raiz declara `storage: facts` e não declara `index`
- **THEN** o validador acusa a falta do índice

#### Scenario: Subtipo redeclara armazenamento
- **WHEN** um tipo com `is_a` declara `storage`
- **THEN** o validador acusa que o armazenamento vem da raiz

### Requirement: Nomes únicos
O validador SHALL recusar dois tipos, duas relações ou dois enums com o mesmo nome, inclusive quando a repetição é uma chave duplicada no YAML, e SHALL recusar um nome usado ao mesmo tempo por um tipo e por um enum.

#### Scenario: Relação duplicada
- **WHEN** `relationships` tem duas entradas com `name: ACCESSES`
- **THEN** o validador acusa a duplicata

#### Scenario: Tipo declarado duas vezes
- **WHEN** a chave `Image` aparece duas vezes em `types`
- **THEN** o validador acusa a chave duplicada em vez de ficar com a última

### Requirement: Mensagens com lugar e motivo
Cada erro SHALL dizer o elemento (tipo, relação, enum ou regra), a palavra envolvida e o motivo, em inglês. O validador SHALL devolver todos os erros encontrados numa execução, não só o primeiro, e SHALL sair com código diferente de zero quando houver algum.

#### Scenario: Vários erros de uma vez
- **WHEN** o arquivo tem um pai inexistente e um armazenamento inválido em tipos diferentes
- **THEN** a saída lista os dois erros, cada um com o tipo em que está

#### Scenario: Arquivo sem erro
- **WHEN** o arquivo da ontologia do projeto é validado
- **THEN** o validador não acusa nada e sai com código zero

### Requirement: Edição automática continua válida
Uma relação acrescentada à ontologia pela aprovação de uma proposta SHALL ser escrita na linguagem nova, e o arquivo editado SHALL passar pelo validador antes de a aprovação ser concluída. Se não passar, a aprovação SHALL ser recusada e o arquivo SHALL voltar ao estado anterior.

#### Scenario: Aprovação de relação nova
- **WHEN** uma proposta de relação nova é aprovada
- **THEN** o arquivo ganha a relação com `name`, `from`, `to`, `description` e `proposal`, a versão da ontologia sobe e o validador não acusa erro

#### Scenario: Edição que quebraria o arquivo
- **WHEN** a relação aprovada cita um tipo que não existe na ontologia
- **THEN** a aprovação é recusada e o arquivo fica igual ao de antes
