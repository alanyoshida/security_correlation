# Design

## Context

- **Padrão:** `ontology/patterns/CAMINHO-ATAQUE.yaml` define a forma do caminho. A travessia (`context/tools.traverse`) roda os saltos em ordem, cada um a partir das chegadas dos saltos que ele cita em `starts_from`. Toda aresta é filtrada por `VALID_AT`: `since <= at` e `until` vazio ou depois de `at`.
- **Reconstrução e nota:** `context/attack_paths.rebuild` monta as cadeias a partir do campo `from` das linhas da travessia. `attack_paths` marca a explorabilidade pelos achados do recurso exposto, da imagem e do repositório, e calcula a nota com os pesos de `context/attack_paths.yaml`.
- **Conexões:** os fluxos (R8) viram arestas `CONNECTS_TO` resumidas por origem, destino, porta e protocolo. `since` é o primeiro fluxo e `until` o último. Um destino externo é um `ExternalEndpoint`; um destino interno é o recurso que tinha o endereço no instante do fluxo.
- **Dados sintéticos:**
  - `flow-0004`: o `api-checkout` de produção fala com o `api-antifraude` na porta 8080, de 03:10:00 a 03:10:05, e o alerta é às 03:12;
  - a role `api-antifraude-role` tem leitura no `db-pagamentos`, que é um pote de ouro;
  - o `api-antifraude`, a imagem e o repositório dele não têm achado aberto crítico nem com exploit público.

## Goals / Non-Goals

**Goals:**
- Um salto lateral no padrão, sem código específico de cenário.
- Uma janela de observação declarada no padrão, porque `CONNECTS_TO` é uma observação e não um estado.
- As notas dos caminhos sem salto ficam iguais.

**Non-Goals:**
- Mais de um salto lateral, ou salto a partir do segundo recurso.
- Alcance por regras de security group sem fluxo.
- Movimento lateral por credencial ou identidade compartilhada.
- Salto para `DataStore` por `CONNECTS_TO`, como um banco acessado pela rede. O acesso a dados continua vindo de `ACCESSES`.

## Decisions

**1. Janela de observação como campo do salto (`observed_within`), e não como regra da relação.**
Com o campo, a condição do salto passa a ser `r.since <= $at AND (r.until IS NULL OR r.until > $window_start)`, onde `window_start = at - duração`. O servidor calcula `window_start` e o passa como parâmetro, sem texto montado. O campo é uma duração ISO 8601, conferida pela gramática (padrão `^P(\d+D)?(T(\d+H)?(\d+M)?)?$`, não vazio) e convertida com uma função pequena, sem biblioteca nova.
- *Alternativa:* marcar `CONNECTS_TO` como "observação" na ontologia, e a travessia aplicaria uma janela fixa. Foi descartada porque a janela é uma escolha da investigação: a triagem e os caminhos podem querer janelas diferentes.
- *Alternativa:* alargar `since` e `until` na carga. Foi descartada porque distorce o dado.
- Sem `at`, a janela não se aplica, como hoje o filtro de vigência.

**2. O salto no padrão.**
O padrão ganha o salto `lateral`:
- `starts_from: [exposed_compute, routed]`;
- `from: Compute`, `relationship: CONNECTS_TO`, `to: Compute`;
- `observed_within: P30D`.

Os saltos `image`, `identity` e `facts` passam a partir também de `lateral`, e ganham o grupo de fatos `lateral_findings`. Pelo `to: Compute`, um `ExternalEndpoint` nunca vira salto. Um recurso que fala consigo mesmo é descartado na reconstrução. A janela de 30 dias acompanha a retenção comum dos flow logs e pode mudar por proposta de edição, como o resto do padrão.

**3. Reconstrução.**
Em `rebuild`, cada início (o recurso exposto) gera:
- as cadeias diretas de hoje;
- para cada linha de `lateral` com `from` igual ao recurso exposto, cadeias com um passo a mais (o segundo recurso e a aresta `CONNECTS_TO`), seguindo a identidade, as roles e o alcance do segundo recurso.

A cadeia guarda:
- `lateral: {compute, exploit_targets}`, com os alvos de explorabilidade do segundo recurso (ele, a imagem e o repositório);
- `exploit_targets`, com os alvos do primeiro recurso, como hoje.

`edge_view` passa a manter `flows` e `bytes`.

O `id` do caminho continua sendo a junção dos IDs dos passos, então um caminho lateral nunca colide com um direto.

**4. Nota.**
`attack_paths.yaml` ganha:
```yaml
lateral:
  direct: 1.0           # no lateral step
  public_exploit: 0.9
  critical: 0.7
  none: 0.4             # the second resource has no exploitable finding
```
`score` recebe o fator `lateral`, com `direct` nos caminhos sem salto, e assim as notas atuais não mudam.

No cenário, o caminho lateral tem nota 24: exposição pelo load balancer 1.0, exploit público no `api-checkout` 1.0, impacto alto 1.0, leitura 0.6 e salto sem achado 0.4.

O resultado de cada caminho ganha:
- `lateral: true` ou `false`;
- `lateral_exploitable_by`, com os achados do segundo recurso.

`potential` continua olhando só o primeiro recurso.

**5. Tela, triagem e agente.**
- **Tela:** a de caminhos de ataque mostra um selo "lateral", a aresta `CONNECTS_TO` com a porta, os fluxos e o período, o quinto fator e os achados do segundo recurso.
- **Triagem e agente:** a triagem filtra os caminhos que passam pela entidade do alerta. Um caminho lateral que passa pelo `api-checkout` entra, e um alerta no `api-antifraude` também o encontra. O formato compacto da triagem ganha `lateral`. Nenhuma ferramenta muda de interface.

**6. COGL.**
O campo entra em:
- `pattern.schema.yaml`;
- `keywords.yaml`, com descrição e exemplo, de onde saem as páginas de referência e o hover do servidor de linguagem;
- a conferência de padrões, com a duração inválida como erro.

`cogl.refdocs --check` precisa continuar passando, depois de regenerar as páginas.

## Risks / Trade-offs

- **Mais caminhos:** cada recurso exposto multiplica as cadeias pelo número de vizinhos. Com um salto só e o limite de 200 caminhos, com o total, o custo fica controlado. O teste de volume (escala 10) mede o tempo de antes e de depois.
- **Janela de 30 dias pode trazer conexões antigas:** a tela mostra o período da conexão, e a janela muda por proposta.
- **O peso de `none` (0.4) é uma escolha:** um caminho lateral sem achado no segundo recurso ainda aparece, com nota abaixo dos diretos. Os pesos estão no arquivo e os testes citam os valores esperados.
- **Notas atuais:** o fator `direct: 1.0` mantém 80, 60, 60, 11 e 11, e um teste fixa isso.
