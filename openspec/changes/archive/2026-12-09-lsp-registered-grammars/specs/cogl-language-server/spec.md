## ADDED Requirements

### Requirement: Gramáticas extras do projeto
O servidor SHALL aceitar, nas opções de inicialização, uma lista de gramáticas extras, cada uma com o nome do tipo de arquivo, o arquivo da gramática (JSON Schema, caminho absoluto ou relativo à raiz do workspace) e os padrões dos arquivos que ela cobre. Os tipos da COGL MUST vir primeiro: um arquivo que é ontologia, adaptador ou padrão SHALL continuar sendo tratado como tal, mesmo que uma gramática extra o cubra.

#### Scenario: Arquivo coberto por uma gramática extra
- **WHEN** o servidor inicia com a gramática `crown_jewels` para `**/ontology/crown_jewels.yaml` e esse arquivo é aberto
- **THEN** o servidor atende o arquivo com a gramática `crown_jewels`

#### Scenario: Gramática extra que cobre um padrão
- **WHEN** uma gramática extra tem o padrão `**/*.yaml` e um arquivo `patterns/T1078.yaml` é aberto
- **THEN** o arquivo é conferido como padrão da COGL

#### Scenario: Sem gramáticas extras
- **WHEN** o servidor inicia sem a lista
- **THEN** ele atende só os arquivos da COGL, como antes

### Requirement: Forma dos arquivos de uma gramática extra
Num arquivo de uma gramática extra, o servidor SHALL publicar, enquanto se digita, os erros de leitura do YAML (incluindo chave repetida) e os erros de forma da gramática, com a posição e o nome do arquivo antes da mensagem. Ele SHALL oferecer o autocomplete das chaves permitidas no ponto do cursor e a descrição da chave ao passar o mouse. Ele MUST NOT aplicar as conferências de significado, o lint nem o aviso de ontologia ausente.

#### Scenario: Chave desconhecida
- **WHEN** um pote de ouro no `crown_jewels.yaml` tem a chave `dono` em vez de `owner`
- **THEN** o servidor publica um erro de forma na linha da chave, sem esperar o arquivo ser salvo

#### Scenario: Autocomplete das chaves
- **WHEN** o cursor está numa linha nova dentro de um pote de ouro e o autocomplete é pedido
- **THEN** a lista traz as chaves da gramática que ainda faltam, como `reason` e `impact`, com a descrição de cada uma

#### Scenario: Arquivo válido
- **WHEN** o `crown_jewels.yaml` segue a gramática
- **THEN** o servidor publica uma lista vazia de diagnósticos, sem aviso de ontologia

### Requirement: Gramática extra inválida
Uma gramática extra que não existe, não é YAML ou não é um JSON Schema válido SHALL ficar de fora, sem derrubar o servidor nem as outras gramáticas. Cada arquivo que ela cobriria SHALL receber um único aviso na primeira linha, com o nome da gramática e o motivo.

#### Scenario: Arquivo da gramática ausente
- **WHEN** o servidor inicia com uma gramática cujo arquivo não existe, e um arquivo coberto por ela é aberto
- **THEN** o arquivo recebe só o aviso com o nome da gramática e "não encontrado", e os arquivos das outras gramáticas seguem conferidos
