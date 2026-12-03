# crown-jewels Specification

## Purpose
Declara o que a organização mais precisa proteger (os "potes de ouro"). A declaração é feita e revisada por pessoas, nunca inferida dos dados, e entra no grafo para ser o destino dos caminhos de ataque.

## Requirements

### Requirement: Declaração versionada
Os potes de ouro SHALL ser declarados no arquivo `ontology/crown_jewels.yaml`. Cada declaração tem:

- um ID;
- um nome;
- o motivo;
- o impacto: confidencialidade, integridade ou disponibilidade, cada um alto, médio ou baixo;
- o dono;
- os recursos designados, pelo ID ou pelo par nome e escopo.

O arquivo SHALL seguir uma gramática registrada pelo projeto. Um arquivo fora da gramática MUST NOT ser carregado.

#### Scenario: Declaração válida
- **WHEN** o arquivo declara "Dados de cartão" com impacto de confidencialidade alto, designando `db-pagamentos` e `comprovantes-pagamentos` em `pagamentos-prod`
- **THEN** a validação passa

#### Scenario: Declaração sem motivo
- **WHEN** uma declaração não tem o campo de motivo
- **THEN** a validação aponta o campo que falta e a carga não usa o arquivo

### Requirement: Declaração entra no grafo
A carga SHALL criar:

- um nó `CrownJewel` para cada declaração;
- uma aresta `DESIGNATES` para cada recurso designado, com a fonte `declaration` e a versão da ontologia.

Um recurso designado que não existe no grafo MUST aparecer como defeito no resumo da carga. Isso MUST NOT impedir a carga dos outros.

#### Scenario: Alvo inexistente
- **WHEN** uma declaração designa um recurso que não existe
- **THEN** a carga cria as outras arestas e o resumo lista o alvo não encontrado

### Requirement: Mudança só por proposta
O arquivo MUST mudar só por proposta de edição, com o mesmo teste, casos e aprovação das edições da ontologia. Uma proposta em teste que muda o arquivo SHALL valer nos caminhos de ataque quando escolhida, sem mudar o que vale para os outros.

#### Scenario: Novo pote de ouro em teste
- **WHEN** um testador põe em teste uma edição que declara o bucket `logs-centralizados` como pote de ouro e abre os caminhos com essa proposta
- **THEN** aparecem caminhos até `logs-centralizados`, e sem a proposta eles não aparecem

### Requirement: Potes de ouro nos dados sintéticos
Os dados sintéticos SHALL vir com `crown_jewels.yaml` declarando "Dados de cartão" (`db-pagamentos` e `comprovantes-pagamentos`), com a resposta esperada.

#### Scenario: Carga dos sintéticos
- **WHEN** a carga termina
- **THEN** existem o nó "Dados de cartão" e duas arestas `DESIGNATES`
