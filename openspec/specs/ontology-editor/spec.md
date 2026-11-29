# ontology-editor Specification

## Purpose

Permite editar a ontologia e os padrões no navegador com a mesma ajuda do editor local (erros na hora, autocomplete, documentação ao passar o mouse), sem gravar direto: salvar cria uma proposta de edição, que passa pelo mesmo teste e pela mesma aprovação das propostas da descoberta.

## Requirements

### Requirement: Editor com o servidor de linguagem da COGL
O portal SHALL ter um editor para `ontology.yaml` e `patterns/*.yaml` que use o servidor de linguagem do pacote `cogl`, com diagnósticos, avisos de lint, autocomplete, documentação ao passar o mouse e ir para a definição. O portal MUST NOT reimplementar as regras da linguagem no front.

#### Scenario: Erro enquanto se digita
- **WHEN** a pessoa escreve `storge: graph` num tipo
- **THEN** o editor sublinha `storge` com a mesma mensagem que o validador dá, sugerindo `storage`

#### Scenario: Tipo novo no autocomplete do padrão
- **WHEN** a pessoa acrescenta um tipo na ontologia aberta, sem salvar, e passa para um padrão aberto
- **THEN** o tipo novo aparece no autocomplete do padrão

#### Scenario: Link da documentação
- **WHEN** a pessoa passa o mouse sobre uma palavra da linguagem
- **THEN** o texto mostrado tem um link para a página da referência servida pelo próprio portal

### Requirement: Acesso ao editor por papel
O leitor SHALL abrir o editor só para leitura, com diagnóstico e documentação. Só quem tem o papel testador SHALL poder salvar uma edição como proposta. Os adaptadores MUST abrir só para leitura para todos os papéis.

#### Scenario: Leitor tenta salvar
- **WHEN** uma pessoa só com o papel leitor tenta salvar uma edição
- **THEN** a API responde 403 e nenhuma proposta é criada

#### Scenario: Adaptador só para leitura
- **WHEN** um testador abre um adaptador no editor
- **THEN** o arquivo aparece sem permitir edição, com o aviso de que adaptadores mudam pelas propostas da descoberta

### Requirement: Salvar cria uma proposta de edição
Salvar uma edição SHALL criar uma proposta pendente da espécie `edit`. A proposta guarda o texto novo de cada arquivo alterado, a versão de partida, o resumo, quem editou (vindo do token) e, como evidência, o diff, os avisos de lint e os defeitos do grafo atual que entram e saem com a edição. Uma edição com erro de forma ou de significado MUST NOT virar proposta.

#### Scenario: Edição válida
- **WHEN** o testador acrescenta um atributo a um tipo e salva com um resumo
- **THEN** aparece uma proposta pendente `edt-...` com o diff, a evidência e o testador como autor, e a ontologia vigente não muda

#### Scenario: Edição com erro
- **WHEN** o testador tenta salvar uma ontologia com uma relação que aponta para um tipo inexistente
- **THEN** nenhuma proposta é criada e o editor mostra o erro

### Requirement: Teste e aprovação da proposta de edição
Uma proposta de edição em teste SHALL poder ser escolhida na travessia, nos casos e no agente, que então rodam com a ontologia e os padrões editados. A aprovação MUST seguir o bloqueio por caso falhando, MUST ser recusada se a ontologia vigente mudou desde a versão de partida, e MUST conferir os adaptadores contra a ontologia editada antes de gravar.

#### Scenario: Caso rodado com a edição
- **WHEN** um testador põe em teste uma edição que muda os saltos do padrão T1071 e roda o caso do IP
- **THEN** a comparação mostra os saltos com e sem a edição

#### Scenario: Versão de partida desatualizada
- **WHEN** outra proposta foi aprovada depois que a edição foi salva, e o aprovador tenta aprovar a edição
- **THEN** a aprovação é recusada, nada muda, e o portal pede que a edição seja refeita sobre a versão vigente

#### Scenario: Edição que quebra um adaptador
- **WHEN** a edição remove um tipo que um adaptador usa e o aprovador tenta aprovar
- **THEN** a aprovação é recusada com o erro do adaptador e nada muda

#### Scenario: Edição aprovada
- **WHEN** o aprovador aprova uma edição com os casos passando
- **THEN** os arquivos editados são gravados, a versão da ontologia sobe, o histórico registra a proposta e quem aprovou, e o portal mostra o commit
