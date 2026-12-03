# Proposal

## Why

O agente de investigação e o especialista em consultas só usam a ontologia se o modelo resolver chamar `describe_ontology`. Nas verificações com o modelo real, às vezes ele foi direto ao Cypher. E, mesmo quando chama, a ferramenta não diz o bastante para decidir **onde** e **como** consultar:
- em qual índice fica cada tipo de fato, e que o fato se liga ao grafo por `context.target.id`;
- os atributos e a vigência das arestas;
- as convenções do Cypher;
- as descrições inteiras;
- quais padrões já respondem a quais perguntas.

E nada confere a consulta contra a ontologia: uma relação com nome errado roda e volta vazia, e o agente pode concluir que "não há dados" quando o problema é o nome. Nesta mesma sessão, uma agregação falhou porque o campo era texto, e o agente só descobriu tentando.

As declarações (a ontologia, os padrões, os potes de ouro) são a fonte da verdade sobre o que existe e onde. O agente deve partir delas. É o item R19 do roadmap.

## What Changes

- **Um guia da ontologia, gerado das declarações** (`context/ontology_guide.py`):
  - as duas bases e o que mora em cada uma;
  - os tipos, com a descrição inteira, a chave e os atributos;
  - cada relação com a forma de consultar: no grafo, o padrão Cypher com os rótulos e os atributos da aresta; nos fatos, o índice e o campo de ligação;
  - os campos de cada índice de fatos;
  - a vigência (`since`/`until`);
  - os padrões, com a pergunta de cada salto;
  - os potes de ouro declarados.

  O guia é gerado da pasta da ontologia em uso: a vigente, ou a de uma edição em teste.
- **O guia sempre no contexto:** ele entra no prompt de sistema do agente de investigação e do especialista em consultas, na parte cacheada, em vez de depender de uma chamada de ferramenta.
- **Plano antes de consultar:** o agente de investigação declara, com a ferramenta `declare_plan`, os tipos e as relações da pergunta, a base de cada um e o caminho (um padrão, a travessia, o Cypher, a busca nos fatos ou uma delegação). O plano é conferido contra a ontologia: um tipo ou uma relação que não existe é recusado, com a sugestão do nome mais próximo. `run_cypher` e `search_facts_query` só rodam depois de um plano aceito na mensagem. O plano aparece na resposta.
- **Consultas conferidas contra a ontologia antes de rodar:**
  - no Cypher, os rótulos e os tipos de relação precisam existir na ontologia;
  - na busca, os campos precisam existir no mapeamento do índice, e as agregações só aceitam campos agregáveis (palavra-chave, número, data).

  Um nome errado volta como erro, com a sugestão, em vez de um resultado vazio.
- **O especialista em consultas** recebe o mesmo guia e as mesmas conferências.

Fora do escopo: a triagem e o assistente de padrões, que já partem dos padrões e da validação da COGL, e o servidor MCP.

## Capabilities

### New Capabilities

Nenhuma.

### Modified Capabilities

- `investigation-agent`: o guia da ontologia no contexto, o plano conferido antes das consultas, e as consultas conferidas contra a ontologia e o mapeamento.

## Impact

- **Código novo:** `context/ontology_guide.py` (o guia) e as conferências de consulta em `context/readonly_cypher.py` e em `context/facts_query.py`.
- **`context/toolbox.py`:** as conferências em `run_cypher` e em `search_facts_query`.
- **`portal/api/investigate.py`:** o guia no prompt, a ferramenta `declare_plan` e a exigência do plano.
- **Web:** o plano na resposta ("Como o agente respondeu").
- **Testes:**
  - do guia (tipos, relações, índices, padrões, edição em teste);
  - das conferências, com os nomes errados e as sugestões;
  - do plano obrigatório, com o cliente falso.
- **Verificação manual com o modelo real.**
- **Custo:** o guia aumenta o prompt de sistema em alguns KB, mas fica na parte cacheada.
