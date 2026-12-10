# Design: eventos de segurança na investigação, fase 1 com eventos sintéticos (R9)

## Context

A ontologia declara três bases:

- `graph`: o Neo4j;
- `facts`: o Elasticsearch;
- `events`: o Google SecOps, "consultado ao vivo, nunca copiado".

Nenhum tipo usa a terceira base, e nenhum código a consulta.

Os padrões trazem a seção `activity`, que é texto. As ferramentas de investigação estão em `context/toolbox.py`, e cada agente as escolhe pelo nome:

- **agente de investigação:** `TOOL_NAMES` em `portal/api/investigate.py`, com o plano declarado e conferido antes de `run_cypher` e de `search_facts_query`;
- **triagem:** `TRIAGE_SPECS`.

A conferência da resposta só aceita IDs que alguma ferramenta devolveu (`seen`).

Os logs de API da cloud (`ApiCall`) e de acesso a dados (`DataAccess`) já entram como fatos no Elasticsearch, por adaptadores. Esta change não mexe neles. Ela trata do que o SecOps guarda e o projeto não copia: telemetria de host, autenticação e, depois, a busca ampla em qualquer evento.

## Goals / Non-Goals

**Goals:**

- uma ferramenta somente leitura que responde "o que aconteceu com estas entidades nesta janela";
- uma fonte trocável: sintética agora, SecOps depois, sem mudar a ferramenta nem os agentes;
- o modelo nunca escreve a consulta da fonte: ele escolhe entidades, janela e tipos, e o código traduz;
- os eventos do cenário, com um gabarito, para os testes e para o roteiro.

**Non-Goals:**

- a consulta real ao SecOps, as credenciais e o aval da segurança (fase 2);
- a ferramenta no servidor MCP (fase 2, com a mesma auditoria);
- copiar eventos para o Elasticsearch ou criar arestas a partir deles;
- mudar a seção `activity` para uma forma estruturada: ela continua texto, lido pelo modelo;
- atualizar o mapa de cobertura do ATT&CK, que só conta fontes reais.

## Decisions

### D1. Formato UDM nos eventos sintéticos

Os eventos sintéticos usam o formato UDM do SecOps, para que a tradução das entidades (D3) sirva às duas fontes. Cada evento traz:

- `metadata`: `id`, `event_type` (`PROCESS_LAUNCH`, `NETWORK_CONNECTION`, `USER_LOGIN`, `USER_RESOURCE_ACCESS`), `event_timestamp` e `product_name`;
- `principal` e `target`: `user.userid`, `ip`, `hostname`, `resource.name`, `resource.product_object_id` e `asset_id`;
- `network`, `process` e `security_result`, quando cabem.

O ID de cada evento é `EVT-SYNT-<n>`. Todo evento traz `metadata.synthetic: true`.

**Alternativa descartada:** um formato próprio, mais simples. A tradução teria de ser refeita na fase 2.

### D2. Fonte trocável em `context/events.py`

O módulo define `source()`, que devolve a fonte pela variável `EVENTS_SOURCE`:

- **`synthetic`**, o padrão quando `data/synthetic/events.json` existe: lê o arquivo uma vez e filtra em memória;
- **`secops`:** levanta `EventsUnavailable("fonte de eventos não configurada: ...")`;
- **sem arquivo e sem configuração:** levanta o mesmo erro, com o motivo.

A fonte tem um método só, `search(selectors, start, end, types, size)`, que devolve `{events, total}`. Os seletores vêm da tradução (D3). A fonte sintética aplica a mesma semântica que a consulta UDM faria: um seletor casa se algum dos campos tem o valor, e o evento entra se algum seletor casa em `principal` ou `target`.

### D3. Tradução das entidades por tipo

A tradução é uma tabela no código, pelo tipo-base da ontologia (`model.ancestors`):

| Tipo-base | Campos do evento | Valor |
|---|---|---|
| `Identity` | `user.userid`, `user.product_object_id` | o ID da identidade |
| `Credential` | `user.userid`, `user.product_object_id` | o ID de cada identidade dona, pela aresta `AUTHENTICATES_AS` |
| `NetworkAddress` | `ip` | o IP do endereço |
| `Resource` | `asset_id`, `resource.product_object_id`, `resource.name` | o ID do recurso |

