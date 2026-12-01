# Tasks

## 1. Janela de observação na COGL e na travessia

- [x] 1.1 Acrescentar `observed_within` (duração ISO 8601) ao salto em `cogl/src/cogl/grammar/pattern.schema.yaml` e em `keywords.yaml`, com descrição e exemplo; regenerar as páginas de referência (`cogl.refdocs`).
- [x] 1.2 Conferir a duração na validação de padrões (uma duração inválida é erro) e converter a duração em `ontology/validate.py` ou num auxiliar da COGL, sem biblioteca nova.
- [x] 1.3 Aplicar a janela em `context/tools.traverse`: com `observed_within` e `at`, a aresta conta se `since <= at` e `until` vazio ou depois de `at - janela`, com o início da janela passado como parâmetro.
- [x] 1.4 Testes:
  - duração inválida recusada pela validação e pelo servidor de linguagem;
  - salto sem janela dá o mesmo resultado;
  - salto com janela pega uma aresta já terminada dentro da janela e deixa de fora uma terminada antes dela.

## 2. Salto lateral nos caminhos

- [x] 2.1 Acrescentar o salto `lateral` ao `CAMINHO-ATAQUE.yaml` (`exposed_compute` e `routed`, `Compute -CONNECTS_TO-> Compute`, `observed_within: P30D`), fazer `image` e `identity` partirem também dele, e criar o grupo de fatos `lateral_findings`.
- [x] 2.2 Em `context/attack_paths.py`:
  - reconstruir as cadeias com o salto lateral, sem laço do recurso consigo mesmo;
  - guardar os alvos de explorabilidade do segundo recurso;
  - manter `flows` e `bytes` na aresta.
- [x] 2.3 Acrescentar o fator `lateral` em `context/attack_paths.yaml` (`direct`, `public_exploit`, `critical`, `none`) e em `score`. O resultado ganha `lateral` e `lateral_exploitable_by`, e o formato compacto da triagem ganha `lateral`.
- [x] 2.4 Testes em `tests/test_attack_paths.py`:
  - o caminho `internet → lb → api-checkout → api-antifraude → api-antifraude-role → db-pagamentos`, lateral, porta 8080 e nota 24;
  - as notas sem salto continuam 80, 60, 60, 11, 11;
  - num horário com a conexão fora da janela, o caminho lateral some;
  - destino externo não vira salto;
  - a triagem do IP do cenário traz o caminho lateral;
  - o caso de teste do padrão continua passando.

## 3. Tela

- [x] 3.1 Na tela de caminhos de ataque (`portal/web/src/screens/AttackPathsScreen.tsx`): o selo "lateral", a aresta `CONNECTS_TO` com a porta, os fluxos e o período, o quinto fator e os achados do segundo recurso. Na triagem, o selo no caminho compacto.
- [x] 3.2 Teste de interface: o caminho lateral aparece com o selo e o fator.

## 4. Documentação e verificação

- [x] 4.1 Atualizar o roteiro (o passo dos caminhos de ataque), a página do padrão na COGL e o R17 no roadmap.
- [x] 4.2 Rodar as suítes (projeto, COGL, `refdocs --check`, validação da ontologia, `tsc`) e conferir o CI.
- [x] 4.3 Medir o tempo dos caminhos no teste de volume (escala 10), antes e depois, e registrar.
