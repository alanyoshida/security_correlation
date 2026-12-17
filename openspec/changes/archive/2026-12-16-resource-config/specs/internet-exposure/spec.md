## MODIFIED Requirements

### Requirement: Exposição sintética carregada pelos adaptadores
A exposição dos dados sintéticos MUST chegar ao grafo pela carga dos documentos brutos das fontes de exposição, pelos adaptadores, e MUST NOT ser escrita direto no grafo pelo gerador. Os documentos de `cloud_exposure` SHALL ser derivados do histórico de configuração dos security groups. Os caminhos de ataque do cenário e as prioridades MUST continuar os mesmos.

#### Scenario: Exposição com fonte e regra
- **WHEN** a carga completa roda sobre os dados sintéticos
- **THEN** toda aresta `EXPOSES` e `ROUTES_TO` tem como fonte `cloud_exposure`, `cspm_exposure` ou `kubernetes_exposure`, e a regra do adaptador
- **AND** os caminhos de ataque do cenário têm as mesmas prioridades de antes

## ADDED Requirements

### Requirement: Fim da exposição pelo histórico de configuração
O projeto SHALL derivar do histórico de configuração os períodos em que uma regra de security group deixou um recurso aberto para a internet. Cada período SHALL virar um documento da fonte `cloud_exposure`: o início é o primeiro item com a regra aberta e o recurso ligado; o fim é o primeiro item seguinte sem a regra ou sem o recurso. Um período ainda aberto SHALL ficar sem fim. Os documentos SHALL ser carregados pelo adaptador `cloud_exposure` sem mudança nele.

#### Scenario: Regra fechada
- **WHEN** o histórico mostra a regra 443 do security group do load balancer de desenvolvimento aberta e depois removida em 2026-11-15
- **THEN** a aresta `EXPOSES` até esse load balancer tem `until` em 2026-11-15, no instante do item que removeu a regra

#### Scenario: Regra aberta, fechada e aberta de novo
- **WHEN** o histórico mostra uma regra aberta, fechada e aberta de novo para o mesmo recurso
- **THEN** a carga tem duas arestas `EXPOSES` até o recurso: uma com `until` e outra em vigor

#### Scenario: Regra só com rede interna
- **WHEN** o histórico mostra uma regra aberta só para um bloco privado
- **THEN** nenhum documento de exposição é gerado para ela
