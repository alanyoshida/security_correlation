# Proposal

## Why

O agente de investigação (fase 1 do R16) já responde perguntas livres, mas faz tudo sozinho:
- a triagem que um alerta pede ele refaz a mão, sem a conferência e o formato da triagem;
- quando falta um padrão, ele só sugere, em texto;
- uma consulta difícil ocupa as rodadas da conversa inteira.

Os especialistas já existem no portal: o assistente de triagem e o assistente de padrões. Falta um especialista em consultas. Esta é a fase 2 do R16: o agente de investigação delega a eles as tarefas especializadas e continua a conversa com o resultado.

## What Changes

- **Três ferramentas de delegação** no agente de investigação. Cada uma roda um especialista com as próprias ferramentas, o próprio prompt e os próprios limites, e devolve um resultado estruturado:
  - `delegate_triage(alert, description)`: o assistente de triagem que já existe, com o relatório conferido (citações, próximo padrão, lacunas e caminhos de ataque).
  - `delegate_pattern(request)`: o assistente de padrões que já existe. Ele devolve o rascunho conferido pelo servidor e as lacunas. O rascunho fica guardado como execução do assistente, e a pessoa pode abri-lo no editor a partir da conversa e salvá-lo como proposta; o agente nunca salva.
  - `delegate_query(question)`: um especialista novo em consultas. Ele escreve Cypher e buscas no Elasticsearch a partir da ontologia, roda, lê os erros e corrige, e devolve o resultado com as consultas que funcionaram e os totais.
- **Um nível só:** os especialistas não delegam.
- **Orçamento total por mensagem:** o tempo e os tokens dos especialistas contam no orçamento da mensagem e da sessão. O limite de tempo da mensagem passa a 6 minutos, e cada delegação vai até 2,5 minutos e 10 rodadas.
- **Conferência:** o que os especialistas devolvem das ferramentas deles conta como visto na sessão, para o agente poder citar e mostrar no grafo. O texto escrito por um especialista não conta: só o que veio dos bancos.
- **Na tela:** cada delegação aparece na resposta com o especialista, o pedido, o resultado resumido, as consultas e as chamadas de ferramenta dele. Um rascunho de padrão traz o botão "Abrir no editor".

Fora do escopo:
- fontes externas por MCP (fase 3);
- delegar a agentes fora do portal;
- especialistas que escrevem.

## Capabilities

### New Capabilities

Nenhuma.

### Modified Capabilities

- `investigation-agent`: ganha a delegação a especialistas, o orçamento total e a conferência do que vem deles.

## Impact

- **`portal/api/investigate.py`:** as ferramentas de delegação, o orçamento e o registro das delegações na mensagem.
- **`portal/api/assistants.py`:** a triagem e o assistente de padrões passam a poder rodar a partir de outro agente, reaproveitando o mesmo código dos endpoints.
- **Prompt novo:** o do especialista em consultas.
- **Web:** a seção de delegações na resposta e o botão "Abrir no editor" para um rascunho.
- **Custo:** uma mensagem pode chamar até três especialistas, e cada um tem o próprio custo de tokens. O teto de tokens da sessão conta tudo.
- **Testes:** com o cliente falso para os três fluxos, o orçamento e a conferência, e uma verificação manual com o modelo real.
