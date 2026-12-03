# pattern-assistant Specification

## Purpose
Rascunha um padrão de investigação a partir de um pedido em texto ou de um relatório de triagem. O agente valida e ensaia o rascunho com ferramentas somente leitura. Uma pessoa revisa o rascunho e o transforma em proposta de edição, que passa pelo teste e pela aprovação de sempre.

## Requirements

### Requirement: Pedido de rascunho
Quem tem o papel testador SHALL poder pedir um rascunho de padrão com:

- um pedido em texto de até 4.000 caracteres;
- opcionalmente, uma triagem guardada;
- opcionalmente, um alerta de exemplo (observável, tipo, horário, rede ou escopo) para o ensaio.

Quando uma triagem é indicada, o agente MUST receber o relatório dela, e o alerta da triagem serve de exemplo se nenhum outro for dado. Sem a chave da API, o assistente aparece desligado, com o motivo.

#### Scenario: Pedido a partir de uma triagem
- **WHEN** o testador pede um padrão para a hipótese sem padrão de uma triagem guardada
- **THEN** o agente recebe o relatório da triagem e ensaia os rascunhos no alerta dela

### Requirement: Ferramentas do assistente
O agente SHALL ter só ferramentas somente leitura:

- listar padrões;
- descrever a ontologia vigente: os tipos, com chave e atributos, e as relações, com origem e destino;
- conferir um rascunho;
- as ferramentas de investigação (resolver, percorrer e buscar fatos), sobre os padrões que existem.

#### Scenario: Vocabulário da ontologia
- **WHEN** o agente pede a descrição da ontologia
- **THEN** recebe os tipos, com chave e atributos, e as relações da ontologia vigente, entre elas `HAS_ADDRESS` e `AUTHENTICATES_AS`

### Requirement: Conferência de um rascunho
A conferência SHALL receber o texto YAML e, se houver, o alerta de exemplo. Ela devolve:

- os erros das mesmas checagens da COGL que o validador aplica à pasta da ontologia;
- os avisos de lint;
- se o ID do padrão é novo ou altera um padrão existente;
- quando não há erro e há um exemplo: o número de entidades que cada salto alcançou e o número de fatos de cada grupo, com até 5 IDs de amostra cada.

A conferência MUST NOT gravar nada na ontologia, nas propostas nem nos bancos.

#### Scenario: Rascunho com relação inexistente
- **WHEN** o agente confere um rascunho com um salto pela relação `TALKS_TO`, que a ontologia não tem
- **THEN** a conferência devolve o erro da COGL para esse salto e não ensaia a travessia

#### Scenario: Rascunho válido ensaiado
- **WHEN** o agente confere uma cópia do `TRIAGEM-IP` com outro ID, usando o alerta do cenário
- **THEN** a conferência não devolve erros, diz que o ID é novo e mostra os mesmos alcances por salto que o `TRIAGEM-IP`

#### Scenario: ID inválido
- **WHEN** o rascunho tem o ID `../ontology`
- **THEN** a conferência devolve o erro de ID fora do formato e nada é lido nem gravado fora da pasta de padrões

### Requirement: Rascunho entregue
O assistente SHALL terminar com um rascunho estruturado:

- o ID do padrão;
- o texto YAML;
- a justificativa;
- as lacunas, separadas em falta de dados e falta de modelo;
- o resultado da última conferência desse mesmo texto.

O portal MUST refazer a conferência sobre o texto entregue e mostrar o resultado dela, não o que o modelo afirmou. Um rascunho com erro MUST ser mostrado com os erros e MUST NOT poder ser salvo sem correção.

#### Scenario: Rascunho entregue sem conferência
- **WHEN** o modelo entrega um texto que não passou por nenhuma conferência
- **THEN** o portal confere o texto e mostra o resultado real ao lado do rascunho

#### Scenario: Lacuna de modelo
- **WHEN** o padrão pedido precisaria de fluxos de rede e a ontologia não tem uma relação para eles
- **THEN** o rascunho vem sem esse salto e lista uma lacuna de modelo que descreve a relação que falta

### Requirement: Rascunho vira proposta só pela mão de uma pessoa
O agente MUST NOT criar propostas, gravar arquivos nem salvar casos. O portal SHALL abrir o rascunho no editor da COGL, num arquivo de padrão novo ou sobre o existente, mostrando a diferença.

Quem tem o papel testador pode ajustar e salvar. Salvar SHALL criar uma proposta de edição pelo caminho normal, com a pessoa como autora, e registrar na evidência a origem do rascunho: o modelo, o identificador da execução e as lacunas.

#### Scenario: Salvar o rascunho
- **WHEN** o testador abre um rascunho válido no editor, ajusta a pergunta de um salto e salva com um resumo
- **THEN** aparece uma proposta pendente `edt-...` com o testador como autor e, na evidência, a origem do rascunho; a ontologia vigente não muda

#### Scenario: Leitor não salva
- **WHEN** uma pessoa só com o papel leitor abre um rascunho
- **THEN** ela vê o rascunho, a conferência e as lacunas, mas não consegue salvar

### Requirement: Execuções do assistente guardadas e auditadas
Cada execução SHALL ser guardada com:

- o pedido;
- a triagem de origem, se houver;
- o rascunho;
- a conferência refeita pelo portal;
- as chamadas de ferramenta;
- o modelo e o uso de tokens;
- quem rodou e o horário.

A execução e as recusas SHALL ir para a auditoria. Os limites MUST ser os mesmos do agente de teste: 15 rodadas e 3 minutos por execução.

#### Scenario: Limite de tempo
- **WHEN** a execução passa de 3 minutos sem entregar rascunho
- **THEN** o portal mostra a execução como incompleta, com o último rascunho conferido, se houver, e as chamadas feitas
