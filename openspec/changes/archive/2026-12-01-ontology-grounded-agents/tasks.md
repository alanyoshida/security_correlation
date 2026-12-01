# Tasks

## 1. Guia da ontologia

- [x] 1.1 Criar `context/ontology_guide.py`, que gera o guia (markdown) da pasta da ontologia:
  - as bases;
  - os tipos (descrição inteira, chave, atributos);
  - as relações com a forma de consultar;
  - os campos dos índices de fatos;
  - a vigência;
  - os padrões e as perguntas dos saltos;
  - os potes de ouro.

  Guardar o guia em cache pela pasta e pela data de modificação dos arquivos.
- [x] 1.2 Testes:
  - `AFFECTS` como fato no `findings` por `context.target.id`;
  - `USES_IDENTITY` como aresta com o padrão Cypher;
  - os padrões listados;
  - uma edição em teste aparece só na pasta dela;
  - o tamanho do guia é medido e registrado.

## 2. Conferência das consultas

- [x] 2.1 Conferir os rótulos e os tipos de relação de um Cypher contra a ontologia (`context/readonly_cypher.py`), ignorando textos, comentários e mapas literais, com a sugestão do nome mais próximo. Ligar isso a `run_cypher`.
- [x] 2.2 Conferir os campos de uma busca contra o mapeamento do índice e os campos das agregações como agregáveis (`context/facts_query.py`), com sugestão. Ligar isso a `search_facts_query`, com o mapeamento em cache por índice.
- [x] 2.3 Testes:
  - `-[:ACCESS]->` recusado com `ACCESSES`;
  - rótulo inexistente recusado;
  - nomes dentro de textos e de mapas não contam;
  - agregação em `title` recusada;
  - `context.targett.id` recusado com a sugestão;
  - as consultas certas continuam rodando.

## 3. Agente

- [x] 3.1 Pôr o guia no prompt de sistema do agente de investigação e do especialista em consultas, na parte cacheada, pela pasta da ontologia da sessão.
- [x] 3.2 Criar `declare_plan` (os tipos, as relações, as bases, o caminho e o motivo), com a conferência contra a ontologia, e exigir o plano antes de `run_cypher` e de `search_facts_query` na mensagem. Guardar o plano na mensagem.
- [x] 3.3 Mostrar o plano na resposta, na tela.
- [x] 3.4 Testes com `FakeClient`:
  - consulta sem plano recusada;
  - plano com relação inexistente recusado com a sugestão;
  - plano aceito libera a consulta e aparece na mensagem;
  - o guia está no prompt;
  - o especialista em consultas recebe o guia.

## 4. Documentação e verificação

- [x] 4.1 Atualizar o roteiro (o passo do agente) e o R19 no roadmap.
- [x] 4.2 Rodar as suítes e conferir o CI.
- [x] 4.3 Verificação manual com a chave da API: as perguntas do roteiro, conferindo que o agente declara o plano e acerta as bases sem tentativa e erro.
