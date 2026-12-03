# Proposal

## Why

Os agentes de hoje fazem uma coisa cada:
- o de casos responde à pergunta de um caso salvo;
- a triagem olha um alerta;
- o assistente de padrões rascunha um padrão.

Uma pergunta livre sobre os dados, como "quais service accounts este recurso usa?", "quais vulnerabilidades críticas estão em recursos expostos?" ou "quem consegue escrever no banco de pagamentos?", não tem onde ser feita. Quem pergunta precisa saber qual tela, qual padrão ou qual consulta Cypher usar.

Esta é a fase 1 do item R16 do roadmap: um agente de conversa que tenta ao máximo responder a pergunta, com as ferramentas e os dados que já existem, e mostra o grafo do que encontrou para a pessoa conferir e explorar.

## What Changes

- **Conversa com o agente de investigação.** Uma tela nova, "Investigar", com sessões guardadas. Cada pergunta continua a conversa anterior. O agente usa:
  - as ferramentas somente leitura que já existem: padrões, ontologia, resolver o observável, travessia, fatos e caminhos de ataque;
  - **Cypher só de leitura**, com as mesmas barreiras da tela Cypher (sessão de leitura, procedimentos permitidos, tempo e linhas limitados);
  - **busca no Elasticsearch só de leitura**, limitada aos índices de fatos, com um subconjunto fechado da linguagem de consulta e de agregação, sem scripts e com tamanho máximo.
- **Pergunta ao usuário.** Quando há ambiguidade (o IP existe em duas redes, "o banco" pode ser dois recursos, falta o horário), o agente pode parar e perguntar, com opções. A resposta da pessoa retoma a mesma execução de onde parou.
- **Resposta conferida.** A resposta é entregue por uma ferramenta final, com:
  - o texto em markdown;
  - os IDs que a sustentam;
  - as consultas que o agente rodou;
  - o que ele não conseguiu responder, com a lacuna (de dados ou de modelo) e uma sugestão, como criar um padrão.

  O servidor confere cada ID citado contra as respostas das ferramentas, como na triagem.
- **Grafo do resultado.** O agente escolhe, com a ferramenta `show_graph`, as entidades que respondem à pergunta. O servidor monta o grafo a partir do que as ferramentas devolveram:
  - completa as arestas entre essas entidades;
  - inclui os fatos (achados, incidentes, riscos) como nós de outra cor, ligados por arestas tracejadas;
  - recusa um ID que nenhuma ferramenta devolveu.

  O modelo nunca desenha o grafo.
- **Grafo explorável.** Na tela, clicar num nó do grafo da resposta expande os vizinhos, com o horário e a proposta da conversa, pela API do portal e sem passar pelo agente:
  - num recurso, dá para trazer também os fatos dele;
  - num fato, aparecem os alvos;
  - o botão "perguntar sobre este nó" leva o nó de volta à conversa.

Fora do escopo (fases 2 e 3 do R16):
- delegar a agentes especialistas (triagem, padrões, especialista em consultas);
- ser cliente de outros servidores MCP;
- expor o agente pelo nosso servidor MCP;
- qualquer ferramenta que escreva: um padrão sai só como sugestão em texto, e a pessoa usa o assistente de padrões ou o editor.

## Capabilities

### New Capabilities

- `investigation-agent`: a conversa com o agente generalista, as ferramentas de consulta livre, a pergunta ao usuário, a resposta conferida, os limites e o registro das sessões.
- `result-graph`: o grafo da resposta montado pelo servidor, com fatos como nós, e a exploração dele na tela.

### Modified Capabilities

Nenhuma. A tela Cypher, a vizinhança e os outros agentes continuam como estão. O agente novo reaproveita o código deles.

## Impact

- **Código Python:**
  - `context/toolbox.py`: as ferramentas `run_cypher`, `search_facts_query` e `show_graph`, fora do servidor MCP;
  - `portal/api/graph.py`: a execução de Cypher só de leitura sai do endpoint para uma função compartilhada;
  - `portal/api/investigate.py` (novo): as sessões, o laço com pausa e retomada, a conferência e o grafo do resultado;
  - `portal/api/agent.py`: o laço passa a aceitar uma ferramenta de pausa, além da de entrega;
  - um endpoint novo de fatos por entidade, para a exploração.
- **Web:** a tela "Investigar", com as mensagens, as perguntas com opções, a resposta em markdown, os grafos exploráveis e as consultas rodadas.
- **APIs novas** (papel testador para conversar, leitor para ler):
  - `POST /api/investigations`;
  - `POST /api/investigations/{id}/messages`;
  - `GET /api/investigations` e `GET /api/investigations/{id}`;
  - `GET /api/entities/facts`.
- **Armazenamento:** um índice novo, `portal-investigations`, com as sessões e as mensagens.
- **Dados e custo:** as respostas das ferramentas vão para a API da Anthropic, então só com dados sintéticos até o aval da segurança. Cada mensagem tem os limites do agente atual (15 rodadas, 3 minutos) e um teto de tokens por sessão.
- **Dependência:** o item R4 do roadmap (limites nas listas). As consultas livres trazem os próprios limites, então esta change não espera o R4.
