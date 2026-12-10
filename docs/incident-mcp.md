# Servidor MCP de investigação de incidentes

Dá a qualquer cliente MCP (Claude Code, Claude Desktop ou outro agente) as ferramentas de investigação do grafo de contexto, todas somente leitura. O plano está em `openspec/changes/incident-mcp-server/`.

## Ferramentas

| Ferramenta | Argumentos | Devolve |
|---|---|---|
| `list_patterns` | nenhum | os padrões de investigação (técnicas ATT&CK), cada um com o tipo de partida e os saltos, com a pergunta de cada salto |
| `resolve_observable` | `type`, `value`, `at`, `network`, `scope` | os candidatos do observável; um IP pode existir em mais de uma rede, e cada candidato traz a rede e o escopo |
| `traverse` | `pattern`, `start`, `at` | os saltos em ordem, com as entidades alcançadas, e um `traversal_id` |
| `search_facts` | `pattern`, `traversal_id` | os achados, riscos e incidentes de uma travessia, agrupados como o padrão define |
| `attack_paths` | `entity_ids`, `at` e, opcional, `crown_jewel` | os caminhos da internet até os potes de ouro que passam pelas entidades, em ordem de prioridade, com os passos, os achados que os tornam exploráveis e os fatores; com `entity_ids: null`, os de maior prioridade. No máximo 10, com o total |
| `crown_jewel_suggestions` | `at`, `limit` | os bancos e buckets sem pote de ouro que parecem um, com os sinais e a evidência de cada um. De 1 a 20 (10 quando `null`), com o total. Não cria proposta |

**A triagem** de um observável não tem ferramenta própria. O cliente escolhe em `list_patterns` o padrão `TRIAGEM-*` do tipo do observável (IP, recurso, identidade, credencial ou imagem) e o percorre com `traverse`, como qualquer padrão. As instruções do servidor dizem isso ao cliente. O assistente de triagem do portal não entra no MCP, porque ele chama um modelo de linguagem, e este servidor não chama nenhum.

As ferramentas de investigação, com os mesmos esquemas, servem também aos agentes do portal. Cada agente escolhe as suas pelo nome, e o código fica em `context/toolbox.py`.

Os esquemas recusam argumentos desconhecidos. Um argumento a mais, como `proposal`, devolve erro e nada é consultado.

## Ligar no Claude Code (stdio)

O Claude Code inicia o servidor como processo. Não há login: a pessoa registrada na auditoria é `local:<usuário do sistema>`.

Copie o exemplo para a raiz do projeto e abra o Claude Code ali:

```bash
cp .mcp.json.example .mcp.json
```

O servidor aparece como `context-graph-incident`. Na primeira vez, o Claude Code pede para aprovar o servidor do projeto.

No `.mcp.json`, as variáveis vazias usam o projeto e os dados definitivos. Para comparar com uma proposta em teste, preencha `INCIDENT_PROPOSAL` com o ID dela.

Também dá para registrar o servidor pela linha de comando:

```bash
claude mcp add context-graph-incident -e PYTHONPATH="$PWD" -- "$PWD/.venv/bin/python" -m incident
```

O `PYTHONPATH` é necessário porque o cliente não garante iniciar o processo na pasta do projeto. Sem ele, o servidor aparece como `failed` e o modelo fica sem as ferramentas.

## Ligar no Claude Desktop (stdio)

No arquivo de configuração do Claude Desktop (`claude_desktop_config.json`), acrescente o servidor com caminhos absolutos:

```json
{
  "mcpServers": {
    "context-graph-incident": {
      "command": "/caminho/do/projeto/.venv/bin/python",
      "args": ["-m", "incident"],
      "env": {"PYTHONPATH": "/caminho/do/projeto"}
    }
  }
}
```

## Ligar por HTTP

O modo HTTP (Streamable HTTP) escuta só em `127.0.0.1`:

```bash
.venv/bin/python -m incident --http --port 8020
```

No app do Claude, a configuração `incident-mcp` de `.claude/launch.json` faz o mesmo.

O endereço é `http://127.0.0.1:8020/mcp`. Cada requisição precisa do cabeçalho `Authorization: Bearer <token>`, com um token do Keycloak do portal (realm `context-graph`, audiência `portal-web`) e o papel testador ou acima.

| Situação | Resposta |
|---|---|
| Sem token, token expirado ou de outro emissor | 401 |
| Papel leitor | 403 |

As recusas também vão para a auditoria.

Para conferir o servidor com o token do usuário de teste `tester`:

```bash
.venv/bin/python -m incident.checks http
```

## Proposta fixada na partida

Quem sobe o servidor escolhe a proposta, com `--proposal ID` ou `INCIDENT_PROPOSAL`. Com ela, as ferramentas enxergam:

- os dados em teste da proposta;
- ou, numa proposta de edição, a ontologia editada. Isso inclui os potes de ouro: um recurso declarado no `crown_jewels.yaml` da edição sai das sugestões, e os caminhos passam a ir até ele.

Sem ela, as ferramentas enxergam só os dados definitivos. O cliente não escolhe a proposta.

