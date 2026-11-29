# Design

## Context

A motivação está em `proposal.md`, e os requisitos em `specs/incident-mcp/spec.md`.

O que já existe:

- **Funções de investigação.** `resolve_observable`, `traverse` e `search_facts` ficam em `context/tools.py`. Recebem o grafo e o Elasticsearch, e o parâmetro `proposal`. Os dados em teste só aparecem quando a proposta é informada.
- **Proposta de edição.** `discovery.edit.materialize(workspace, id)` devolve uma cópia da ontologia com a edição aplicada.
- **Agente do portal.** `portal/api/agent.py` tem a classe `Toolbox`, que embrulha essas funções para o agente:
  - fixa a proposta e a ontologia na criação;
  - guarda as travessias por um identificador;
  - devolve resumos dos nós e dos fatos.
- **Acesso e auditoria do portal.**
  - `portal.api.auth.Verifier` valida o token do Keycloak (emissor, audiência, assinatura) e devolve a pessoa com os papéis.
  - `portal.api.audit.Audit` grava no índice `portal-audit`, com mapeamento estrito.

O projeto é Python, usa a `.venv` da raiz, e todos os serviços escutam só em `127.0.0.1`.

## Goals / Non-Goals

**Goals:**

- Uma única implementação das ferramentas, usada pelo agente do portal e pelo servidor MCP.
- Os dois transportes no mesmo processo de código. O que muda entre eles é só como a pessoa é identificada.

**Non-Goals:**

- Escolher a proposta por sessão ou por requisição. Ela é fixada na partida do servidor; para comparar, sobem-se duas instâncias.
- Prompts e recursos MCP. O servidor oferece só ferramentas.
- Notificações, amostragem e outras capacidades MCP iniciadas pelo servidor.

## Decisions

### M1. Camada de ferramentas compartilhada em `context/toolbox.py`

A classe `Toolbox` sai de `portal/api/agent.py` para `context/toolbox.py`, com os mesmos métodos e resumos. Ela ganha:

- `list_patterns`;
- os limites (M5);
- a descrição de cada ferramenta como dado (nome, descrição e esquema JSON).

O portal monta a lista `TOOLS` da API da Anthropic a partir dessas descrições. O servidor MCP registra as mesmas descrições. Assim, um esquema não pode divergir entre os dois.

Alternativa considerada: o servidor MCP importar de `portal.api.agent`. Foi descartada porque faria um servidor de linha de comando depender do pacote da API web.

### M2. SDK oficial do MCP, pacote `incident/`

- **SDK.** O servidor usa o SDK oficial do MCP para Python (`mcp`), com versão fixada em `requirements`.
- **Partida.** O pacote `incident/` tem `server.py`, que monta o servidor com as quatro ferramentas, e `__main__.py`, que escolhe o transporte:
  - `python -m incident`: stdio. É como o Claude Code e o Claude Desktop iniciam o servidor.
  - `python -m incident --http`: Streamable HTTP em `127.0.0.1:8020`.
  - `--proposal ID` (ou `INCIDENT_PROPOSAL`) fixa a proposta.
  - `--workspace DIR` (ou `PORTAL_WORKSPACE`) aponta para uma cópia do projeto, como no portal.
- **Esquemas.** Cada ferramenta é registrada com o esquema de M1, com `additionalProperties: false`. A chamada é conferida contra o esquema antes de rodar: um argumento a mais, como `proposal`, é recusado como argumento inválido.
- **Confirmação do SDK (feita com a versão 2.3.0).** O servidor de baixo nível (`mcp.server.lowlevel.Server`) recebe os tratadores `on_list_tools` e `on_call_tool` e aceita o esquema próprio de cada ferramenta como `input_schema`. Mas ele não confere os argumentos contra o esquema, então a conferência fica na camada de ferramentas (`context.toolbox.check_arguments`), antes de qualquer consulta, como o fallback previsto. O transporte HTTP vem de `Server.streamable_http_app()`, um app Starlette. O tratador recebe a requisição HTTP no contexto (`ctx.request`), e é dali que a auditoria lê a pessoa deixada pelo middleware.

Alternativa considerada: implementar o protocolo à mão sobre JSON-RPC, como foi feito no cliente LSP do portal. Foi descartada porque o MCP tem negociação de versão, sessões e o transporte Streamable HTTP. Manter isso à mão custa mais que a dependência.

### M3. Pessoa e acesso por transporte

**Stdio.** Quem inicia o processo é o próprio cliente MCP na máquina. A pessoa é `local:<usuário do sistema>`, sem login. A confiança é a mesma de quem já pode rodar `python3 -m context.investigate` no terminal.

**HTTP.** O app ASGI do SDK fica atrás de um middleware nosso, que:

