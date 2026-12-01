# Tasks

## 1. Ontologia e dados

- [x] 1.1 Acrescentar à ontologia:
  - o tipo `ExternalEndpoint` (`value`, `kind`);
  - o tipo de fato `NetworkFlow` (`storage: facts`, `index: flows`);
  - as relações `CONNECTS_TO` (de `[Resource, ExternalEndpoint]` para `[Resource, ExternalEndpoint]`, com `port`, `protocol`, `bytes` e `flows`) e `FLOWS_FROM` (de `NetworkFlow` para `Resource`, nos fatos).

  Depois, validar.
- [x] 1.2 Gerar `raw/vpc_flow.json` no `synthetic/generate.py`:
  - o C2 do cenário;
  - fluxos internos normais;
  - a armadilha do IP em outro horário;
  - um fluxo sem dono;
  - a resposta esperada no `scenario.json`.

## 2. Carga

- [x] 2.1 Criar `context/flows.py`:
  - a resolução da origem e do destino pelo IP, pela rede e pelo instante;
  - os fatos `NetworkFlow`;
  - os nós `ExternalEndpoint`;
  - as arestas `CONNECTS_TO` resumidas;
  - a contagem dos fluxos sem dono.
- [x] 2.2 Chamar a etapa em `context/load.py` (carga completa e `--source vpc_flow`) e incluir os números no resumo.
- [x] 2.3 Testes:
  - o fato do C2 com o `api-checkout` como alvo;
  - a armadilha ligada ao `api-antifraude`;
  - o fluxo sem dono contado;
  - a aresta resumida com a contagem, os bytes e a vigência;
  - a carga consistente.

## 3. Padrões e agente

- [x] 3.1 Acrescentar o salto `connections` e o grupo `flows` a `TRIAGEM-IP` e `TRIAGEM-RECURSO`, e atualizar os testes que comparam os saltos desses padrões.
- [x] 3.2 Aceitar o índice `flows` em `search_facts_query` e citar os campos dos fluxos na descrição da ferramenta.
- [x] 3.3 Testes: a triagem alcança o destino externo, e a busca de fluxos do agente traz o total.

## 4. Documentação e verificação

- [x] 4.1 Atualizar o roteiro (os conceitos, a triagem e o agente) e o R8 no roadmap. Registrar no roadmap o movimento lateral nos caminhos e a resolução temporal nos adaptadores da COGL.
- [ ] 4.2 Rodar as suítes e conferir o CI.
