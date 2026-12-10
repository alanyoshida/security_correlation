# security-events Specification

## Purpose
Lê os eventos de segurança (processos, conexões, logins, acessos a recursos) na fonte de eventos, sem copiá-los para as bases, e os entrega aos agentes de investigação e de triagem a partir de entidades já encontradas e de uma janela de tempo.

## Requirements

### Requirement: Fonte de eventos somente leitura
O sistema SHALL consultar eventos de segurança numa fonte escolhida pela configuração: `synthetic`, que lê os eventos sintéticos do cenário no formato UDM do SecOps, ou `secops`. Cada consulta MUST ir à fonte. Os eventos MUST NOT ser copiados para o Elasticsearch nem para o grafo. Com `secops` ainda não configurado, a consulta MUST ser recusada com o motivo.

#### Scenario: Fonte sintética
- **WHEN** `EVENTS_SOURCE` é `synthetic` e o cenário foi gerado
- **THEN** a consulta lê os eventos de `data/synthetic/events.json`, e nenhum índice nem nó novo aparece

#### Scenario: SecOps não configurado
- **WHEN** `EVENTS_SOURCE` é `secops` e não há acesso configurado
- **THEN** a ferramenta devolve um erro que diz que a fonte de eventos não está configurada, sem consultar nada

### Requirement: Entidades traduzidas para os campos do evento
A consulta SHALL receber IDs de entidades da ontologia e traduzi-los para os campos do evento pelo tipo de cada entidade:
- identidade pelo ID do usuário;
- credencial pelas identidades com que ela autentica;
- endereço pelo IP;
- recurso pelo ID do recurso, nunca pelo nome.

Um evento entra no resultado quando a entidade aparece como quem agiu (`principal`) ou como alvo (`target`). Um tipo sem tradução MUST ser recusado com o nome do tipo.

#### Scenario: Recurso como quem agiu
- **WHEN** a consulta pede os eventos do `api-checkout` de produção
- **THEN** voltam os eventos de host em que o `api-checkout` é o `principal`

#### Scenario: Mesmo nome em outro ambiente
- **WHEN** a consulta pede os eventos do `api-checkout` de produção, e o de desenvolvimento, com o mesmo nome, tem eventos na mesma janela
- **THEN** os eventos do de desenvolvimento não voltam

#### Scenario: Tipo sem tradução
- **WHEN** a consulta pede os eventos de uma unidade de negócio
- **THEN** a ferramenta recusa e diz que `BusinessUnit` não tem campos de evento

### Requirement: Ferramenta de busca de eventos
A ferramenta `search_events` SHALL receber as entidades, o início e o fim da janela, os tipos de evento (opcionais) e o limite. A janela MUST ter no máximo 7 dias, e o limite MUST ir de 1 a 50. O resultado SHALL vir em ordem de horário, com o total encontrado, a quantidade devolvida e a omitida. Uma entidade que a sessão ainda não viu MUST ser recusada, como no grafo do resultado.

#### Scenario: Eventos na janela do alerta
- **WHEN** o agente busca os eventos do `api-checkout` entre 02:00 e 04:00 do dia do alerta, com limite 2
- **THEN** voltam os 2 primeiros eventos do gabarito, com o total do gabarito e a quantidade omitida, e nenhum evento de fora da janela nem de outro recurso

#### Scenario: Janela longa demais
- **WHEN** a janela pedida tem 10 dias
- **THEN** a ferramenta recusa e diz que o máximo é 7 dias

#### Scenario: Entidade não vista
- **WHEN** o agente pede os eventos de um ID que nenhuma ferramenta devolveu na sessão
- **THEN** a ferramenta recusa o ID e não consulta a fonte

### Requirement: Eventos sintéticos do cenário
O gerador sintético SHALL produzir os eventos do cenário e o gabarito deles em `scenario.json`. Os eventos são:
- um processo no `api-checkout` que chama o destino de C2 antes do alerta;
- autenticações da credencial do cenário, uma de um endereço que ela nunca usou;
- armadilhas fora da janela ou de outro recurso.

Os eventos MUST ser marcados como sintéticos.

#### Scenario: Gabarito dos eventos
- **WHEN** o cenário é gerado
- **THEN** `scenario.json` traz os IDs dos eventos esperados na janela do alerta, por entidade, e os das armadilhas
