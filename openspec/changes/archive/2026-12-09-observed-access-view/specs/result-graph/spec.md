## ADDED Requirements

### Requirement: Acessos observados no grafo da resposta
No grafo explorável da resposta do agente, o menu de um nó de recurso de dados ou de identidade SHALL ter a ação "Ver acessos observados". Ela traz os acessos observados na janela de 1 dia que termina no instante da sessão, com a proposta da sessão.

O resultado SHALL usar:
- o mesmo estilo e o mesmo detalhe de aresta da tela Grafo;
- o mesmo resumo por marcação e "N de M".

A ação MUST ir direto à API do portal, sem chamar o agente, e MUST NOT mudar o que o agente sabe da sessão.

#### Scenario: Acessos do bucket a partir da resposta
- **WHEN** a resposta do agente mostra o `comprovantes-pagamentos` e a pessoa escolhe "Ver acessos observados" numa sessão às 03:12 do dia do alerta
- **THEN** aparecem as arestas `ACCESSED` da `api-checkout-role` e da `worker-conciliacao-role`, sem nova chamada ao agente

#### Scenario: Nó de fato
- **WHEN** a pessoa abre o menu de um nó de fato
- **THEN** a ação de acessos observados não aparece
