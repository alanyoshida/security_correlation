# internet-exposure Specification

## Purpose
Representa no grafo por onde um recurso fica alcançável da internet: a porta de entrada, a regra que abre a exposição e o período em que ela valeu. É o ponto de partida dos caminhos de ataque.

## Requirements

### Requirement: Origem externa única
A ontologia SHALL ter o tipo `Internet`, e o grafo SHALL ter um único nó desse tipo, com o ID `internet`. Toda exposição MUST partir desse nó.

#### Scenario: Um só nó de internet
- **WHEN** a carga termina sobre os dados sintéticos
- **THEN** existe exatamente um nó `Internet`, com o ID `internet`

### Requirement: Exposição como aresta rastreável
A exposição SHALL ser a relação `EXPOSES`, de `Internet` para um `EntryPoint`, um `Compute` ou um `DataStore`. A aresta MUST ter:

- a porta (ou a faixa de portas);
- o protocolo;
- a regra que abre a exposição (o ID da regra de security group, da regra de firewall ou da configuração de acesso público);
- a fonte;
- `since`, e `until` quando a exposição acabou.

Uma exposição que acabou MUST NOT valer numa travessia num horário posterior.

#### Scenario: Load balancer exposto
- **WHEN** a pessoa vê a vizinhança do load balancer do `api-checkout`
- **THEN** há uma aresta `EXPOSES` vinda de `internet`, com porta 443, protocolo `tcp`, a regra que abre a exposição e a fonte

#### Scenario: Exposição encerrada
- **WHEN** a travessia roda num horário depois do `until` de uma exposição
- **THEN** essa exposição não aparece

### Requirement: Porta de entrada e roteamento
A ontologia SHALL ter o tipo `EntryPoint` (load balancer, ingress, API gateway, IP público), com o atributo `kind`, e a relação `ROUTES_TO`, de `EntryPoint` para `Compute`, com `since/until`.

#### Scenario: Do load balancer ao workload
- **WHEN** a travessia sai de `internet` por `EXPOSES` e depois por `ROUTES_TO`
- **THEN** ela chega ao workload `api-checkout` de produção, e não ao de desenvolvimento

### Requirement: Exposição nos dados sintéticos
Os dados sintéticos SHALL ter, com a resposta esperada:

- o workload `api-checkout` de produção atrás de um load balancer exposto na porta 443;
- a VM `bastion-pagamentos` com IP público exposto na porta 22;
- o bucket que o CSPM aponta como sem bloqueio de acesso público, exposto direto.

Também SHALL haver uma exposição encerrada antes do horário do alerta, como armadilha para o filtro de tempo.

#### Scenario: Resposta esperada
- **WHEN** a carga dos dados sintéticos termina
- **THEN** as exposições esperadas estão no grafo e a encerrada tem `until` antes do horário do alerta

#### Scenario: Exposição vinda das fontes
- **WHEN** a carga dos dados sintéticos termina
- **THEN** toda aresta `EXPOSES` e `ROUTES_TO` tem a fonte de um dos adaptadores de exposição e a regra que a criou

### Requirement: Exposição sintética carregada pelos adaptadores
A exposição dos dados sintéticos MUST chegar ao grafo pela carga dos documentos brutos das fontes de exposição, pelos adaptadores, e MUST NOT ser escrita direto no grafo pelo gerador. Os documentos de `cloud_exposure` SHALL ser derivados do histórico de configuração dos security groups. Os caminhos de ataque do cenário e as prioridades MUST continuar os mesmos.

#### Scenario: Exposição com fonte e regra
- **WHEN** a carga completa roda sobre os dados sintéticos
- **THEN** toda aresta `EXPOSES` e `ROUTES_TO` tem como fonte `cloud_exposure`, `cspm_exposure` ou `kubernetes_exposure`, e a regra do adaptador
- **AND** os caminhos de ataque do cenário têm as mesmas prioridades de antes

### Requirement: Exposição declarada por fonte
A exposição SHALL vir de adaptadores declarados, um por fonte, sem código por fonte:
- `cloud_exposure`: load balancers e IPs públicos com a regra de security group que abre a porta para `0.0.0.0/0` ou `::/0`;
- `cspm_exposure`: buckets e bancos com acesso público;
- `kubernetes_exposure`: `Ingress` e `Service` do tipo `LoadBalancer`, com o workload para onde mandam o tráfego.

#### Scenario: Service do tipo LoadBalancer
- **WHEN** um documento de `kubernetes_exposure` traz o `Service` do `api-checkout` de produção, do tipo `LoadBalancer`, na porta 443
- **THEN** o grafo tem `internet -EXPOSES-> EntryPoint -ROUTES_TO-> api-checkout` de produção, com a porta 443 e a fonte `kubernetes_exposure`

#### Scenario: Bucket público
- **WHEN** um documento de `cspm_exposure` aponta o `comprovantes-pagamentos` como público
- **THEN** o grafo tem `internet -EXPOSES-> comprovantes-pagamentos`, com a configuração que abre o acesso em `opened_by`

### Requirement: Porta de entrada vinda da fonte
Cada porta de entrada de uma fonte de exposição MUST virar um nó `EntryPoint`, com o `kind` da fonte, `LOCATED_IN` a conta e `ROUTES_TO` cada computação de destino. Uma exposição sem porta de entrada (IP público, bucket público) MUST ir direto de `internet` ao recurso.

#### Scenario: Load balancer na conta
- **WHEN** a carga cria o load balancer do `api-checkout` de produção
- **THEN** ele está `LOCATED_IN` a conta `pagamentos-prod`, com o `kind` `load_balancer`

#### Scenario: Destino que não está no grafo
- **WHEN** um documento de exposição cita um workload que o grafo não tem
- **THEN** a aresta não é criada, e o valor fica pendente com a fonte, o campo e o motivo

### Requirement: Exposição no ensaio com o Cartography
O ensaio da AWS simulada SHALL ter um load balancer exposto, uma instância com IP público e um security group aberto, um bucket público e, no cluster kind, um `Ingress` e um `Service` do tipo `LoadBalancer`. Um exportador SHALL ler o grafo que o Cartography gravou e escrever os documentos de `cloud_exposure` e `kubernetes_exposure`, que os mesmos adaptadores carregam.

O ensaio MUST NOT usar dados reais.

#### Scenario: Caminho de ataque no ensaio
- **WHEN** o ensaio roda o Cartography, o exportador e a carga dos adaptadores
- **THEN** o grafo do ensaio tem as exposições semeadas, e os caminhos de ataque partem delas

### Requirement: Relatório do que o Cartography traz
O relatório do ensaio MUST registrar os rótulos e as propriedades do Cartography usados para a exposição e o que ele não traz, como o fim de uma exposição que já foi fechada.

#### Scenario: Lacuna registrada
- **WHEN** o ensaio termina
- **THEN** o relatório e o mapeamento do Cartography listam os rótulos conferidos no grafo dele e as lacunas, com o que faria falta para cada uma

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