- lê `Authorization: Bearer`;
- valida o token com o mesmo `Verifier` do portal (emissor, audiência `portal-web`, assinatura pelo JWKS);
- exige o papel testador ou acima;
- responde 401 ou 403 antes de qualquer mensagem MCP chegar ao servidor;
- guarda a pessoa no contexto da requisição, onde a auditoria a lê.

O servidor escuta só em `127.0.0.1`. O papel mínimo é testador porque a investigação livre envia dados a um LLM do lado do cliente, e é o mesmo papel exigido para rodar o agente no portal.

Alternativa considerada: usar o suporte de autorização OAuth do próprio SDK (servidor de recursos com metadados). Foi deixada para quando houver SSO real. No spike, o middleware reaproveita o `Verifier` já testado e não depende da API de autorização do SDK, que muda entre versões.

### M4. Proposta fixada na partida

A proposta é lida uma vez, na partida, e entra em todas as `Toolbox` criadas pelo servidor. Antes de aceitar conexões, o servidor confere:

- se a proposta existe;
- se é de edição: nesse caso, a ontologia usada é a cópia de `discovery.edit.materialize`;
- se está em teste: senão, avisa no log que os dados em teste não existem.

Nenhum esquema de ferramenta tem campo de proposta.

### M5. Limites

| Limite | Valor |
|---|---|
| Itens por grupo de fatos | 50. A resposta traz `total` e `omitted`. |
| Nós por salto | 200 |
| Tamanho da resposta serializada | 200 KB. Passou disso, a resposta é cortada com aviso. |
| Tempo por chamada | 20 s, com a consulta rodando numa thread com prazo |
| Travessias guardadas | as 500 mais recentes, por processo, com identificadores aleatórios |

A consulta ao Neo4j continua pela API HTTP do projeto, que não aceita cancelar. Por isso o tempo é um limite da resposta: quando o prazo passa, o cliente recebe o erro e a thread termina em segundo plano.

A ferramenta que falha devolve resultado de erro, com a mensagem, e a sessão continua.

### M6. Auditoria

Cada chamada grava um registro no `portal-audit`, com `action: mcp_tool`, `target` com o nome da ferramenta, `params` resumidos (o tamanho do texto cortado como no portal), `result` e `detail` com o erro. O mapeamento estrito do índice ganha dois campos:

- `transport` (`stdio` ou `http`);
- `proposal`, a proposta fixada.

Também são gravados o início de cada sessão (`mcp_session`) e as recusas do middleware HTTP. O que o cliente faz com as respostas (o texto do LLM) não passa pelo servidor e não é registrado.

### M7. Verificação com cliente real

- **Testes automáticos.** Usam o cliente do próprio SDK:
  - por stdio, iniciando `python -m incident`;
  - por HTTP, com tokens assinados no teste, como em `tests/portal_support.py`.
- **Cliente real.** É o Claude Code em modo não interativo (`claude -p`), com o servidor declarado num `.mcp.json` só para a verificação. Ele recebe a pergunta do cenário do IP e só as ferramentas deste servidor.
- **Comparação.** Roda duas vezes sobre a cópia da avaliação da descoberta: com o servidor sem proposta e com a proposta que recria `USES_IDENTITY`. É o mesmo arranjo da tarefa 5.5 do portal.

O resultado vai para `docs/incident-mcp.md`.

## Risks / Trade-offs

- **[O cliente MCP envia os resultados ao seu LLM]** → No spike, só dados sintéticos. A documentação e a resposta de `list_patterns` dizem isso. Com dados reais, o servidor só é ligado depois do aval de segurança, como o agente do portal.
- **[Stdio não autentica]** → O servidor só lê. A pessoa registrada é o usuário do sistema, o mesmo que já pode rodar a investigação pelo terminal.
- **[Consulta longa continua no banco depois do prazo]** → As consultas do padrão são limitadas pelos saltos, e o prazo protege o cliente. Se virar problema, as ferramentas podem trocar para o driver oficial com `timeout`, como o Cypher do portal.
- **[Proposta errada fixada na partida]** → O servidor confere a proposta antes de aceitar conexões, e a proposta vai em cada registro de auditoria.
- **[Mudança na API do SDK do MCP]** → Versão fixada e a primeira tarefa confirma a API. O middleware de autenticação não depende do SDK.
- **[Verificação com o Claude Code gasta da conta do usuário]** → É uma execução por modo, registrada com o uso de tokens, e só roda quando a pessoa chama o script.

## Migration Plan

1. Mover a `Toolbox` para `context/toolbox.py` e manter o agente do portal passando nos testes, sem mudar o comportamento.
2. Subir o servidor por stdio e depois por HTTP.
3. Para voltar atrás, basta remover o pacote `incident/`. O portal continua igual.
