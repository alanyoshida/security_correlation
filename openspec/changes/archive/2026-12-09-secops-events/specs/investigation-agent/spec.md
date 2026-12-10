## MODIFIED Requirements

### Requirement: Ferramentas somente leitura
O agente SHALL ter só ferramentas que não escrevem: listar padrões, descrever a ontologia, resolver o observável, percorrer um padrão, buscar fatos, caminhos de ataque, Cypher e Elasticsearch só de leitura, busca de eventos, o grafo do resultado, a pergunta ao usuário e a entrega final. Nenhuma ferramenta MUST alterar o grafo, os índices, as propostas, os casos ou a ontologia. A busca de eventos MUST NOT estar no servidor MCP nesta fase.

#### Scenario: Nada muda
- **WHEN** uma sessão com várias perguntas termina
- **THEN** o grafo, os índices de fatos e as pastas de propostas, casos e ontologia ficam iguais

#### Scenario: O que aconteceu no recurso
- **WHEN** a pessoa pergunta ao agente o que o `api-checkout` fez perto do horário do alerta
- **THEN** o agente declara um plano com a base `events`, chama `search_events` na janela, e a resposta cita os eventos pelos IDs, que a conferência aceita como vistos

### Requirement: Plano conferido antes das consultas
Antes de rodar Cypher, uma busca nos fatos ou uma busca de eventos numa mensagem, o agente de investigação MUST declarar um plano: os tipos e as relações envolvidos, a base de cada um (grafo, fatos ou eventos) e o caminho escolhido. Cada tipo e cada relação do plano MUST existir na ontologia em uso; um nome desconhecido é recusado, com a sugestão do mais próximo. O plano aceito SHALL aparecer na resposta.

#### Scenario: Consulta sem plano
- **WHEN** o agente chama `run_cypher` sem ter declarado um plano na mensagem
- **THEN** a ferramenta recusa e pede o plano

#### Scenario: Plano com relação inexistente
- **WHEN** o plano cita a relação `USES_ROLE`
- **THEN** o plano é recusado, com a sugestão `USES_IDENTITY`