A tradução casa pelo ID, nunca pelo nome: o `api-checkout` existe em produção e em desenvolvimento com o mesmo nome, e o evento do outro ambiente seria uma armadilha. Os valores vêm do grafo, numa consulta para as entidades e outra para as donas das credenciais. Um tipo fora da tabela é recusado com o nome do tipo.

**Alternativa descartada:** declarar a tradução na COGL. Seria uma gramática nova para uma fonte só. Fica para quando houver uma segunda fonte de eventos.

### D4. A ferramenta `search_events`

A ferramenta fica na toolbox, com esquema estrito. Os argumentos são:

- `entity_ids`: de 1 a 10;
- `start` e `end`: ISO 8601, com `end` depois de `start` e no máximo 7 dias entre os dois;
- `event_types`: lista opcional, da lista fechada de D1;
- `size`: de 1 a 50.

As recusas, todas antes de consultar a fonte:

- um ID que a sessão não viu (`seen`, como `show_graph`);
- uma janela inválida;
- um tipo de evento desconhecido;
- um tipo de entidade sem tradução.

A resposta traz:

- os eventos em ordem de horário, cada um resumido: `id`, `type`, `time`, `principal`, `target`, `summary`, este feito do processo, da conexão ou do resultado;
- `returned`, `total` e `omitted`;
- a fonte usada (`synthetic` ou `secops`).

Os IDs dos eventos devolvidos entram em `seen`, e a resposta do agente pode citá-los. A auditoria, o tempo limite e o limite de tamanho são os das outras ferramentas.

### D5. Nos agentes

- **Agente de investigação:**
  - `search_events` entra em `TOOL_NAMES` e em `NEEDS_PLAN`;
  - o enum de bases do plano passa a ter `events`;
  - o guia da ontologia diz que a base `events` é consultada só por essa ferramenta, e que a seção `activity` dos padrões diz o que procurar.
- **Triagem:** `search_events` entra em `TRIAGE_SPECS`. As instruções mandam buscar os eventos do recurso, da identidade ou da credencial na janela do alerta, que vai de 2 horas antes a 30 minutos depois, seguindo a seção `activity` do padrão. O relatório cita os eventos na evidência.
- **Sem fonte:** a ferramenta devolve o erro, e o agente diz na resposta que os eventos não estão disponíveis. Isso entra nas lacunas como "dado indisponível", e não como "falta de modelo".

### D6. Eventos do cenário

O gerador ganha `security_events(g, resources, identities)` e `expected_events(...)`.

**Telemetria de host no `api-checkout`, às 03:04 e às 03:05:**

- `PROCESS_LAUNCH` de `curl` para `203.0.113.50`;
- `NETWORK_CONNECTION` para o mesmo destino.

**Autenticação da `ana.exemplo`:**

- `USER_LOGIN` de um IP que ela já usou;
- `USER_LOGIN` de um IP inédito na janela;
- `USER_RESOURCE_ACCESS` ao `comprovantes-pagamentos`.

**Armadilhas:**

- eventos do `api-checkout` dois dias antes;
- eventos do `api-antifraude` na mesma janela.

O gabarito entra em `scenario.json`, no bloco `events`, com os IDs por entidade e janela e os das armadilhas.

## Risks / Trade-offs

- **O formato UDM real pode ter detalhes que o sintético não cobre.** → A tradução fica numa tabela só (D3), e a fase 2 ajusta contra a fonte real antes de ligar.
- **O agente pode gastar chamadas em janelas grandes.** → Limite de 7 dias e de 50 eventos, com o total para ele saber que há mais.
- **O mesmo nome de usuário pode existir em dois provedores.** → A tradução usa o ID e o nome. A fase 2 pode exigir o provedor junto.
- **Eventos sintéticos podem dar a impressão de cobertura.** → O mapa de cobertura não muda, e a documentação diz que a fonte é sintética.
