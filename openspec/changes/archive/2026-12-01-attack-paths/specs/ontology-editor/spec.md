## MODIFIED Requirements

### Requirement: Editor com o servidor de linguagem da COGL
O portal SHALL ter um editor para `ontology.yaml`, `patterns/*.yaml` e `crown_jewels.yaml` que use o servidor de linguagem do pacote `cogl`, com diagnósticos, avisos de lint, autocomplete, documentação ao passar o mouse e ir para a definição. O portal MUST NOT reimplementar as regras da linguagem no front. Para `crown_jewels.yaml`, os erros de forma SHALL aparecer no editor, e salvar MUST recusar um arquivo fora da gramática ou que designe um recurso por um ID mal formado.

#### Scenario: Erro enquanto se digita
- **WHEN** a pessoa escreve `storge: graph` num tipo
- **THEN** o editor sublinha `storge` com a mesma mensagem que o validador dá, sugerindo `storage`

#### Scenario: Tipo novo no autocomplete do padrão
- **WHEN** a pessoa acrescenta um tipo na ontologia aberta, sem salvar, e passa para um padrão aberto
- **THEN** o tipo novo aparece no autocomplete do padrão

#### Scenario: Link da documentação
- **WHEN** a pessoa passa o mouse sobre uma palavra da linguagem
- **THEN** o texto mostrado tem um link para a página da referência servida pelo próprio portal

#### Scenario: Pote de ouro com campo faltando
- **WHEN** o testador apaga o motivo de uma declaração em `crown_jewels.yaml` e tenta salvar
- **THEN** o editor mostra o erro e nenhuma proposta é criada
