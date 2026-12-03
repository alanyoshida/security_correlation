## ADDED Requirements

### Requirement: Delegação a especialistas
O agente de investigação SHALL poder delegar a três especialistas: a triagem de um alerta, o rascunho de um padrão e uma consulta difícil. Cada especialista SHALL rodar com as próprias ferramentas somente leitura, o próprio prompt e os próprios limites, e devolver um resultado estruturado ao agente. Um especialista MUST NOT delegar.

#### Scenario: Triagem delegada
- **WHEN** a pessoa pergunta "esse IP 10.20.3.17 na vpc-pagamentos-prod é perigoso?" no horário do alerta
- **THEN** o agente delega a triagem, recebe o relatório com as hipóteses, as citações conferidas e os caminhos de ataque, e responde a partir dele

#### Scenario: Consulta delegada
- **WHEN** a pessoa pergunta quantos achados críticos abertos existem por unidade de negócio
- **THEN** o especialista em consultas devolve os números com as consultas que usou e os totais, e a resposta mostra as consultas

### Requirement: Rascunho de padrão pela conversa
Quando o agente delega um rascunho de padrão, o rascunho SHALL ficar guardado como execução do assistente de padrões, com a conferência do servidor. A resposta SHALL oferecer "Abrir no editor" para um rascunho sem erros. O agente MUST NOT salvar o rascunho: só a pessoa, no editor, cria a proposta.

#### Scenario: Pedido de padrão na conversa
- **WHEN** a pessoa pede "crie um padrão para investigar exfiltração a partir de um bucket"
- **THEN** a resposta traz o rascunho, a conferência e as lacunas, e o botão "Abrir no editor" leva ao editor com a origem do rascunho

### Requirement: Orçamento total da mensagem
O tempo e os tokens dos especialistas SHALL contar no orçamento da mensagem e no teto de tokens da sessão. Cada mensagem SHALL ter até 6 minutos, e cada delegação até 2,5 minutos e 10 rodadas. Uma delegação que passa do limite MUST voltar ao agente como incompleta, com o motivo, e a mensagem continua.

#### Scenario: Especialista no limite
- **WHEN** o especialista em consultas atinge as 10 rodadas sem entregar
- **THEN** o agente recebe a delegação como incompleta, com as consultas que o especialista já rodou, e responde com o que tem

### Requirement: Conferência do que vem dos especialistas
O que as ferramentas de um especialista devolveram SHALL contar como visto na sessão, para o agente citar e mostrar no grafo. O texto escrito por um especialista MUST NOT contar como evidência.

#### Scenario: ID que só o especialista viu
- **WHEN** o especialista de triagem encontrou um achado pela ferramenta de fatos, e o agente o cita na resposta
- **THEN** a citação é comprovada

#### Scenario: ID que só aparece no texto do especialista
- **WHEN** o relatório do especialista menciona um ID que nenhuma ferramenta devolveu, e o agente o cita
- **THEN** a citação aparece como não comprovada

### Requirement: Delegações visíveis
Cada delegação SHALL aparecer na resposta com o especialista, o pedido, o resultado resumido, o estado (entregue ou incompleta), as consultas e as chamadas de ferramenta dele, e o tempo e os tokens que gastou.

#### Scenario: Ver o que o especialista fez
- **WHEN** a pessoa abre a delegação de consulta numa resposta
- **THEN** vê as consultas que o especialista rodou, com "N de M" quando cortadas, e as chamadas de ferramenta dele
