# investigation-agent Specification

## Purpose
Um agente de conversa que tenta responder qualquer pergunta sobre os dados do grafo de contexto. Ele usa as ferramentas somente leitura do projeto e consultas livres limitadas, pergunta à pessoa quando há ambiguidade e entrega uma resposta cujas citações o servidor confere.

## Requirements

### Requirement: Sessões de conversa
Quem tem o papel testador SHALL poder abrir uma sessão de investigação e mandar mensagens nela. Cada mensagem continua a conversa da sessão, com o histórico.

A sessão guarda:
- o horário de referência e a proposta em teste, escolhidos ao abrir e usados por todas as ferramentas;
- as mensagens, as chamadas de ferramenta e as respostas;
- quem perguntou e o uso de tokens.

Quem tem o papel leitor SHALL poder ler as sessões. Sem a chave da API, a tela aparece desligada, com o motivo.

#### Scenario: Pergunta de continuação
- **WHEN** a pessoa pergunta "quais service accounts o api-checkout de produção usa?" e depois "e o que elas alcançam?"
- **THEN** a segunda resposta usa as identidades da primeira, sem pedir de novo o recurso

#### Scenario: Leitor lê, não pergunta
- **WHEN** uma pessoa só com o papel leitor abre uma sessão guardada
- **THEN** ela vê as mensagens, as respostas e os grafos, mas não consegue mandar mensagem

### Requirement: Ferramentas somente leitura
O agente SHALL ter só ferramentas que não escrevem: listar padrões, descrever a ontologia, resolver o observável, percorrer um padrão, buscar fatos, caminhos de ataque, Cypher e Elasticsearch só de leitura, busca de eventos, o grafo do resultado, a pergunta ao usuário e a entrega final. Nenhuma ferramenta MUST alterar o grafo, os índices, as propostas, os casos ou a ontologia. A busca de eventos MUST NOT estar no servidor MCP nesta fase.

#### Scenario: Nada muda
- **WHEN** uma sessão com várias perguntas termina
- **THEN** o grafo, os índices de fatos e as pastas de propostas, casos e ontologia ficam iguais

#### Scenario: O que aconteceu no recurso
- **WHEN** a pessoa pergunta ao agente o que o `api-checkout` fez perto do horário do alerta
- **THEN** o agente declara um plano com a base `events`, chama `search_events` na janela, e a resposta cita os eventos pelos IDs, que a conferência aceita como vistos

### Requirement: Cypher só de leitura
A ferramenta de Cypher SHALL rodar numa sessão de leitura, com as mesmas recusas da tela Cypher (procedimentos fora da lista, `LOAD CSV`, comandos de administração), o mesmo tempo limite, no máximo 200 linhas e resposta limitada em bytes. Quando cortar, ela MUST informar o total de linhas da consulta, ou "mais de N" se a contagem não couber no tempo limite. Uma consulta recusada ou com erro MUST voltar ao agente como erro, com a mensagem, para ele corrigir.

#### Scenario: Escrita recusada
- **WHEN** o agente tenta `MATCH (n) DETACH DELETE n`
- **THEN** a ferramenta devolve o erro de que só leitura é permitida, e o grafo não muda

#### Scenario: Consulta de vizinhança
- **WHEN** o agente consulta as identidades usadas pelo `api-checkout` de produção
- **THEN** a ferramenta devolve as linhas e os nós e arestas encontrados, com os IDs

### Requirement: Busca no Elasticsearch só de leitura
A ferramenta de busca SHALL aceitar só os índices de fatos, as consultas `bool`, `term`, `terms`, `range`, `match`, `exists` e `ids`, as agregações `terms`, `date_histogram`, `cardinality`, `value_count`, `min` e `max`, e no máximo 50 documentos e 50 baldes. Qualquer outra chave, script ou índice MUST ser recusada antes de chegar ao Elasticsearch, com o motivo.

