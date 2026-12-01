# Tasks

## 1. API

- [x] 1.1 Fazer `context/investigate.py` buscar os fatos com `search_facts_with_totals` e devolver `fact_totals`. Limitar os candidatos a 50, com `candidates_total`. A travessia do portal (`run_traversal`) passa os dois adiante.
- [x] 1.2 Fazer `GET /api/entities` devolver `total` com uma consulta de contagem.
- [x] 1.3 Fazer `POST /api/cypher`, quando cortar, contar o total com `CALL { <consulta> } RETURN count(*)` no mesmo tempo limite, devolvendo `total` ou `total_at_least`.
- [x] 1.4 Fazer `GET /api/agent/runs` devolver `total`, com a contagem real dos resultados guardados (memória e Elasticsearch).

## 2. Tela

- [x] 2.1 Criar o componente `Shown` ("mostrando N de M", com aviso quando corta, e só a quantidade quando não corta).
- [x] 2.2 Usar `Shown` nos fatos e nos candidatos da Travessia (com "ver todos os devolvidos"), na busca da tela Grafo, nas sugestões da Travessia, na tela Cypher, nos defeitos da Ontologia e nos seletores da Triagem.

## 3. Testes e verificação

- [x] 3.1 Testes da API:
  - `fact_totals` igual ao total do índice quando passa do limite (com um limite pequeno);
  - candidatos cortados em 50 com o total;
  - `total` da busca de entidade;
  - `total` do Cypher numa consulta com mais linhas que o limite (com um limite pequeno no teste);
  - `total` das execuções guardadas.
- [x] 3.2 Testes da tela: "mostrando N de M" visível nos fatos da travessia e na busca de entidade.
- [x] 3.3 Rodar as suítes e `tsc`. Atualizar o R4 no roadmap.
