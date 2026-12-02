## Context

Os padrões de investigação são arquivos COGL em `ontology/patterns/`. A ferramenta `traverse` os roda sem código específico, e a `search_facts` busca os fatos de cada salto. Hoje há dois padrões de técnica (`T1071`, `T1078.004`), cinco de triagem e o `CAMINHO-ATAQUE`. O mapa de cobertura (R20) exige que todo padrão com ID de técnica tenha a entrada dela nomeando-o.

Antes da proposta, um rascunho dos cinco padrões rodou sobre os dados sintéticos carregados: todos os saltos e fatos responderam com os dados que já existem.

## Goals / Non-Goals

**Goals:**
- um padrão por técnica, para `T1190`, `T1048`, `T1552.001`, `T1530` e `T1021`, com perguntas, `activity` e `expected_output` em português, como os atuais;
- gabarito calculado pelo gerador, sem usar o código testado, e um caso por padrão;
- o mapa nomeando os padrões.

**Non-Goals:**
- novos dados sintéticos;
- mudar a escolha de padrão da triagem;
- mostrar atributos de aresta na saída do `traverse`.

## Decisions

**1. O início de cada padrão é o que o alerta da técnica costuma nomear.**

| Padrão | Início | Observáveis aceitos | Por quê |
|---|---|---|---|
| `T1190` | `Compute` | `resource_id_or_name`, `alert_scope` | o WAF ou o scanner aponta a aplicação |
| `T1048` | `NetworkAddress` | `ip_with_time`, `network_or_alert_scope` | o alerta de volume vem do fluxo, com IP e hora |
| `T1552.001` | `Repository` | `repository_id_or_name` | o achado de segredo é do repositório |
| `T1530` | `DataStore` | `resource_id_or_name`, `alert_scope` | o alerta de leitura aponta o bucket ou o banco |
| `T1021` | `Compute` | `resource_id_or_name`, `alert_scope` | o alerta nomeia a origem da conexão |

Alternativa: começar todos por recurso. Foi descartada porque o `T1048` perderia o filtro de horário do IP, e o `T1552.001` começaria num recurso que nem sempre é o do alerta.

**2. Janela de um dia nos saltos de fluxo.** `T1048` e `T1021` usam `observed_within: P1D` no `CONNECTS_TO`. Uma conexão curta que terminou minutos antes do alerta (o `flow-0004`, às 03:10:05, para um alerta às 03:12) ficaria de fora sem a janela.

**3. Exposição em dois saltos.** A internet chega ao `Compute` direto (`EXPOSES`) ou por um ponto de entrada (`EntryPoint` `ROUTES_TO` e `EXPOSES` no ponto de entrada). Os dois saltos ficam separados porque `EntryPoint` e `Compute` não têm tipo comum. O `CAMINHO-ATAQUE` faz a mesma coisa.

**4. Potes de ouro pelo `DESIGNATES` ao contrário.** O salto `crown_jewels` parte do alcance (ou do próprio armazenamento, no `T1530`) e diz se o que está em jogo é um pote de ouro, sem recalcular os caminhos de ataque.

**5. Nomes de salto.** Os padrões seguem os nomes já usados:
- `resource`, `identity`, `assumable_identities`, `reach`, `image`, `repository`, `scope`, `business_unit` e `owner`, como nos padrões de triagem;
- `previous_incidents` e `*_findings` nos fatos.

Os nomes novos são estes:
- `entry_point`, `entry_exposure` e `direct_exposure`;
- `destinations`;
- `crown_jewels`;
- `accessors`, `assumers`, `users`, `credentials` e `user_entry_point`;
- `peers` e os `peer_*`.

**6. Gabarito.** `expected_techniques` em `synthetic/generate.py` anda sobre as arestas do próprio gerador, como o `expected_triages`:
- as arestas `USES_IDENTITY` vêm do mapa de identidades;
- as `CONNECTS_TO` vêm dos registros de fluxo, com `holder_at`;
- as `DESIGNATES` vêm da constante `CROWN_JEWELS`.

O resultado vai para `scenario.json` em `techniques`.

**7. Mapa sem reclassificar.** As entradas ganham o padrão em `patterns`. Na `T1190`, na `T1530` e na `T1021`, o novo padrão entra ao lado do `CAMINHO-ATAQUE`. A classificação fica como está, porque ela diz onde está o sinal, não se há padrão.

## Risks / Trade-offs

- **Fatos amplos no `T1552.001`.** Os achados do repositório vêm todos, não só os de segredo, porque os fatos não filtram por título. → O `expected_output` pede para separar os de segredo, e o caso confere a lista inteira.
- **Sobreposição com `T1071` e `CAMINHO-ATAQUE`.** Os dados sintéticos são os mesmos e as respostas se parecem. → Cada padrão responde a uma pergunta diferente: o `T1048` mostra o que pode ter saído, e o `T1021` mostra o vizinho, não o caminho até o pote de ouro.
- **Casos frágeis a mudanças no gerador.** Um achado novo do ruído muda as listas. → É o mesmo risco dos casos atuais: o gerador é determinístico, e os testes comparam com o gabarito.