#### Scenario: Agregação por severidade
- **WHEN** o agente conta os achados abertos do repositório do `api-checkout` por severidade
- **THEN** a ferramenta devolve os baldes e o total

#### Scenario: Script recusado
- **WHEN** a consulta tem `script` ou aponta para o índice `portal-audit`
- **THEN** a ferramenta recusa com o motivo, sem consultar o Elasticsearch

#### Scenario: Acessos a dados por operação
- **WHEN** o agente conta, no índice `data_access`, os acessos ao `comprovantes-pagamentos` na madrugada do alerta por operação e por ator
- **THEN** a ferramenta devolve os baldes e o total

### Requirement: Total em todo resultado limitado
Todo resultado cortado por um limite SHALL vir com o total real encontrado e com quanto ficou de fora, na resposta ao agente e na tela. Na tela, o corte MUST aparecer de forma visível, como "mostrando 50 de 214". A resposta final do agente MUST dizer quando um número vem de um resultado cortado.

#### Scenario: Busca com mais documentos que o limite
- **WHEN** o agente busca os achados abertos de um recurso que tem 214, com o limite de 50
- **THEN** a ferramenta devolve os 50, o total 214 e os 164 de fora; a resposta final diz que mostra 50 de 214; e a tela mostra "mostrando 50 de 214"

#### Scenario: Agregação com baldes de fora
- **WHEN** uma agregação `terms` tem mais valores que os 50 baldes devolvidos
- **THEN** a resposta traz a contagem dos documentos que ficaram fora dos baldes

#### Scenario: Cypher cortado
- **WHEN** uma consulta Cypher do agente tem mais de 200 linhas
- **THEN** a ferramenta devolve 200 linhas, o total da consulta e o aviso de corte

### Requirement: Pergunta ao usuário
Quando a pergunta é ambígua ou falta um dado, o agente SHALL poder parar e perguntar, com até 5 opções e a possibilidade de resposta livre. A execução MUST ficar em espera, com a pergunta visível na sessão. A resposta da pessoa SHALL retomar a mesma execução, com o que o agente já sabia.

O agente MUST NOT escolher sozinho entre candidatos quando a escolha muda a resposta.

#### Scenario: IP em duas redes
- **WHEN** a pessoa pergunta "o que é o 10.20.3.17?" sem rede, no horário do alerta
- **THEN** o agente pergunta qual das duas redes, com as duas como opções, e, com a resposta "vpc-pagamentos-prod", segue e responde sobre o `api-checkout`

### Requirement: Resposta conferida
Cada mensagem SHALL terminar com uma resposta entregue por ferramenta final, com:
- o texto em markdown;
- os IDs citados;
- as consultas rodadas (Cypher e Elasticsearch, com o texto de cada uma);
- o que não foi respondido, com a lacuna e a sugestão.

O servidor MUST conferir cada ID citado contra as respostas das ferramentas da mensagem e das anteriores da sessão, e marcar os que não apareceram. Uma execução sem entrega (limite ou recusa) MUST aparecer como incompleta, com o motivo.

#### Scenario: ID inventado
- **WHEN** a resposta cita um achado que nenhuma ferramenta devolveu
- **THEN** a resposta mostra esse ID marcado como não comprovado

#### Scenario: Pergunta sem dados
- **WHEN** a pessoa pergunta quais conexões de rede o recurso fez
- **THEN** a resposta diz que a ontologia não tem fluxos de rede, como lacuna de modelo, e não inventa conexões

### Requirement: Limites e registro
Cada mensagem SHALL ter os limites do agente atual: 15 rodadas e 3 minutos. Cada sessão SHALL ter um teto de tokens de entrada, configurável; acima dele, a sessão MUST recusar novas mensagens com o motivo.

Cada mensagem, cada chamada de ferramenta e cada recusa SHALL ir para a auditoria. As consultas livres SHALL ir com o texto completo.

