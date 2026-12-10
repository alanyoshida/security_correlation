# Proposta: eventos de segurança na investigação, começando por eventos sintéticos (R9, fase 1)

## Why

A triagem e o agente de investigação respondem "quem é e o que alcança", mas não "o que aconteceu". A seção `activity` dos padrões diz o que procurar nos eventos, como "o que a credencial fez na janela do alerta" e "de quais endereços ela foi usada", mas é só texto: nenhuma ferramenta consulta eventos.

No mapa de cobertura do ATT&CK, três dados que faltam são eventos: API da cloud, autenticação e telemetria de host. A ontologia já reserva a base `events` (Google SecOps, consultada ao vivo, nunca copiada), mas nada a usa.

O acesso ao SecOps real depende do aval da segurança. Esta fase constrói a consulta inteira sobre eventos sintéticos, no formato do SecOps, para que a troca pela fonte real seja só de configuração.

## What Changes

**Base de eventos:**

- **Uma fonte de eventos somente leitura,** com dois modos:
  - `synthetic`: lê os eventos sintéticos do cenário, gravados no formato UDM do SecOps;
  - `secops`: o lugar da consulta real, que nesta fase só recusa com o motivo "fonte não configurada".

  Os eventos não são copiados para o Elasticsearch nem para o grafo: cada consulta vai à fonte, como a ontologia declara para a base `events`.
- **Eventos sintéticos do cenário** no gerador, com o gabarito em `scenario.json`:
  - telemetria de host no `api-checkout` (um processo que chama o destino de C2 pouco antes do alerta);
  - eventos de autenticação da credencial do cenário, um deles de um endereço inédito;
  - armadilhas: o mesmo recurso fora da janela, e outro recurso na janela.

**Ferramenta e agentes:**

- **Ferramenta `search_events`.** Recebe:
  - as entidades que a sessão já viu;
  - o início e o fim da janela (no máximo 7 dias);
  - os tipos de evento, opcionais;
  - o limite, até 50.

  Ela devolve os eventos em que as entidades aparecem, como quem agiu ou como alvo, em ordem de horário, com o total ("N de M"). A ferramenta traduz cada entidade para os campos do evento pelo tipo: identidade pelo usuário, endereço pelo IP na rede e recurso pelo nome do host ou do recurso. O modelo não escreve a consulta do SecOps.
- **No agente de investigação:**
  - a ferramenta entra na lista;
  - o plano passa a aceitar a base `events`;
  - os IDs dos eventos devolvidos contam como vistos na conferência da resposta.
- **Na triagem:** a ferramenta entra na lista, e as instruções mandam seguir a seção `activity` do padrão na janela do alerta. O relatório cita os eventos pelos IDs, como cita entidades e fatos.
- **Auditoria e limites:** cada chamada é auditada como as outras ferramentas, com tempo e tamanho limitados.

**Documentação:**

- `docs/roteiro-investigacao.md`, com a pergunta "o que aconteceu" no cenário;
- `docs/portal.md`;
- o roadmap, com o R9 em andamento (fase 1 de 2).

## Capabilities

### New Capabilities

- `security-events`:
  - a fonte de eventos somente leitura e seus modos;
  - a tradução de entidades para os campos do evento;
  - a ferramenta `search_events`, com janela, limite e total;
  - os eventos sintéticos do cenário.

### Modified Capabilities

- `investigation-agent`: a ferramenta de eventos entra na lista de ferramentas somente leitura, e o plano aceita a base `events`.
- `triage-assistant`: a triagem pode consultar eventos, guiada pela seção `activity` do padrão.

## Impact

- **Código:**
  - `context/events.py` (novo: a fonte, os modos e a tradução das entidades);
  - `context/toolbox.py` (a ferramenta e o esquema);
  - `portal/api/investigate.py` e o agente da triagem (listas, plano e instruções);
  - `synthetic/generate.py` (os eventos e o gabarito).
- **Dados:** `data/synthetic/events.json`, gerado e fora do git, como o resto de `data/`.
- **Configuração:** `EVENTS_SOURCE` (`synthetic` por padrão quando o arquivo existe). Nenhuma credencial do SecOps nesta fase.
- **Fora desta fase (fase 2, depois do aval):**
  - a consulta real ao SecOps;
  - a ferramenta no servidor MCP;
  - a atualização do mapa de cobertura, que só muda com uma fonte real.
- **Dados reais nunca vão ao modelo:** nesta fase só existem eventos sintéticos.
