## 1. Eventos sintéticos

- [x] 1.1 Gerador: `security_events` com os eventos UDM do cenário (D1, D6), gravados em `data/synthetic/events.json`.
- [x] 1.2 Gerador: gabarito `events` em `scenario.json`, com os IDs por entidade e janela e os das armadilhas.
- [x] 1.3 Testes do gerador: formato UDM, IDs únicos e `synthetic: true` em todos os eventos.

## 2. Fonte e tradução

- [x] 2.1 `context/events.py`: `source()` pelos modos `synthetic` e `secops`, com o erro `EventsUnavailable` e o motivo.
- [x] 2.2 Tradução das entidades por tipo-base (D3), com os valores lidos do grafo numa consulta só e a recusa de tipo sem tradução.
- [x] 2.3 Busca na fonte sintética: seletores em `principal` e `target`, janela, tipos, ordem de horário, limite e total.
- [x] 2.4 Testes da fonte e da tradução contra o gabarito, incluindo as armadilhas e o modo `secops` sem configuração.

## 3. Ferramenta e agentes

- [x] 3.1 `search_events` na toolbox, com esquema estrito, recusas antes da consulta, resposta resumida com `returned`, `total`, `omitted` e `source`, e os IDs em `seen` (D4).
- [x] 3.2 Agente de investigação:
  - a ferramenta entra em `TOOL_NAMES` e em `NEEDS_PLAN`;
  - o plano aceita a base `events`;
  - o guia diz como usar os eventos e a seção `activity`.
- [x] 3.3 Triagem: a ferramenta entra em `TRIAGE_SPECS`, com as instruções da janela do alerta e da seção `activity`, e os eventos citados na evidência.
- [x] 3.4 Testes da ferramenta (janela longa, ID não visto, tipo desconhecido, total) e dos agentes com o modelo simulado: o plano com `events`, a resposta citando eventos e a triagem do IP citando o processo.

## 4. Documentação e verificação

- [x] 4.1 `docs/roteiro-investigacao.md`, com a pergunta "o que aconteceu" e a fonte sintética; `docs/portal.md`; e o roadmap, com o R9 em andamento (fase 1 de 2) e o nome da change.
- [x] 4.2 Rodar `openspec validate secops-events --strict` e a suíte completa do projeto.

## Workflow follow-up

- Arquivar a change, sincronizar as specs e abrir o PR, quando pedido.
- Fase 2, depois do aval da segurança: a consulta real ao SecOps, a ferramenta no MCP e o mapa de cobertura.
