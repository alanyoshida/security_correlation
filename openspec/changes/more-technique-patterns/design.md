## Context

O primeiro lote do R21 escreveu os padrões `T1190`, `T1048`, `T1552.001`, `T1530` e `T1021`, junto com o gabarito em `expected_techniques` (`synthetic/generate.py`), um caso por padrão e o teste do mapa. Este lote repete o mesmo caminho para mais quatro técnicas.

Os dados sintéticos já têm o que esses padrões precisam:

- **Identidades humanas com chave:** `ana.exemplo`, com a chave `AKIASYNTEXEMPLO00001`, lê o `comprovantes-pagamentos`.
- **Uma identidade que outra assume:** a `api-checkout-role` de produção assume a `conciliacao-cross-role`, que lê o `logs-centralizados` em outra conta, a `plataforma-shared`.
- **Identidades de workload com escrita em dados que são pote de ouro:** a `worker-conciliacao-role` escreve no `db-pagamentos` e no `comprovantes-pagamentos`.
- **O `api-checkout` exposto** por um balanceador.

## Goals / Non-Goals

**Goals:**
- um padrão por técnica, para `T1078`, `T1199`, `T1552.005` e `T1485`, com perguntas, `activity` e `expected_output` em português;
- o gabarito calculado pelo gerador e um caso por padrão;
- o mapa nomeando os padrões.

**Non-Goals:**
- dado sintético novo, incluindo o achado de SSRF;
- filtrar o alcance pelo nível de acesso;
- mudar a triagem.

## Decisions

**1. Início de cada padrão.**

| Padrão | Início | Observáveis aceitos | Por quê |
|---|---|---|---|
| `T1078` | `Identity` | `identity_id_or_name`, `alert_scope` | o alerta de login ou de chamada anômala nomeia a conta |
| `T1199` | `Identity` | `identity_id_or_name`, `alert_scope` | o alerta nomeia a role assumida de outra conta |
| `T1552.005` | `Compute` | `resource_id_or_name`, `alert_scope` | o alerta aponta a instância cujos metadados foram lidos, ou a credencial dela usada fora |
| `T1485` | `Identity` | `identity_id_or_name`, `alert_scope` | o alerta de exclusão em massa nomeia quem apagou |

A `T1485` poderia começar no armazenamento, como a `T1530`. Começar na identidade foi a escolha porque a pergunta da destruição é "o que mais ela pode apagar". Quem alcança um bucket já é respondido pela `T1530`.

**2. Alcance a dados pelo tipo de destino.** O salto `data_reach` da `T1485` usa `ACCESSES` com `to: DataStore`. A travessia filtra o destino pelo rótulo, e bancos e buckets carregam o rótulo `DataStore`. Leitura e escrita aparecem juntas: a travessia não filtra pelo atributo `level` da aresta. O `expected_output` pede para separar quem pode escrever.

**3. A `T1199` olha para os dois lados da confiança.**
- Para trás: `assumers` usa `CAN_ASSUME` ao contrário, com profundidade 3, e `assumer_scope` diz de quais contas eles vêm. `assumer_users` lista os recursos que agem com eles, e `assumer_entry_point` e `assumer_exposure` dizem se a internet chega a esses recursos.
- Para frente: `reach` e `reach_scope` mostram o que a identidade alcança e em quais contas.

Uma confiança que cruza contas aparece quando a conta da identidade difere da conta de quem a assume ou da conta do que ela alcança. O padrão mostra as contas, e quem compara é o analista.

**4. A `T1078` junta os dois lados da `TRIAGEM-IDENTIDADE` com a exposição.** Além do que a triagem mostra, o padrão traz:
- quem pode virar a identidade (`assumers`);
- os potes de ouro alcançados (`crown_jewels`);
- se os recursos que agem com ela estão expostos (`user_entry_point`, `user_exposure`).

**5. A `T1552.005` segue o `T1190` até a identidade.** Os saltos de exposição e de código são os mesmos, porque o SSRF é uma falha da aplicação exposta. Depois, o padrão segue para a identidade da instância e as credenciais que autenticam como ela, mais:
- `assumable_identities`, `reach` e `reach_scope` (o alcance fora da conta é o que torna a credencial roubada perigosa);
- `crown_jewels`.

**6. Nomes de salto.** Os nomes já usados se repetem:
- `scope`, `business_unit`, `owner`, `credentials`, `users`, `assumers`, `assumable_identities`, `reach`, `crown_jewels`, `entry_point`, `entry_exposure`, `direct_exposure`, `image`, `repository`, `identity`, `user_entry_point` e `user_exposure`.

Os novos são:
- `reach_scope`;
- `assumer_scope`, `assumer_users`, `assumer_entry_point` e `assumer_exposure`;
- `data_reach`, `data_scope`, `data_business_unit` e `data_owner`.

**7. Gabarito e variações.** `expected_techniques` ganha estas chaves:
- `T1078`, a partir de `ana.exemplo`;
- `T1078_workload`, a partir da `api-checkout-role` de produção. Esta é a que usa os saltos de recurso, de exposição e de transformação.
- `T1199`, a partir da `conciliacao-cross-role`;
- `T1552.005`, a partir do `api-checkout` de produção;
- `T1485`, a partir da `worker-conciliacao-role`.

As funções `walk`, `out` e `into` passam a ser usadas também para trás no `CAN_ASSUME`, como no `T1530`.

**8. Mapa sem reclassificar.** A `T1078` ganha o padrão `T1078` ao lado dos que já tem. A `T1199`, a `T1552.005` e a `T1485` ganham a lista `patterns`. As quatro continuam "só contexto".

## Risks / Trade-offs

- **Sobreposição com a `TRIAGEM-IDENTIDADE` e o `T1190`.** As respostas se parecem. → Cada padrão responde à pergunta da técnica. O cabeçalho de cada arquivo diz em que ele difere do mais próximo.
- **Sem o achado de SSRF, o caso da `T1552.005` não mostra a falha que dá nome à técnica.** → O caso confere o caminho até a identidade e o alcance, e plantar o achado fica registrado no roadmap. Para isso será preciso regravar os casos de `T1190` e `T1552.001`.
- **Alcance de leitura misturado ao de escrita na `T1485`.** → Está documentado no `expected_output`. Filtrar por atributo de aresta é uma mudança no motor de travessia, fora deste lote.
