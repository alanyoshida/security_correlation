# ontology-proposals Specification

## Purpose

Define como uma mudança sugerida pela descoberta é apresentada com evidência, decidida por uma pessoa e, quando aprovada, passa a valer nas cargas e investigações seguintes, com versão e caminho de volta.

## Requirements

### Requirement: Proposta como arquivo com evidência
Cada proposta SHALL ser um arquivo versionável com identificador estável, tipo (mapeamento, regra de relação, relação nova ou edição manual), o diff da ontologia e do adaptador, a taxa ou o suporte, amostras de acerto, contraexemplos e o impacto estimado. Uma proposta de edição manual MUST trazer, no lugar da taxa, das amostras e dos contraexemplos, o texto novo dos arquivos, a versão de partida, os avisos de lint e os defeitos do grafo que entram e saem com a edição.

#### Scenario: Conteúdo mínimo
- **WHEN** a descoberta gera uma proposta de mapeamento
- **THEN** o arquivo traz o identificador, o diff do adaptador, a taxa de casamento, a normalização, até 5 amostras de acerto, até 5 contraexemplos e o impacto estimado

#### Scenario: Identificador estável
- **WHEN** a descoberta roda de novo sobre os mesmos dados
- **THEN** a mesma proposta recebe o mesmo identificador e o arquivo não muda

#### Scenario: Proposta de edição manual
- **WHEN** uma pessoa salva uma edição da ontologia pelo editor do portal
- **THEN** o arquivo da proposta tem a espécie `edit`, o identificador `edt-` seguido do hash do conteúdo, o texto novo dos arquivos, a versão de partida e a evidência da edição, e passa na gramática das propostas

### Requirement: Impacto estimado
Cada proposta SHALL estimar o efeito de ser aprovada: quantos fatos ganham alvo, quantos achados abertos ganham BU, quantas arestas são criadas e quantas pendências são resolvidas. As propostas MUST ser listadas em ordem de impacto.

#### Scenario: Ordem de revisão
- **WHEN** a pessoa lista as propostas pendentes
- **THEN** a de maior número de achados abertos que ganham BU aparece primeiro

### Requirement: Proposta passa no validador antes de ser revisada
Uma proposta SHALL ser marcada como inválida, e não pode ser aprovada, se a ontologia ou o adaptador com o diff aplicado falharem no validador.

#### Scenario: Diff inválido
- **WHEN** o diff de uma proposta cita uma relação com tipo inexistente
- **THEN** a proposta fica marcada como inválida, com o erro do validador, e a aprovação é recusada

### Requirement: Teste isolado de proposta
Uma proposta válida SHALL poder ser posta em teste: as arestas e os fatos que ela criaria são gravados marcados como `in_trial` e com o ID da proposta. As ferramentas de investigação MUST ignorar esses dados por padrão e enxergá-los só quando recebem o ID daquela proposta.

#### Scenario: Investigação com a proposta
- **WHEN** a proposta que recria `USES_IDENTITY` está em teste e a investigação do cenário do IP recebe o ID dela
- **THEN** a investigação encontra a identidade e o alcance do gabarito

#### Scenario: Duas propostas em teste ao mesmo tempo
- **WHEN** duas propostas estão em teste e a investigação recebe o ID de uma delas
- **THEN** a investigação enxerga só os dados em teste dessa proposta

#### Scenario: Teste encerrado
- **WHEN** uma proposta em teste é rejeitada ou o teste é descartado
- **THEN** nenhum dado `in_trial` daquela proposta fica no grafo nem nos índices

### Requirement: Aprovação humana explícita
Só uma pessoa SHALL aprovar ou rejeitar uma proposta, por uma função de biblioteca que exige a identidade de quem decide e que é usada pelo comando e pelo portal. Na aprovação de relação nova, a pessoa MUST informar o nome final da relação. A descoberta MUST NOT aprovar propostas sozinha.

#### Scenario: Aprovação de mapeamento
- **WHEN** a pessoa aprova uma proposta de mapeamento informando sua identidade
- **THEN** o adaptador da fonte recebe o mapeamento e a proposta registra quem aprovou e quando

