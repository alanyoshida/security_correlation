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
O agente SHALL ter só ferramentas que não escrevem:
- listar padrões;
- descrever a ontologia;
- resolver o observável;
- percorrer um padrão;
- buscar fatos;
- caminhos de ataque;
- Cypher só de leitura;
- busca no Elasticsearch só de leitura;
- mostrar o grafo do resultado;
- perguntar ao usuário;
- a entrega final.

Nenhuma ferramenta MUST alterar o grafo, os índices, as propostas, os casos ou a ontologia. As ferramentas novas MUST NOT aparecer no servidor MCP nesta mudança.

#### Scenario: Nada muda
- **WHEN** uma sessão com várias perguntas termina
- **THEN** o grafo, os índices de fatos e as pastas de propostas, casos e ontologia ficam iguais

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
