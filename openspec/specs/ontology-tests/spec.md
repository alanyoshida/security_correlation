# ontology-tests Specification

## Purpose

Permite verificar se uma ontologia ou uma proposta leva aos dados certos, rodando investigações reais com e sem a proposta e julgando o resultado por gabarito, por uma pessoa e por um agente com LLM.

## Requirements

### Requirement: Caso de teste criado a partir de uma investigação
Depois de rodar e conferir uma investigação, quem tem o papel testador SHALL poder salvá-la como caso de teste. O caso guarda o padrão, o observável, o horário, a rede ou o escopo, os IDs esperados por salto e os fatos esperados, e MUST ser gravado em YAML no git com commit automático em nome de quem criou.

#### Scenario: Salvar o cenário do IP
- **WHEN** a pessoa roda o padrão T1071 para o cenário do IP e salva como caso
- **THEN** existe um arquivo novo em `cases/` com os IDs de cada salto e dos fatos, e um commit com ela como autora

#### Scenario: Ajustar o esperado antes de salvar
- **WHEN** a pessoa retira um nó do resultado antes de salvar, porque ele não deveria aparecer
- **THEN** o caso guarda o esperado sem esse nó

### Requirement: Execução de caso com e sem proposta
O portal SHALL rodar um caso contra a ontologia vigente e, se uma proposta em teste for escolhida, também com essa proposta. Um caso passa quando todos os IDs esperados aparecem. IDs a mais não reprovam o caso, mas MUST ser listados.

#### Scenario: Proposta que quebra um caso
- **WHEN** um caso passa sem a proposta e um ID esperado some com a proposta
- **THEN** o caso aparece como "falhou com a proposta", com o salto e o ID que sumiram

#### Scenario: Proposta que acrescenta
- **WHEN** a proposta faz aparecer nós que o caso não esperava
- **THEN** o caso passa e os nós novos aparecem listados como "a mais com a proposta"

### Requirement: Comparação lado a lado
Para uma investigação rodada com e sem proposta, o portal SHALL mostrar lado a lado, por salto, os nós sem a proposta, os nós com a proposta e a diferença, e também os fatos encontrados e o número de consultas de cada execução.

#### Scenario: Relação redescoberta
- **WHEN** a pessoa compara o cenário do IP com e sem a proposta que recria `USES_IDENTITY`
- **THEN** os saltos de identidade e alcance aparecem vazios sem a proposta e preenchidos com ela, com a diferença destacada

### Requirement: Julgamento humano
Quem tem o papel testador SHALL poder registrar, numa comparação, o julgamento "faz sentido" ou "não faz sentido" com um comentário. O julgamento MUST ficar guardado na proposta, com quem julgou e a versão da ontologia.

#### Scenario: Julgamento aparece na revisão
- **WHEN** um testador marca "não faz sentido" com um comentário
- **THEN** a proposta mostra o julgamento, o comentário, quem julgou e quando

### Requirement: Teste com agente de LLM
Quem tem o papel testador SHALL poder rodar o agente sobre um caso. O agente recebe a pergunta do caso e só pode usar as ferramentas de investigação, com e sem a proposta. O portal MUST mostrar os dois planos lado a lado, com as chamadas de ferramenta de cada um.

#### Scenario: Agente com e sem proposta
- **WHEN** a pessoa roda o agente para o cenário do IP com a proposta que recria `USES_IDENTITY`
- **THEN** o portal mostra as duas respostas e as chamadas de ferramenta, e só a execução com a proposta cita a identidade e o alcance

#### Scenario: Agente sem chave configurada
- **WHEN** a chave da API não está configurada
- **THEN** a opção de rodar o agente aparece desligada, com o motivo, e os outros testes continuam disponíveis

#### Scenario: Agente não escreve
- **WHEN** o agente roda
- **THEN** ele não tem acesso a nenhuma ferramenta que altere o grafo, os índices, as propostas ou os casos

### Requirement: Resultados de teste guardados
Toda execução de caso e de agente SHALL ser guardada com o caso, a proposta, a versão da ontologia, quem rodou, o horário e o resultado, para ser vista depois na revisão da proposta.

#### Scenario: Revisão mostra o último resultado
- **WHEN** a pessoa abre uma proposta que já foi testada
- **THEN** ela vê o último resultado de cada caso para aquela proposta e aquela versão da ontologia
