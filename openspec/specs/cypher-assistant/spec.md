# cypher-assistant Specification

## Purpose

Ajuda quem não sabe Cypher a consultar o grafo: transforma uma pergunta em linguagem natural numa consulta Cypher conferida contra a ontologia, que a pessoa revisa e executa pelo caminho somente leitura da tela Cypher.

## Requirements

### Requirement: Pedido de consulta em linguagem natural
A tela Cypher SHALL oferecer um campo para a pergunta em linguagem natural. O assistente SHALL devolver uma consulta Cypher, uma explicação em português do que ela faz, as suposições feitas e os tipos e relações da ontologia que ela usa. A consulta entregue SHALL ir para o editor da tela.

#### Scenario: Pergunta sobre o grafo
- **WHEN** a pessoa pergunta "quais workloads rodam no cluster de pagamentos?"
- **THEN** o editor recebe uma consulta que usa `Workload`, `RUNS_ON` e `Cluster`, e a tela mostra a explicação e as suposições

#### Scenario: Pergunta vazia ou longa demais
- **WHEN** a pergunta está vazia ou passa de 2.000 caracteres
- **THEN** a API responde 422 e o modelo não é chamado

### Requirement: Nada roda sem a pessoa pedir
O assistente MUST NOT executar consultas no Neo4j nem no Elasticsearch. A consulta gerada SHALL rodar só quando a pessoa clicar em Executar, pelo mesmo caminho da consulta livre: sessão de leitura, triagem de comandos proibidos, limite de tempo e de linhas, e auditoria.

#### Scenario: Consulta entregue e não executada
- **WHEN** o assistente entrega uma consulta
- **THEN** nenhuma consulta chega às bases, e a tabela e o grafo da tela continuam com o resultado anterior

#### Scenario: A pessoa executa a consulta gerada
- **WHEN** a pessoa clica em Executar depois de receber a consulta
- **THEN** a consulta passa pelo endpoint de Cypher livre, com as mesmas recusas, limites e registro de uma consulta digitada

#### Scenario: Consulta gerada que escreveria
- **WHEN** a consulta no editor, gerada ou editada, contém `CREATE` ou `LOAD CSV`
- **THEN** a execução é recusada como qualquer consulta livre, e nada muda no grafo

### Requirement: Contexto do modelo é a ontologia
O modelo SHALL receber o guia da ontologia vigente (tipos, relações, atributos, onde cada coisa fica e como consultar) e a pergunta. O modelo MUST NOT receber linhas do grafo, resultados de consultas nem documentos do Elasticsearch.

#### Scenario: O que vai ao modelo
- **WHEN** um pedido é feito depois de a pessoa ter executado consultas na tela
- **THEN** a requisição à API do modelo contém o guia da ontologia, a pergunta e, se houver, a consulta anterior e a mensagem de erro, e nenhuma linha de resultado

#### Scenario: Ontologia aprovada muda
- **WHEN** uma relação nova é aprovada e alguém faz um pedido em seguida
- **THEN** o guia enviado ao modelo traz a relação nova

### Requirement: Consulta conferida antes da entrega
Antes de entregar, a consulta SHALL passar pela triagem de comandos proibidos e ter os rótulos e as relações conferidos contra a ontologia vigente. Uma consulta que não passa SHALL voltar ao modelo com os problemas, num número limitado de tentativas. Se ainda falhar, a resposta SHALL trazer a consulta marcada como não conferida, com os problemas.

#### Scenario: Relação com nome errado corrigida
- **WHEN** o modelo propõe `-[:ACCESS]->`
- **THEN** a conferência devolve o problema com a sugestão `ACCESSES`, e a consulta entregue usa `ACCESSES`

#### Scenario: Correção que não converge
- **WHEN** a consulta continua com um nome desconhecido depois das tentativas
- **THEN** a tela mostra a consulta no editor com o aviso de que não passou na conferência e a lista dos problemas

### Requirement: Perguntas que ficam fora do grafo
Quando a pergunta depende de fatos guardados no Elasticsearch (achados, incidentes, riscos, fluxos, acessos observados), o assistente SHALL dizer que a informação não está no grafo, em qual índice está, e indicar a tela Investigar. Nesse caso MUST NOT entregar uma consulta que finja responder com o grafo.