#### Scenario: Aprovações simultâneas
- **WHEN** duas aprovações chegam ao mesmo tempo
- **THEN** elas são aplicadas uma depois da outra e cada uma gera seu próprio commit

#### Scenario: Relação nova sem nome final
- **WHEN** a pessoa tenta aprovar uma relação nova sem informar o nome final
- **THEN** a aprovação é recusada e nada é alterado

#### Scenario: Rejeição
- **WHEN** a pessoa rejeita uma proposta com um motivo
- **THEN** a proposta fica registrada como rejeitada, com o motivo, e não volta nas próximas descobertas enquanto os dados que a geraram não mudarem

### Requirement: Versão da ontologia
Toda aprovação que altere `ontology.yaml` SHALL subir a versão da ontologia e registrar no histórico a versão, a proposta e quem aprovou.

#### Scenario: Relação nova aprovada
- **WHEN** uma relação nova é aprovada sobre a versão 0.1.0
- **THEN** a ontologia passa para 0.2.0 e o histórico registra a proposta e quem aprovou

#### Scenario: Só o adaptador muda
- **WHEN** a aprovação altera só um adaptador
- **THEN** a versão da ontologia não muda e o adaptador registra a proposta de origem

### Requirement: Commit automático da aprovação
Toda aprovação ou rejeição SHALL gerar um commit no repositório com só os arquivos que ela alterou, tendo quem decidiu como autor e o ID da proposta na mensagem. Se o commit falhar, os arquivos MUST voltar ao estado anterior e a decisão é recusada.

#### Scenario: Commit da aprovação
- **WHEN** uma proposta de mapeamento é aprovada
- **THEN** o último commit tem quem aprovou como autor, o ID da proposta na mensagem e só o adaptador e o arquivo da proposta alterados

#### Scenario: Outros arquivos modificados
- **WHEN** há outros arquivos modificados e não commitados no repositório no momento da aprovação
- **THEN** o commit inclui só os arquivos da aprovação e os outros continuam como estavam

#### Scenario: Falha no commit
- **WHEN** o commit da aprovação falha
- **THEN** a ontologia, o adaptador e a proposta ficam como estavam antes e a aprovação é informada como recusada

### Requirement: Mudança aprovada vale na hora
A aprovação SHALL reprocessar só a fonte afetada no grafo e nos índices, transformando os dados `in_trial` da proposta em definitivos e sem apagar as outras fontes. Depois disso, as ferramentas de investigação MUST enxergar a mudança sem alteração de código.

#### Scenario: Relação redescoberta entra na travessia
- **WHEN** a proposta que recria `USES_IDENTITY` é aprovada
- **THEN** a investigação do cenário do IP, sem informar proposta, volta a encontrar a identidade e o alcance do gabarito

#### Scenario: Fonte nova entra nos fatos
- **WHEN** o mapeamento do campo de ID de uma fonte nova é aprovado
- **THEN** a busca de fatos do cenário inclui os documentos dessa fonte ligados ao recurso

#### Scenario: Outras fontes não são tocadas
- **WHEN** uma proposta da fonte `source_x` é aprovada
- **THEN** as arestas e os fatos das outras fontes continuam com as mesmas contagens

### Requirement: Avaliação contra gabarito
A descoberta SHALL ter um comando de avaliação que, nos dados sintéticos, compara as propostas geradas com o gabarito e informa acertos, propostas falsas e propostas que faltaram.

#### Scenario: Tirar e redescobrir
- **WHEN** a avaliação roda com `USES_IDENTITY` e o mapeamento de `project.name` removidos
- **THEN** as duas mudanças removidas aparecem entre as propostas e o relatório informa o número de propostas falsas

#### Scenario: Armadilhas não viram proposta
- **WHEN** a avaliação roda sobre a fonte com campo de baixa cardinalidade e campo ambíguo
- **THEN** nenhum dos dois gera proposta e os dois aparecem no relatório com o motivo
