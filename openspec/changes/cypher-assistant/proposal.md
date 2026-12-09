# Proposal: assistente de Cypher em linguagem natural (R28)

## Why

A tela Cypher do portal é a forma mais livre de consultar o grafo, mas só serve a quem sabe Cypher e conhece os nomes da ontologia: os rótulos, as relações, a vigência das arestas (`since`, `until`) e o que fica no Neo4j e o que fica no Elasticsearch. Quem investiga e não sabe Cypher fica preso aos padrões prontos. O projeto já tem o guia da ontologia para agentes (R19) e o caminho de leitura protegido do Cypher, então um assistente que traduz a pergunta em consulta custa pouco e abre a tela para mais gente.

## What Changes

- **Um assistente na tela Cypher.** Acima do editor, a pessoa escreve a pergunta em português ("quais workloads rodam no cluster de pagamentos?") e pede uma consulta. O assistente devolve:
  - a consulta Cypher;
  - uma explicação curta, em português, do que ela faz e das suposições que fez (por exemplo, "só as relações em vigor agora");
  - os tipos e as relações da ontologia que a consulta usa.

  A consulta vai para o editor. **Nada roda sozinho**: a pessoa lê, pode editar e só então clica em Executar.
- **A consulta gerada roda pelo mesmo caminho de hoje.** O assistente não tem acesso ao Neo4j. Executar a consulta usa o endpoint de Cypher que já existe:
  - sessão de leitura;
  - a triagem de comandos proibidos;
  - o limite de 10 s e de 1.000 linhas;
  - o total "N de M" quando corta;
  - o registro na auditoria.
- **O contexto do modelo é a ontologia, não os dados.** O modelo recebe o guia da ontologia vigente (tipos, relações, atributos, onde cada coisa fica) e a pergunta. Não recebe linhas do grafo, resultados de consultas nem fatos do Elasticsearch.
- **Conferência antes de entregar.** O servidor confere a consulta gerada com as mesmas regras do agente de investigação: a triagem de comandos proibidos e os rótulos e relações contra a ontologia, com a sugestão do nome mais próximo. Uma consulta que não passa volta ao modelo para correção, num número pequeno de tentativas; se ainda falhar, a tela mostra os problemas.
- **Perguntas que o Cypher não responde.** Quando a pergunta é sobre fatos que ficam no Elasticsearch (achados, incidentes, riscos, fluxos, acessos observados), o assistente diz que isso não está no grafo, em qual índice está, e indica a tela Investigar, em vez de inventar uma consulta.
- **Refinar.** A pessoa pode pedir de novo com a consulta atual e a mensagem de erro do Neo4j, se houve. As linhas do resultado nunca vão ao modelo.
- **Papel e registro.** O assistente exige o papel testador, o mesmo da tela Cypher. Cada pedido fica na auditoria com a pessoa, a pergunta, a consulta entregue e o modelo. Sem `ANTHROPIC_API_KEY`, o assistente fica desligado e a tela diz por quê; o editor continua funcionando.
- **Testes sem e com a API.** Os testes de sempre rodam com respostas gravadas da API, sem chave e sem rede. Um teste ao vivo, com perguntas de referência sobre os dados sintéticos, só roda com a chave e as bases de pé; sem elas, se pula.
- **Fora do escopo:**
  - rodar a consulta automaticamente, ou o modelo ver o resultado e corrigir sozinho;
  - consultas ao Elasticsearch (a tela Investigar já faz isso);
  - usar uma edição da ontologia em teste como contexto: o assistente usa sempre a vigente;
  - conversa com várias mensagens: cada pedido é uma pergunta e, no máximo, a consulta anterior.

## Capabilities

### New Capabilities
- `cypher-assistant`: gerar uma consulta Cypher a partir de uma pergunta em linguagem natural, tendo a ontologia como contexto. Cobre o pedido, a conferência da consulta, a entrega para revisão, as perguntas fora do grafo, o papel, a auditoria, o estado desligado e os testes com respostas gravadas e ao vivo.

### Modified Capabilities
- `portal-access`: o registro de auditoria passa a incluir os pedidos ao assistente de Cypher.

## Impact

- **API:** endpoint novo `POST /api/cypher/assist` (papel testador), no roteador do grafo ou num módulo próprio em `portal/api/`. Reusa `context/ontology_guide.py` (o guia e `closest`), `context/readonly_cypher.py` (`screen_query`, `check_names`) e o laço de `portal/api/agent.py`. Não muda `POST /api/cypher`.
- **Tela:** `portal/web/src/screens/CypherScreen.tsx` ganha o campo da pergunta, o botão, a explicação e os avisos.
- **Testes:** respostas gravadas em `tests/data/cypher_assistant/`, testes da API com o cliente falso, e um teste ao vivo que se pula sem chave.
- **Dados que saem da máquina:** a pergunta e o guia da ontologia vão para a API da Anthropic. A pergunta pode conter um identificador (um IP, o nome de um recurso). Como nos outros agentes, isso vale só para os dados sintéticos até o aval da segurança.
- **Custo:** uma chamada curta por pedido, com o guia em cache de prompt.
