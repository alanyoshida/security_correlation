## MODIFIED Requirements

### Requirement: Salvar cria uma proposta de edição
Salvar uma edição SHALL criar uma proposta pendente da espécie `edit`. A proposta guarda:

- o texto novo de cada arquivo alterado;
- a versão de partida;
- o resumo;
- quem editou, vindo do token;
- como evidência: o diff, os avisos de lint e os defeitos do grafo atual que entram e saem com a edição.

Uma edição com erro de forma ou de significado MUST NOT virar proposta.

Quando a edição parte de um rascunho do assistente de padrões, a evidência SHALL registrar também a origem: o modelo, o identificador da execução e as lacunas apontadas. Quem salva continua sendo o autor. O portal MUST recusar uma origem que não corresponda a uma execução guardada do assistente.

#### Scenario: Edição válida
- **WHEN** o testador acrescenta um atributo a um tipo e salva com um resumo
- **THEN** aparece uma proposta pendente `edt-...` com o diff, a evidência e o testador como autor, e a ontologia vigente não muda

#### Scenario: Edição com erro
- **WHEN** o testador tenta salvar uma ontologia com uma relação que aponta para um tipo inexistente
- **THEN** nenhuma proposta é criada e o editor mostra o erro

#### Scenario: Edição a partir de um rascunho do agente
- **WHEN** o testador salva um padrão aberto a partir de um rascunho do assistente
- **THEN** a proposta `edt-...` tem o testador como autor e, na evidência, o modelo, a execução de origem e as lacunas

#### Scenario: Origem inexistente
- **WHEN** o pedido de salvar indica como origem uma execução que não existe
- **THEN** nenhuma proposta é criada e o portal devolve o erro