#### Scenario: Pergunta sobre achados
- **WHEN** a pessoa pergunta "quais achados afetam o api-checkout?"
- **THEN** a resposta diz que os achados ficam no índice `findings`, ligados por `context.target.id`, indica a tela Investigar, e o editor não muda

#### Scenario: Parte no grafo, parte nos fatos
- **WHEN** a pergunta mistura uma parte do grafo e uma parte dos fatos
- **THEN** a consulta responde só a parte do grafo, e a explicação diz o que ficou de fora e onde buscar

### Requirement: Refinar a consulta
A pessoa SHALL poder pedir de novo enviando a pergunta, a consulta atual do editor e a mensagem de erro da última execução, se houve. As linhas do resultado MUST NOT ser enviadas.

#### Scenario: Erro de sintaxe
- **WHEN** a consulta gerada falhou no Neo4j com erro de sintaxe e a pessoa pede para refinar
- **THEN** o pedido leva a consulta e a mensagem de erro, e o assistente entrega uma consulta nova com a explicação da mudança

### Requirement: Resultado cortado com total
Quando a consulta gerada é executada e passa do limite de linhas, a tela SHALL mostrar "N de M", como em qualquer consulta livre. A explicação do assistente SHALL dizer quando a consulta tem um `LIMIT` próprio.

#### Scenario: Consulta grande
- **WHEN** a consulta gerada devolve mais linhas que o limite do servidor
- **THEN** a tela mostra quantas linhas exibe de quantas o servidor contou

#### Scenario: Limite da própria consulta
- **WHEN** a consulta gerada termina em `LIMIT 25`
- **THEN** a explicação diz que a consulta traz no máximo 25 linhas

### Requirement: Papel exigido
O assistente SHALL exigir o papel testador, o mesmo da tela Cypher. Um pedido de quem só é leitor MUST ser recusado com 403, sem chamar o modelo, e registrado.

#### Scenario: Leitor tenta usar o assistente
- **WHEN** uma pessoa só com o papel leitor chama o assistente
- **THEN** a API responde 403, o modelo não é chamado e a recusa fica na auditoria

### Requirement: Assistente desligado sem chave
Sem `ANTHROPIC_API_KEY`, o assistente SHALL ficar desligado. A tela SHALL dizer por quê, e o editor e a execução de Cypher SHALL continuar funcionando.

#### Scenario: Portal sem chave
- **WHEN** a pessoa abre a tela Cypher num portal sem `ANTHROPIC_API_KEY`
- **THEN** o campo da pergunta aparece desabilitado com o motivo, e Executar funciona como antes

#### Scenario: Pedido direto à API sem chave
- **WHEN** alguém chama o assistente num portal sem chave
- **THEN** a API responde 503 com o motivo e registra a recusa

### Requirement: Limites de cada pedido
Cada pedido SHALL ter limite de tentativas e de tempo. Ao passar de um deles, a resposta SHALL dizer qual limite parou o pedido e entregar a última consulta conferida, se houver.

#### Scenario: Tempo esgotado
- **WHEN** o modelo não entrega dentro do limite de tempo
- **THEN** a API responde com a parada `time_limit` e a tela diz que o assistente não terminou

### Requirement: Testes com respostas gravadas e ao vivo
O assistente SHALL ter testes que rodam sem chave e sem rede, com respostas da API gravadas de uma execução real sobre os dados sintéticos. SHALL ter também um teste ao vivo, com perguntas de referência, que se pula quando falta a chave ou as bases.

#### Scenario: Teste sem chave
- **WHEN** os testes rodam sem `ANTHROPIC_API_KEY`
- **THEN** os testes com respostas gravadas passam e o teste ao vivo aparece como pulado, com o motivo

#### Scenario: Teste ao vivo
- **WHEN** os testes rodam com a chave e as bases com os dados sintéticos de pé
- **THEN** cada pergunta de referência gera uma consulta que passa na conferência, roda na sessão de leitura e devolve as entidades esperadas
