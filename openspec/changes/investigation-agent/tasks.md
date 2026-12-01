# Tasks

## 1. Laço com pausa e retomada

- [x] 1.1 Fazer `run_agent` aceitar `messages` (um histórico de onde continuar) e `pause` (a ferramenta que pausa). Ao pausar, devolver `stop = "waiting"`, o histórico e o `id` do `tool_use` da pergunta. Os agentes atuais continuam iguais.
- [x] 1.2 Testes com `FakeClient`:
  - a pausa processa as outras chamadas da rodada e para;
  - a retomada, com o `tool_result` da resposta, continua até a entrega;
  - os testes atuais do agente continuam passando.

## 2. Ferramentas de consulta livre

- [x] 2.1 Extrair `screen_query`, `run_read_only` e `to_json` para `context/readonly_cypher.py`, com a tela Cypher usando o módulo. Os testes atuais da tela Cypher devem continuar passando.
- [x] 2.2 Criar a ferramenta `run_cypher` no `Toolbox` (com o driver na criação):
  - até 200 linhas e o grafo do resultado;
  - `truncated`;
  - recusas e erros como `ToolError`.
- [x] 2.3 Criar `context/facts_query.py`, o validador de lista fechada (D5), e a ferramenta `search_facts_query`:
  - índices de fatos do modelo;
  - `size` até 50;
  - `track_total_hits` e `timeout`;
  - documentos resumidos e baldes.
- [x] 2.4 Mover `returned_values` para um módulo comum com a triagem.
- [x] 2.5 Manter as ferramentas novas em `INVESTIGATION_SPECS`, fora de `TOOL_SPECS`.
- [x] 2.7 Garantir os totais nos cortes (D8b): o `total` (ou `total_at_least`) do Cypher pela consulta de contagem, o `total`, o `omitted` e o `other` do Elasticsearch, e o `omitted_nodes` do grafo. Testar com uma consulta que passa de 200 linhas e uma busca com mais documentos que o `size`.
- [x] 2.6 Testes:
  - **unitários do validador:** cada chave permitida passa; `script`, `function_score`, índice de auditoria e `size` 500 são recusados com o caminho;
  - **integrados:**
    - Cypher das identidades do `api-checkout`;
    - `DETACH DELETE` recusado;
    - erro de sintaxe devolvido;
    - agregação por severidade dos achados do repositório;
    - grafo, índices e pastas iguais antes e depois.

## 3. Grafo do resultado

- [x] 3.1 Implementar `show_graph(title, ids)` (D7):
  - recusa dos IDs não vistos;
  - nós por ID;
  - arestas entre eles em vigor no `at`, com a visibilidade da proposta;
  - fatos como nós ligados aos alvos;
  - teto de 150 nós;
  - para o agente, só o resumo.
- [x] 3.2 Criar `GET /api/entities/facts` (achados abertos, incidentes e riscos de uma entidade, até 50 por tipo, com totais) e `GET /api/facts/{id}` (um fato e os nós dos alvos), para o papel leitor.
- [x] 3.3 Testes integrados:
  - o grafo do `api-checkout` com a `api-checkout-role` por `USES_IDENTITY`;
  - o do repositório com os achados por `AFFECTS` marcados como fato;
  - o `INC-SYNT-0001` ligado ao recurso;
  - um ID não visto recusado;
  - os dois endpoints com totais e o papel leitor.

## 4. Sessões e endpoints

- [x] 4.1 Criar o índice `portal-investigations` (mapeamento estrito) e o armazenamento das sessões, com uma versão em memória para os testes.
- [x] 4.2 Criar `portal/api/investigate.py`:
  - `POST /api/investigations` e `POST /api/investigations/{id}/messages` (com `text` ou `reply`; 409 se a sessão já estiver rodando);
  - `GET /api/investigations` e `GET /api/investigations/{id}`;
  - o enxugamento do histórico (D3) e o teto de tokens;
  - a resposta pendente respondida como "sem resposta" quando chega uma mensagem nova.
- [x] 4.3 Escrever o prompt de sistema (D10) e o esquema estrito de `answer`. Fazer a conferência da entrega (D8): `unverified_ids`, as `queries` tiradas das chamadas, os `graphs` da mensagem e a mensagem incompleta sem entrega.
- [x] 4.4 Usar o cache de prompt da API no prompt de sistema e nas ferramentas e conferir com o `FakeClient` que os pedidos saem marcados. O histórico fica sem marca e sem os blocos de raciocínio das execuções anteriores (D3). O teste de regressão garante que uma segunda pergunta e uma resposta ao agente mandam o mesmo conteúdo antes do raciocínio da execução pausada.
- [x] 4.5 Auditar cada mensagem, recusa e chamada de ferramenta, com o texto das consultas.
- [x] 4.6 Testes com `FakeClient` sobre as ferramentas reais:
  - a continuação usa o histórico;
  - o IP sem rede faz a pausa com as duas redes e a resposta retoma até o `api-checkout`;
  - um ID inventado é marcado;
  - as consultas aparecem na resposta;
  - o teto de tokens recusa;
  - o leitor lê e não manda mensagem;
  - sem chave, o agente fica desligado.

## 5. Tela "Investigar"

- [x] 5.1 No `GraphView`, o estilo dos nós de fato (forma e cor pela severidade), as arestas `fact` tracejadas e o detalhe do nó clicado.
- [x] 5.2 Criar o componente `ExplorableGraph`, com o menu do nó: expandir vizinhos, ver fatos, ver alvos e perguntar sobre este nó. Ele guarda o que foi expandido e respeita o `at` e a proposta da sessão.
- [x] 5.3 Criar a tela "Investigar":
  - a lista de sessões e a criação de uma nova;
  - as mensagens com a resposta em markdown, os IDs conferidos, as consultas, o que não foi respondido e os grafos;
  - o cartão da pergunta com opções;
  - o aviso de envio de dados;
  - o leitor sem caixa de mensagem.
- [x] 5.4 Rodar `tsc` e acrescentar a `tests/test_portal_ui.py` os testes com respostas roteirizadas:
  - uma resposta com grafo;
  - expandir um nó;
  - ver os fatos;
  - perguntar sobre um nó;
  - a pergunta com opções;
  - "mostrando N de M" visível numa consulta cortada e numa expansão com mais vizinhos que o limite.

## 6. Documentação e verificação

- [x] 6.1 Acrescentar ao `docs/roteiro-investigacao.md` o conceito e um passo "Investigar com o agente", com perguntas de exemplo e o que conferir. Atualizar o R16 no roadmap.
- [x] 6.2 Rodar a suíte do projeto, a da COGL, `refdocs --check` e `tsc`. Registrar os números.
- [x] 6.3 Verificação manual com a chave da API, nos dados sintéticos:
  - as service accounts do `api-checkout`, com o grafo;
  - as vulnerabilidades do repositório, com o grafo;
  - o IP sem rede, com a pergunta;
  - uma pergunta sem dados, com a lacuna.
