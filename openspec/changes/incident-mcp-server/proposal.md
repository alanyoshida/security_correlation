# Proposal

## Why

O objetivo do projeto é que um agente de resposta a incidentes investigue um alerta pelo grafo de contexto. Hoje só o agente de teste do portal usa as ferramentas de investigação, e só dentro do portal.

Um servidor MCP expõe as mesmas ferramentas a qualquer cliente MCP: Claude Code, Claude Desktop e outros agentes. Isso não depende de acesso à cloud: funciona sobre os dados sintéticos agora e vale igual quando os dados reais chegarem.

## What Changes

- **Servidor MCP de investigação.** Expõe quatro ferramentas, todas somente leitura:
  - `resolve_observable`, `traverse` e `search_facts`, as mesmas do agente do portal;
  - `list_patterns`, que diz quais padrões de investigação existem e o que cada um percorre.
- **Dois jeitos de acessar, com as mesmas ferramentas e a mesma auditoria:**
  - **Local, por stdio**, para o Claude Code ou o Claude Desktop na máquina. Quem usa é o usuário do sistema.
  - **Remoto, por HTTP** (Streamable HTTP), só em `127.0.0.1` no spike. Exige o token do Keycloak com o papel testador ou acima.
- **Proposta fixada pelo servidor.** Quem sobe o servidor pode fixar uma proposta em teste (inclusive de edição) para comparar respostas. A proposta nunca é argumento de ferramenta: o cliente não escolhe o que enxerga.
- **Limites e auditoria.** Cada resposta tem tamanho máximo, e cada consulta tem limite de tempo. Toda chamada de ferramenta, toda recusa e a abertura de cada sessão vão para o índice `portal-audit`.
- **Camada de ferramentas única.** A classe das ferramentas do agente do portal sai de `portal/api/agent.py` para um módulo do projeto. O portal e o servidor MCP passam a usar o mesmo código.
- **Verificação com um cliente real.** O Claude Code, configurado com o servidor por stdio, investiga o cenário do IP de ponta a ponta. Os testes também usam o cliente do SDK do MCP nos dois transportes.

Fora do escopo:

- Ferramentas que escrevem: pôr em teste, aprovar, salvar caso. Elas continuam só no portal.
- Implantação fora da máquina local, TLS e SSO real.
- Integração com o Google SecOps, que receberia o alerta e chamaria o agente.

## Capabilities

### New Capabilities

- `incident-mcp`: o servidor MCP de investigação. Cobre as ferramentas e o que devolvem, a proposta fixada pelo servidor, os limites, os dois transportes com o acesso de cada um, e a auditoria das chamadas.

### Modified Capabilities

Nenhuma. O agente do portal passa a usar a camada de ferramentas compartilhada sem mudar de comportamento.

## Impact

- **Código novo:**
  - `incident/`, o pacote do servidor: `python -m incident` para stdio e `python -m incident --http` para HTTP;
  - `context/toolbox.py`, com as ferramentas que o portal e o servidor usam.
- **Código alterado:** `portal/api/agent.py` passa a importar a camada de ferramentas.
- **Dependência nova:** o SDK oficial do MCP para Python (`mcp`).
- **Configuração:**
  - `.mcp.json` de exemplo, para o Claude Code usar o servidor por stdio;
  - a configuração `incident-mcp` em `.claude/launch.json`, para o modo HTTP.
- **Dados enviados para fora:** o servidor não chama nenhum LLM, mas o cliente MCP envia o resultado das ferramentas ao seu próprio modelo. Como no agente do portal, isso vale para os dados sintéticos do spike. Com dados reais, exige o aval de segurança antes de ser ligado.
