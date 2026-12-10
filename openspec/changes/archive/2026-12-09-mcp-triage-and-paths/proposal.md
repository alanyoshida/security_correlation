# Proposta: caminhos de ataque e sugestões de potes de ouro no servidor MCP (R12)

## Why

O servidor MCP de incidentes dá a um cliente externo (Claude Code, Claude Desktop ou outro agente) quatro ferramentas: padrões, resolução do observável, travessia e fatos. Com elas, o cliente responde "quem é e o que alcança", mas não responde duas perguntas que o portal já responde:

- este recurso ou esta identidade está num caminho da internet até um pote de ouro?
- que dados parecem potes de ouro e ninguém declarou?

O cálculo dos caminhos já existe como ferramenta na toolbox, usada pelo assistente de triagem do portal. As sugestões existem desde o R11. Falta expô-las pelo MCP com os mesmos limites e a mesma auditoria.

A "triagem" do roadmap já chega pelo MCP: os padrões `TRIAGEM-*` aparecem em `list_patterns` e são percorridos com `traverse`. O assistente de triagem do portal não entra: ele chama um modelo de linguagem, e o servidor MCP não chama nenhum.

## What Changes

- **Ferramenta `attack_paths` no MCP:** é a mesma da toolbox. Ela ganha a opção de lista vazia de entidades (`entity_ids: null`), que devolve os caminhos de maior prioridade no instante, e o filtro opcional por pote de ouro. Devolve no máximo 10 caminhos, com o total.
- **Ferramenta nova `crown_jewel_suggestions`:** os bancos e buckets sem pote de ouro, com os sinais e a evidência de cada um, no instante pedido. Devolve no máximo 20, com o total. Não grava nada e não cria proposta.
- **As instruções do servidor** passam a citar a triagem pelos padrões `TRIAGEM-*` e as duas ferramentas novas.
- **Proposta em teste:** com o servidor iniciado com uma proposta, as duas ferramentas a enxergam, como as outras quatro. Inclui o pote de ouro declarado numa proposta de edição.
- **Mesmas regras de sempre:** auditoria por chamada, limite de tempo, limite de tamanho, esquema que recusa campos desconhecidos e nada de proposta como argumento.
- **Documentação:** `docs/incident-mcp.md` e o `.mcp.json.example`, se precisar.

## Capabilities

### New Capabilities

Nenhuma.

### Modified Capabilities

- `incident-mcp`:
  - o servidor passa a oferecer seis ferramentas (mais `attack_paths` e `crown_jewel_suggestions`);
  - a proposta fixada vale para todas;
  - novas exigências para os caminhos, as sugestões e a triagem pelos padrões.

## Impact

- **Código:** `context/toolbox.py` (as especificações das ferramentas, a ferramenta de sugestões e `attack_paths` sem entidades), `incident/server.py` (lista e instruções) e `context/crown_jewel_suggestions.py` (uso, sem mudança de regra).
- **Testes:** `tests/test_incident_mcp.py`, `tests/test_toolbox.py` e `tests/test_incident_http.py`.
- **Assistente de triagem do portal:** usa o mesmo `attack_paths`. Para ele nada muda: continua passando as entidades do alerta.
- **Privacidade:** o cliente MCP manda os resultados ao seu próprio modelo, como já está documentado. Os caminhos e as sugestões trazem IDs e nomes do grafo, como as outras ferramentas.
