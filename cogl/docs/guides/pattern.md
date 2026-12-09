# Escrever um padrão

Um padrão de investigação diz de onde uma investigação parte e quais caminhos ela percorre no grafo para juntar o contexto de um alerta. O agente de investigação do projeto segue o padrão da técnica do alerta. O arquivo mora em `ontology/patterns/<técnica>.yaml`, com o ID da técnica do MITRE ATT&CK como nome. Todas as palavras estão na [referência do padrão](../reference/pattern.md).

## Um padrão completo

Uma credencial vazou num repositório (técnica T1552.001, credenciais em arquivos). A investigação parte da credencial e quer saber quem ela é, até onde chega e quem avisar. O padrão `ontology/patterns/T1552.001.yaml`:

<!-- check: pattern -->
```yaml
technique: T1552.001
name: Credenciais em arquivos
scenario: Uma chave de acesso aparece num repositório ou num log.
start_type: Credential
accepted_observables: [credential_id]
hops:
  - id: identity
    starts_from: start
    from: Credential
    relationship: AUTHENTICATES_AS
    to: Identity
    question: De qual identidade é a credencial?
  - id: assumable_identities
    starts_from: identity
    from: Identity
    relationship: CAN_ASSUME
    to: Identity
    max_depth: 3
    question: Em quais outras identidades ela consegue se transformar?
  - id: compute
    starts_from: identity
    from: Compute
    relationship: USES_IDENTITY
    to: Identity
    direction: reverse
    question: Quais máquinas e workloads agem com essa identidade?
  - id: reach
    starts_from: [identity, assumable_identities]
    from: Identity
    relationship: ACCESSES
    to: Resource
    question: O que dá para alcançar com a credencial?
  - id: owner
    starts_from: reach
    from: Resource
    relationship: OWNED_BY
    to: Owner
    question: Quem responde pelo que foi alcançado?
facts:
  - id: previous_incidents
    target: start
    from: Incident
    relationship: INVOLVES
    to: Credential
  - id: reach_findings
    target: reach
    from: Finding
    relationship: AFFECTS
    to: Resource
activity:
  - Uso da credencial depois do vazamento, por origem e por serviço.
expected_output:
  - De quem é a credencial e se ela precisa ser revogada.
  - Raio de impacto pelas identidades que ela alcança.
  - Quem avisar, por recurso alcançado.
```

## Partida

[`start_type`](../reference/pattern.md#start_type) é o tipo da ontologia de onde a investigação parte, e [`accepted_observables`](../reference/pattern.md#accepted_observables), os tipos de observável que um alerta pode trazer para começar (texto livre, em snake_case). [`technique`](../reference/pattern.md#technique), [`name`](../reference/pattern.md#name) e [`scenario`](../reference/pattern.md#scenario) identificam o padrão.

## Saltos

[`hops`](../reference/pattern.md#hops) é a lista de saltos, em ordem. Cada salto percorre uma relação do grafo:

- [`id`](../reference/pattern.md#id) é o nome do salto, único no padrão;
- [`starts_from`](../reference/pattern.md#starts_from) diz de onde ele sai: `start` (o nó de partida), o `id` de um salto anterior, ou uma lista de ids anteriores. Um salto não pode partir de um salto que vem depois dele;
- [`from`](../reference/pattern.md#from), [`relationship`](../reference/pattern.md#relationship) e [`to`](../reference/pattern.md#to) são escritos como na ontologia: `from` e `to` têm de ser aceitos pela relação (um tipo mais geral também vale, como `Resource` numa relação que aceita `Compute`);
- [`direction`](../reference/pattern.md#direction) `reverse` percorre a relação ao contrário: em `compute`, a investigação está numa `Identity` e chega aos `Compute` que a usam. O lado de onde o salto sai (`to` no reverso, `from` no normal) tem de ser da mesma linhagem do tipo a que o salto de origem chegou;
- [`max_depth`](../reference/pattern.md#max_depth) limita quantas vezes uma relação que se repete (como `CAN_ASSUME`, ou `CHILD_OF`, declarada `transitive`) é seguida;
- [`observed_within`](../reference/pattern.md#observed_within) é uma janela de observação, uma duração ISO 8601 em dias, horas e minutos (`P30D`, `PT12H`, `P1DT6H`). Sem ela, a aresta só conta se está em vigor no horário pedido. Com ela, conta se foi vista na janela que termina nesse horário: começou até ele e terminou depois do início da janela. Serve para relações que registram observações, como `CONNECTS_TO`: uma conexão que terminou dois minutos antes do alerta não estaria "em vigor", mas foi vista. O salto `lateral` de `CAMINHO-ATAQUE` usa `P30D`;
- [`question`](../reference/pattern.md#question) é a pergunta que o salto responde, em texto livre.

## Fatos

[`facts`](../reference/pattern.md#facts) busca os fatos (achados, incidentes, riscos) das entidades a que um salto chegou. [`target`](../reference/pattern.md#target) é o salto, ou `start`; `from`, `relationship` e `to` são os de uma relação de fatos da ontologia (`storage: facts`), com `to` da mesma linhagem do tipo a que o alvo chegou. Uma relação do grafo em `facts`, ou de fatos em `hops`, é erro. A relação também decide por qual campo do documento a busca filtra: o alvo (`context.target.id`), ou o campo que ela declara com `field`, como o ator de um acesso.

[`within`](../reference/pattern.md#within) limita os fatos a uma janela, uma duração ISO 8601 como em `observed_within`: só contam os fatos com `@timestamp` entre o horário da investigação menos a duração e esse horário. Sem horário, a janela não se aplica. Serve para fatos que são eventos e chegam em volume, como os acessos a dados; achados e incidentes costumam ficar sem janela.

[`activity`](../reference/pattern.md#activity) diz o que procurar nos eventos, e [`expected_output`](../reference/pattern.md#expected_output), o que a investigação precisa responder. Os dois, como as perguntas, são texto livre em qualquer idioma.

## Conferir

```console
$ .venv/bin/cogl validate ontology
```

Os erros mais comuns dizem o salto e o motivo. Com `starts_from: owner` no salto `reach`, que vem antes de `owner`:

```text
error: T1552.001.yaml: hops.reach: starts_from points to a nonexistent or later hop: owner
```

e com `from: Owner` no salto `owner`, que a relação não aceita na origem:

```text
error: T1552.001.yaml: hops.owner: Owner is not allowed in 'from' of OWNED_BY (allowed: Resource, Scope, Image, Repository, Service)
```
