# Tasks

## 1. Camada de ferramentas compartilhada

- [x] 1.1 Mover a `Toolbox` de `portal/api/agent.py` para `context/toolbox.py`, com as descrições das ferramentas (nome, descrição, esquema JSON com `additionalProperties: false`) como dado, e fazer o agente do portal montar a lista `TOOLS` a partir delas; verificar que `tests/test_portal_agent.py` e `tests/test_portal_cases.py` continuam passando sem mudança de comportamento
- [x] 1.2 Acrescentar `list_patterns` (técnica, nome, tipo de partida, saltos com a pergunta) e os limites de M5 (50 fatos por grupo com `total` e `omitted`, 200 nós por salto, 200 KB por resposta, 500 travessias guardadas); verificar com testes unitários sobre os dados sintéticos que uma busca com mais fatos que o limite devolve o total e o número omitido, e que um identificador de travessia desconhecido dá um erro que pede `traverse`

## 2. Servidor MCP por stdio

- [x] 2.1 Instalar o SDK oficial do MCP para Python na `.venv`, fixar a versão em `portal/requirements.txt` e confirmar com um script curto, registrado na tarefa, como registrar uma ferramenta com esquema próprio e como obter o app ASGI do Streamable HTTP; se o esquema próprio não for aceito, adotar a conferência na entrada de cada ferramenta (design M2)
- [x] 2.2 Escrever o pacote `incident/` (`server.py` e `__main__.py`) com as quatro ferramentas, a partida por stdio, `--proposal`/`INCIDENT_PROPOSAL`, `--workspace`/`PORTAL_WORKSPACE`, a conferência da proposta na partida (M4) e o prazo de 20 s por chamada; verificar com o cliente stdio do SDK que a lista de ferramentas tem só as quatro e que um argumento `proposal` numa chamada é recusado como inválido
- [x] 2.3 Verificar com o cliente stdio do SDK, sobre os dados sintéticos, o cenário do IP completo (os IDs do gabarito em cada salto e nos fatos), o IP ambíguo sem rede (os dois candidatos) e que a contagem do grafo, dos índices e dos arquivos de propostas, casos e ontologia fica igual depois das chamadas
- [x] 2.4 Verificar, na cópia da avaliação da descoberta com a proposta que recria `USES_IDENTITY` em teste, que o servidor sem proposta devolve o salto de identidade vazio e o servidor iniciado com a proposta devolve identidade e alcance do gabarito; e que, com uma proposta de edição que tira o salto de alcance, `list_patterns` e `traverse` deixam de ter esse salto

## 3. Acesso HTTP e auditoria

- [x] 3.1 Implementar a auditoria das chamadas (M6): registro por chamada de ferramenta e por início de sessão, com pessoa, transporte, ferramenta, argumentos resumidos, proposta, resultado e erro, acrescentando `transport` e `proposal` ao mapeamento estrito do `portal-audit` (também no índice existente); verificar com teste de integração num índice de teste que uma chamada de `traverse` por stdio gera o registro com `local:<usuário>` e o padrão
- [x] 3.2 Implementar o modo `--http` em `127.0.0.1:8020` com o middleware de M3 (token pelo `Verifier` do portal, papel testador ou acima, 401 e 403 antes de qualquer mensagem MCP, recusas auditadas); verificar com testes usando tokens assinados no teste que sem token, com token expirado ou de outro emissor dá 401, que o papel leitor dá 403 com registro `refused`, e que o testador lista e chama as ferramentas pelo cliente HTTP do SDK
- [x] 3.3 Acrescentar a configuração `incident-mcp` (modo HTTP) em `.claude/launch.json` e um `.mcp.json.example` para o Claude Code usar o servidor por stdio; verificar que o servidor sobe pela configuração e responde a `list_patterns` com o token de um usuário de teste do Keycloak

## 4. Cliente real e documentação

- [x] 4.1 Escrever `incident/checks.py` (subcomando `claude-code`), que prepara a cópia da avaliação, põe em teste a proposta que recria `USES_IDENTITY`, roda `claude -p` com a pergunta do cenário do IP duas vezes (servidor sem proposta e com a proposta, só as ferramentas deste servidor permitidas) e restaura a carga normal; rodar uma vez e verificar que só a execução com a proposta cita a identidade e o alcance, registrando as respostas resumidas, as chamadas de ferramenta e o uso informado em `docs/incident-mcp.md`
- [x] 4.2 Escrever `docs/incident-mcp.md` com como ligar o servidor no Claude Code e no Claude Desktop (stdio) e por HTTP com token, as ferramentas e o que devolvem, a proposta fixada na partida, os limites, a auditoria e o aviso sobre o envio dos resultados ao LLM do cliente; verificar que os comandos funcionam como escritos e que as suítes do projeto e do `cogl` passam

## Workflow follow-up

- Arquivar a change depois da revisão.
- Antes de ligar o servidor sobre dados reais, obter o aval de segurança sobre o envio dos resultados das ferramentas ao LLM do cliente.