Antes de aceitar conexões, o servidor confere a proposta. Se ela não existe, o servidor para com erro. Se não está em teste, ele avisa no log.

`--workspace DIR` ou `PORTAL_WORKSPACE` apontam para uma cópia do projeto, como no portal.

## Limites

| Limite | Valor |
|---|---|
| Fatos por grupo | 50. A resposta traz `truncated` com o total e quantos ficaram de fora. |
| Nós por salto | 200, com `total` e `omitted` |
| Tamanho de uma resposta | 200 KB. Passou disso, as listas mais longas são cortadas e a resposta diz onde (`cut_for_size`). |
| Tempo por chamada | 20 s. Passou disso, a chamada devolve um erro com o limite. |
| Travessias guardadas | as 500 mais recentes |

Um erro numa chamada volta como resultado de erro da ferramenta, e a sessão continua aberta.

## Auditoria

Cada registro vai para o índice `portal-audit`, o mesmo do portal. Ele traz:

- `person`: o usuário do token no HTTP, ou `local:<usuário>` no stdio;
- `transport`;
- `proposal`, a proposta fixada;
- os argumentos resumidos;
- o resultado e o horário.

São registrados:

| Evento | `action` |
|---|---|
| Chamada de ferramenta | `mcp_tool` |
| Início de cada sessão | `mcp_session` |
| Requisição HTTP recusada | `mcp_http` |

O texto que o modelo do cliente produz não passa pelo servidor e não é registrado.

## Envio de dados para fora

O servidor não chama nenhum LLM. **Mas o cliente MCP envia o resultado das ferramentas ao seu próprio modelo:** IDs, nomes, achados, riscos e incidentes do grafo e do Elasticsearch.

No spike os dados são sintéticos. **Com dados reais, o servidor só pode ser ligado depois do aval de segurança.**

## Testes

| Comando | O que cobre |
|---|---|
| `.venv/bin/python -m unittest tests.test_toolbox` | os esquemas, os limites e os erros das ferramentas |
| `.venv/bin/python -m unittest tests.test_incident_mcp` | o servidor por stdio com o cliente do SDK: o cenário do IP, o IP ambíguo, nada escrito, a auditoria, a proposta de edição, e a proposta que recria `USES_IDENTITY` (este último recarrega os bancos a partir da cópia da avaliação e restaura a carga) |
| `.venv/bin/python -m unittest tests.test_incident_http` | o modo HTTP com tokens assinados no teste: 401, 403 e o uso das ferramentas |
| `.venv/bin/python -m incident.checks claude-code` | o Claude Code de verdade investigando o cenário do IP, sem e com a proposta (ver abaixo) |

## Verificação com o Claude Code

Rodada em 29/11/2026 com `.venv/bin/python -m incident.checks claude-code`. O teste usou o Claude Code 2.1.332 em modo não interativo (`claude -p`) com as opções:

- `--strict-mcp-config`: só este servidor MCP;
- `--tools ""`: nenhuma ferramenta própria do Claude Code;
- `--allowedTools`: só as quatro ferramentas que o servidor tinha então.

Os bancos foram carregados da cópia da avaliação da descoberta, que não tem `USES_IDENTITY`, com a proposta que recria a relação em teste. A pergunta foi a mesma nas duas execuções: o alerta do IP `10.20.3.17` às 03:12 de 20/11/2026 na `vpc-pagamentos-prod`. Depois da verificação, a carga normal foi restaurada.

| | Servidor sem proposta | Servidor com a proposta |
|---|---|---|
| Ferramentas chamadas | `list_patterns`, `resolve_observable`, `traverse`, `search_facts` | as mesmas |
| Turnos / tempo | 5 / 24 s | 5 / 26 s |
| Tokens de saída | 2.274 | 2.812 |
| Custo informado pelo Claude Code | US$ 0,063 | US$ 0,072 |
| Identidade (`api-checkout-role`) | não citada; a resposta diz que o grafo não devolveu identidade | citada, com a role que ela pode assumir |
| Alcance | não citado (`logs-centralizados` aparece só como alvo do incidente anterior) | `db-pagamentos`, `comprovantes-pagamentos` e `logs-centralizados`, cada um com o seu achado |

As duas respostas identificaram o workload, o cluster, a conta, a imagem, o repositório, a BU, o dono, os achados, os riscos e o incidente anterior. A resposta com a proposta acrescentou a tabela do alcance e pôs o bucket de comprovantes, que tem um achado crítico, entre as primeiras ações. As duas disseram que as ferramentas não devolvem o destino suspeito nem o volume de tráfego.

**O que apareceu na primeira tentativa.** O Claude Code não inicia o processo na pasta do projeto, mesmo com `cwd` na configuração. Sem `PYTHONPATH`, o `python -m incident` não acha o pacote, o servidor aparece como `failed`, e o modelo responde que não tem ferramentas.

Foi o que aconteceu nas duas execuções da primeira tentativa. O modelo não inventou dados e pediu para conectar o servidor. Por isso a configuração de exemplo e este guia passaram a definir o `PYTHONPATH`.

