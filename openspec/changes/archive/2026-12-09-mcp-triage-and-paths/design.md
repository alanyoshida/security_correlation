# Design: caminhos de ataque e sugestões no servidor MCP

## Contexto

- **O servidor** (`incident/server.py`) lista `TOOL_SPECS` e executa cada chamada com `Toolbox.run`, numa thread. A chamada tem limite de tempo, a resposta é cortada por `fit` e cada uma gera um registro `mcp_tool` na auditoria.
- **`MCP_TOOLS`** é `TOOL_NAMES`, as quatro ferramentas de investigação.
- **`attack_paths`** já existe em `TRIAGE_SPECS`. Ela exige de 1 a 50 IDs de entidade e devolve até 10 caminhos compactos, com o total.
- **As sugestões** (`context/crown_jewel_suggestions.suggest`) leem o grafo e o Elasticsearch, recebem `at` e `limit`, e devolvem o total e os candidatos com os sinais.

## Decisões

**D1. O servidor lista `MCP_TOOLS`, e não mais `TOOL_SPECS`.** `MCP_TOOLS` são as quatro ferramentas de investigação, mais `attack_paths` e `crown_jewel_suggestions`. As especificações das duas ficam junto das do assistente de triagem (`TRIAGE_SPECS`).

Os agentes do portal escolhem as ferramentas pelo nome (`tools_for`, `AGENT_TOOLS`, a lista do agente de investigação), então nenhum deles muda de lista. O `crown_jewel` novo de `attack_paths` é opcional, e o assistente de triagem continua passando só as entidades e o instante.

**D2. `entity_ids` aceita `null`; `crown_jewel` é opcional.** Com uma lista, o comportamento é o de hoje (de 1 a 50 IDs, só os caminhos que passam por eles). Com `null`, são os caminhos de maior prioridade no instante. O argumento novo `crown_jewel` (o ID da declaração, ou `null`) filtra pelo pote de ouro, como o filtro da tela.

`entity_ids` e `at` continuam obrigatórios no esquema, com `null` permitido. `crown_jewel` fica opcional, para não mudar as chamadas do assistente de triagem. Um campo desconhecido continua recusado, e um pote de ouro que não existe vira erro com a lista dos declarados.

**D3. `crown_jewel_suggestions(at, limit)`:**
- **Limite:** `limit` vai de 1 a 20 e, quando vem `null`, vale 10.
- **Resposta:** `{total, shown, candidates}`. Cada candidato traz o ID, o nome, o tipo, o escopo e os sinais com a evidência.
- **Sem o rascunho:** a resposta não leva o YAML da declaração, que existe para o editor do portal.
- **Proposta:** com o servidor iniciado numa proposta, as sugestões usam o grafo e a ontologia dessa proposta. Um pote de ouro declarado numa proposta de edição tira o recurso da lista. Para isso, `suggest` passa a aceitar o mesmo filtro de dados em teste dos caminhos, como descrito em D4.

**D4. A proposta vale para as sugestões.** Hoje `suggest` lê só as arestas em vigor fora de teste (`r.load_state IS NULL`). Com uma proposta, ela passa a contar também as arestas e os fatos em teste dessa proposta, com a mesma regra de `context/tools.py`, que os caminhos já usam. Uma proposta de edição traz o próprio `crown_jewels.yaml`. Os recursos declarados nele saem da lista, como os caminhos já leem os potes da pasta em uso (`jewels_in_use`).

**D5. As instruções do servidor citam a triagem.** O texto de `INSTRUCTIONS` ganha uma frase: para triar um observável, escolha o padrão `TRIAGEM-*` do tipo dele em `list_patterns` e percorra-o com `traverse`. Também ganha as duas ferramentas novas.

## Riscos

- **Tamanho da resposta:** 10 caminhos compactos cabem no limite de 200 KB de `fit`. O teste confere o corte com o total.
- **Contrato do MCP:** um cliente que esperava exatamente quatro ferramentas passa a ver seis. A spec é atualizada, e a versão do servidor sobe para 0.2.0.

## Alternativas descartadas

- **Expor o assistente de triagem:** o servidor passaria a chamar um modelo, contra a regra do servidor MCP.
- **Ferramenta separada para "os caminhos principais":** duplicaria a mesma consulta. O `null` em `entity_ids` resolve.