#### Scenario: Teto de tokens
- **WHEN** a sessão passa do teto de tokens
- **THEN** a próxima mensagem é recusada, com o uso e o teto, e a sessão continua legível

### Requirement: Delegação a especialistas
O agente de investigação SHALL poder delegar a três especialistas: a triagem de um alerta, o rascunho de um padrão e uma consulta difícil. Cada especialista SHALL rodar com as próprias ferramentas somente leitura, o próprio prompt e os próprios limites, e devolver um resultado estruturado ao agente. Um especialista MUST NOT delegar.

#### Scenario: Triagem delegada
- **WHEN** a pessoa pergunta "esse IP 10.20.3.17 na vpc-pagamentos-prod é perigoso?" no horário do alerta
- **THEN** o agente delega a triagem, recebe o relatório com as hipóteses, as citações conferidas e os caminhos de ataque, e responde a partir dele

#### Scenario: Consulta delegada
- **WHEN** a pessoa pergunta quantos achados críticos abertos existem por unidade de negócio
- **THEN** o especialista em consultas devolve os números com as consultas que usou e os totais, e a resposta mostra as consultas

### Requirement: Rascunho de padrão pela conversa
Quando o agente delega um rascunho de padrão, o rascunho SHALL ficar guardado como execução do assistente de padrões, com a conferência do servidor. A resposta SHALL oferecer "Abrir no editor" para um rascunho sem erros. O agente MUST NOT salvar o rascunho: só a pessoa, no editor, cria a proposta.

#### Scenario: Pedido de padrão na conversa
- **WHEN** a pessoa pede "crie um padrão para investigar exfiltração a partir de um bucket"
- **THEN** a resposta traz o rascunho, a conferência e as lacunas, e o botão "Abrir no editor" leva ao editor com a origem do rascunho

### Requirement: Orçamento total da mensagem
O tempo e os tokens dos especialistas SHALL contar no orçamento da mensagem e no teto de tokens da sessão. Cada mensagem SHALL ter até 6 minutos, e cada delegação até 2,5 minutos e 10 rodadas. Uma delegação que passa do limite MUST voltar ao agente como incompleta, com o motivo, e a mensagem continua.

#### Scenario: Especialista no limite
- **WHEN** o especialista em consultas atinge as 10 rodadas sem entregar
- **THEN** o agente recebe a delegação como incompleta, com as consultas que o especialista já rodou, e responde com o que tem

### Requirement: Conferência do que vem dos especialistas
O que as ferramentas de um especialista devolveram SHALL contar como visto na sessão, para o agente citar e mostrar no grafo. O texto escrito por um especialista MUST NOT contar como evidência.

#### Scenario: ID que só o especialista viu
- **WHEN** o especialista de triagem encontrou um achado pela ferramenta de fatos, e o agente o cita na resposta
- **THEN** a citação é comprovada

#### Scenario: ID que só aparece no texto do especialista
- **WHEN** o relatório do especialista menciona um ID que nenhuma ferramenta devolveu, e o agente o cita
- **THEN** a citação aparece como não comprovada

### Requirement: Delegações visíveis
Cada delegação SHALL aparecer na resposta com o especialista, o pedido, o resultado resumido, o estado (entregue ou incompleta), as consultas e as chamadas de ferramenta dele, e o tempo e os tokens que gastou.

#### Scenario: Ver o que o especialista fez
- **WHEN** a pessoa abre a delegação de consulta numa resposta
- **THEN** vê as consultas que o especialista rodou, com "N de M" quando cortadas, e as chamadas de ferramenta dele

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
Antes de rodar Cypher, uma busca nos fatos ou uma busca de eventos numa mensagem, o agente de investigação MUST declarar um plano: os tipos e as relações envolvidos, a base de cada um (grafo, fatos ou eventos) e o caminho escolhido. Cada tipo e cada relação do plano MUST existir na ontologia em uso; um nome desconhecido é recusado, com a sugestão do mais próximo. O plano aceito SHALL aparecer na resposta.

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
