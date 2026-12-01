## ADDED Requirements

### Requirement: Guia da ontologia no contexto
O agente de investigação e o especialista em consultas SHALL receber, no prompt de sistema, um guia gerado das declarações da ontologia em uso (a vigente, ou a de uma edição em teste escolhida na sessão). O guia SHALL dizer, para cada tipo e cada relação:
- em qual base está;
- como consultar: no grafo, o padrão Cypher; nos fatos, o índice e o campo de ligação;
- os atributos, a vigência e a descrição.

O guia também SHALL listar os padrões e os potes de ouro declarados.

#### Scenario: Relação de fatos
- **WHEN** o guia descreve `AFFECTS`
- **THEN** ele diz que é um fato no índice `findings`, ligado ao alvo por `context.target.id`, e não uma aresta do grafo

#### Scenario: Edição em teste
- **WHEN** a sessão usa uma edição em teste que acrescenta um tipo
- **THEN** o guia da sessão traz o tipo novo, e o de uma sessão sem a proposta não traz

### Requirement: Plano conferido antes das consultas
Antes de rodar Cypher ou uma busca nos fatos numa mensagem, o agente de investigação MUST declarar um plano: os tipos e as relações envolvidos, a base de cada um e o caminho escolhido. Cada tipo e cada relação do plano MUST existir na ontologia em uso; um nome desconhecido é recusado, com a sugestão do mais próximo. O plano aceito SHALL aparecer na resposta.

#### Scenario: Consulta sem plano
- **WHEN** o agente chama `run_cypher` sem ter declarado um plano na mensagem
- **THEN** a ferramenta recusa e pede o plano

#### Scenario: Plano com relação inexistente
- **WHEN** o plano cita a relação `USES_ROLE`
- **THEN** o plano é recusado, com a sugestão `USES_IDENTITY`

### Requirement: Consultas conferidas contra a ontologia
Antes de rodar, uma consulta Cypher MUST ter os rótulos e os tipos de relação conferidos contra a ontologia em uso, e uma busca nos fatos MUST ter os campos conferidos contra o mapeamento do índice. As agregações MUST usar só campos agregáveis. Um nome desconhecido volta como erro, com a sugestão do mais próximo, sem consultar a base.

#### Scenario: Relação com nome errado
- **WHEN** o Cypher usa `-[:ACCESS]->`
- **THEN** a ferramenta recusa, sugerindo `ACCESSES`, e a consulta não roda

#### Scenario: Agregação num campo de texto
- **WHEN** a busca agrega por `title`
- **THEN** a ferramenta recusa, dizendo que o campo é texto e não se agrega

#### Scenario: Campo inexistente
- **WHEN** a busca filtra por `context.targett.id`
- **THEN** a ferramenta recusa, sugerindo `context.target.id`
