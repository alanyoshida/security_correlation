# proposal-review Specification

## Purpose

Leva para o portal a revisão das propostas autodescobertas: ver a evidência e o diff, testar, aprovar e rejeitar, com a aprovação gravando direto e já valendo.

## Requirements

### Requirement: Lista de propostas
O portal SHALL listar as propostas pendentes em ordem de impacto, com espécie, fonte, tipos envolvidos, taxa ou suporte e estado de teste, e permitir filtrar por espécie, fonte e estado. As aprovadas, as rejeitadas e as inválidas MUST poder ser consultadas.

#### Scenario: Ordem de impacto
- **WHEN** a pessoa abre a lista de propostas pendentes
- **THEN** a primeira é a de maior número de achados abertos que ganham BU

### Requirement: Detalhe da proposta
O detalhe SHALL mostrar o diff da ontologia e do adaptador, a evidência (taxa, normalização, amostras, contraexemplos, cardinalidade), o impacto estimado, as dependências, os julgamentos e os últimos resultados de teste.

#### Scenario: Proposta inválida
- **WHEN** a pessoa abre uma proposta inválida
- **THEN** o detalhe mostra o erro do validador, e as ações de testar e aprovar ficam desligadas

#### Scenario: Proposta com dependência
- **WHEN** uma proposta de relação depende de um mapeamento pendente
- **THEN** o detalhe mostra o mapeamento como pendência, com link para ele, e a aprovação fica desligada até ele ser aprovado

### Requirement: Teste da proposta pelo portal
Quem tem o papel testador SHALL poder pôr uma proposta em teste e descartar o teste. Uma proposta em teste MUST ficar disponível para escolha na visualização do grafo e nos testes de ontologia.

#### Scenario: Pôr em teste
- **WHEN** o testador põe uma proposta em teste
- **THEN** a proposta aparece como "em teste", e ela pode ser escolhida na travessia e na execução de casos

### Requirement: Aprovação pelo portal
Quem tem o papel aprovador SHALL poder aprovar uma proposta pelo portal. Para relação nova, MUST informar o nome final. A aprovação grava direto, faz o commit automático em nome de quem aprovou e reprocessa a fonte afetada, quando houver, e o portal mostra o commit e o resultado do reprocessamento.

#### Scenario: Aprovar mapeamento
- **WHEN** o aprovador aprova uma proposta de mapeamento com todos os casos passando
- **THEN** o portal mostra o commit gerado, a proposta passa para aprovada e a investigação sem proposta já enxerga a mudança

#### Scenario: Relação nova sem nome
- **WHEN** o aprovador tenta aprovar uma relação nova sem informar o nome final
- **THEN** o portal não envia a aprovação e pede o nome

### Requirement: Bloqueio por caso falhando
O portal SHALL exigir, antes de aprovar, que todos os casos de teste tenham rodado com a proposta na versão vigente da ontologia. Se algum caso falhou, a aprovação MUST ser recusada, a não ser que o aprovador escreva uma justificativa, que fica guardada na proposta e no registro de auditoria.

#### Scenario: Casos não rodados
- **WHEN** o aprovador tenta aprovar uma proposta sem resultado de casos para a versão vigente
- **THEN** o portal pede que os casos sejam rodados antes

#### Scenario: Caso falhando sem justificativa
- **WHEN** um caso falhou com a proposta e o aprovador tenta aprovar sem justificativa
- **THEN** a aprovação é recusada e nada é alterado

#### Scenario: Caso falhando com justificativa
- **WHEN** um caso falhou com a proposta e o aprovador aprova com uma justificativa
- **THEN** a aprovação é feita, e a justificativa aparece na proposta, no commit e no registro de auditoria

### Requirement: Rejeição pelo portal
Quem tem o papel aprovador SHALL poder rejeitar uma proposta com um motivo obrigatório. A rejeição descarta os dados em teste e faz o commit automático.

#### Scenario: Rejeitar
- **WHEN** o aprovador rejeita uma proposta em teste com um motivo
- **THEN** a proposta passa para rejeitada, os dados em teste somem e o portal mostra o commit gerado
