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
