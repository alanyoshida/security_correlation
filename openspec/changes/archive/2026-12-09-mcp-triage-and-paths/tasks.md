## 1. Ferramentas

- [x] 1.1 `MCP_TOOLS` com `attack_paths` e `crown_jewel_suggestions`; `entity_ids` aceita `null` (caminhos de maior prioridade) e o argumento opcional `crown_jewel`; o assistente de triagem segue recebendo a ferramenta pelo nome
- [x] 1.2 `crown_jewel_suggestions(at, limit)` na toolbox, sem rascunho, de 1 a 20 (10 quando `null`)
- [x] 1.3 Sugestões com a proposta: arestas e fatos em teste da proposta contam, e os recursos declarados pelo `crown_jewels.yaml` da pasta em uso saem da lista

## 2. Servidor

- [x] 2.1 Seis ferramentas no MCP, instruções com a triagem pelos padrões `TRIAGEM-*`, versão 0.2.0

## 3. Testes

- [x] 3.1 Toolbox: esquemas, `null` em `entity_ids`, filtro por pote, limites das sugestões e campo desconhecido recusado
- [x] 3.2 MCP: lista das seis ferramentas, caminhos do `api-checkout`, os 6 caminhos sem entidade, sugestões com corte e total, auditoria, nenhuma escrita
- [x] 3.3 Proposta: uma edição em teste com o pote `etiquetas-logistica` tira o recurso das sugestões; triagem de identidade pelo padrão

## 4. Documentação

- [x] 4.1 `docs/incident-mcp.md` e roadmap
