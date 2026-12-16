## 1. Linguagem (COGL)

- [x] 1.1 `adapter.schema.yaml`: `fixed` e `create` na entidade (`field` deixa de ser obrigatório com `fixed`); `until` e `attributes` na regra. Conferir com os testes de gramática da COGL.
- [x] 1.2 `checks.py`:
  - exatamente uma forma por entidade (D1);
  - `fixed` só em tipo com `key: fixed_id`;
  - atributos de `create` existentes e os obrigatórios declarados;
  - `attributes` da regra só com atributos da relação e sem nomes reservados;
  - `until` junto com `summary` recusado.

  Cada recusa com arquivo e nome na mensagem, coberta em `cogl/tests/test_problems.py`.
- [x] 1.3 `keywords.yaml` com as palavras novas, as páginas de referência regeneradas (`python -m cogl.refdocs`) e o guia de adaptadores com um exemplo de exposição. Conferir com a suíte da COGL.

## 2. Carga

- [x] 2.1 `context/adapt.py`:
  - resolução de `fixed`;
  - resolução de `create`, com os atributos, o mapa de valores, a pendência `missing_attribute` e o nó que já existe;
  - `until` e `attributes` da regra nas arestas;
  - `since` em `edge_key`.

  Testes em `tests/test_adapters.py`.
- [x] 2.2 `context/load.py`: os nós criados entram na carga com `source`, e a carga por fonte apaga os nós da fonte que não vieram no lote. Testes de carga completa e por fonte.

## 3. Fontes de exposição sintéticas

- [x] 3.1 Adaptadores `ontology/adapters/cloud_exposure.yaml`, `cspm_exposure.yaml` e `kubernetes_exposure.yaml` (D5), aceitos pelo validador da ontologia.
- [x] 3.2 Gerador: `add_exposure` passa a devolver os documentos das três fontes, gravados com as outras fontes brutas; nada de exposição escrito direto no grafo. Guardar o estado do banco antes e conferir depois da carga nova (D6).
- [x] 3.3 Testes:
  - exposição vinda das fontes, com `source` e `rule`;
  - a exposição encerrada com `until`;
  - o `EntryPoint` com `LOCATED_IN`;
  - a pendência de um destino fora do grafo;
  - os caminhos de ataque com as prioridades 80, 60 e 24.

## 4. Ensaio com o Cartography (fase 2)

- [x] 4.1 `experiments/aws-rehearsal/seed.py`: ALB com listener 443 e security group aberto, instância com IP público e porta 22 aberta; `k8s.yaml`: `Service` `LoadBalancer` e `Ingress` do `api-checkout`. Conferir rodando o Cartography e olhando os nós no Neo4j do ensaio.
- [x] 4.2 `export_exposure.py`: do grafo do Cartography para `cloud_exposure.json` e `kubernetes_exposure.json`, carregados pelos adaptadores da fase 1; os caminhos de ataque partem das exposições semeadas.
- [x] 4.3 `RELATORIO.md` e `ontology/cartography-mapping.md`: os rótulos conferidos e as lacunas (fim de exposição, bucket público fora do Cartography, kind sem IP externo).

## 5. Documentação e verificação

- [x] 5.1 `docs/roteiro-investigacao.md`: de onde vem a exposição; roadmap com o R7 em andamento e o nome da change.
- [x] 5.2 `openspec validate exposure-adapters --strict`, a suíte da COGL e a suíte completa do projeto.

## Workflow follow-up

- Arquivar a change, sincronizar as specs e abrir o PR, quando pedido.
- Com o aval da segurança: o Cartography contra uma conta real.
- Fechamento de exposição pelo histórico de configuração (R23).
