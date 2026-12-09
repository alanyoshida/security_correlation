# cogl-language-server Specification

## Purpose

Ajuda quem escreve arquivos da COGL enquanto digita: aponta erros na hora, completa palavras e nomes, mostra o que cada termo significa e leva à definição de tipos e relações.

## Requirements

### Requirement: Arquivos atendidos e ontologia de referência
O servidor SHALL atender o arquivo da ontologia, os adaptadores e os padrões, reconhecidos pelo nome e pela pasta (`ontology.yaml`, `adapters/*.yaml`, `patterns/*.yaml`). Para adaptadores e padrões, SHALL usar como referência a ontologia da mesma pasta de ontologia; se o arquivo da ontologia estiver aberto com mudanças não salvas, SHALL usar o texto aberto.

#### Scenario: Adaptador usa a ontologia da pasta
- **WHEN** um adaptador em `ontology/adapters/` é aberto
- **THEN** os tipos e relações sugeridos e conferidos são os de `ontology/ontology.yaml`

#### Scenario: Tipo novo ainda não salvo
- **WHEN** a pessoa acrescenta um tipo na ontologia aberta, sem salvar, e passa para um padrão aberto
- **THEN** o tipo novo já aparece no autocomplete do padrão

#### Scenario: Arquivo YAML que não é da COGL
- **WHEN** um arquivo YAML fora dessas pastas é aberto
- **THEN** o servidor não acusa nada nele

### Requirement: Diagnósticos enquanto se digita
O servidor SHALL publicar os erros das duas camadas, forma e significado, a cada mudança do texto, com até 300 ms de espera depois da última tecla. Cada erro SHALL ter a posição da chave ou do valor envolvido e a mesma mensagem do validador. Um YAML que não pode ser lido SHALL gerar um erro na linha do problema, sem apagar a ajuda nas demais linhas.

#### Scenario: Palavra digitada errado
- **WHEN** a pessoa escreve `storge: graph` num tipo
- **THEN** a chave `storge` é sublinhada com a mensagem que sugere `storage`

#### Scenario: Referência a tipo inexistente
- **WHEN** uma relação cita em `from` um tipo que não existe
- **THEN** o nome do tipo é sublinhado com a mensagem do validador

#### Scenario: YAML incompleto no meio da digitação
- **WHEN** a pessoa está no meio de uma linha que ainda não é YAML válido
- **THEN** o erro de leitura aparece nessa linha, e o autocomplete continua funcionando nela

#### Scenario: Correção some na hora
- **WHEN** a pessoa corrige o erro
- **THEN** o sublinhado desaparece sem salvar o arquivo

### Requirement: Avisos de estilo (lint)
O servidor SHALL publicar como avisos, sem bloquear a validação, os problemas que não são erros: tipo, relação ou lista sem `description`; lista de valores declarada e nunca usada; relação acrescentada abaixo do marcador de aprovação sem `proposal`. A convenção de nomes (CamelCase para tipos, MAIÚSCULAS_COM_SUBLINHADO para relações) não é aviso, porque a gramática já recusa outros nomes.

#### Scenario: Lista sem uso
- **WHEN** uma lista em `enums` não aparece em nenhum `range`
- **THEN** o nome da lista recebe um aviso

#### Scenario: Aviso não bloqueia
- **WHEN** o arquivo só tem avisos
- **THEN** `cogl validate` sai com zero

### Requirement: Autocomplete das palavras da linguagem
O servidor SHALL sugerir as chaves aceitas na posição do cursor, de acordo com a gramática, sem repetir as que já estão no mesmo bloco, cada sugestão com a descrição da gramática.

#### Scenario: Chaves de um tipo
- **WHEN** o cursor está numa linha nova dentro de um tipo
- **THEN** as sugestões incluem `is_a`, `abstract`, `attributes`, `rules`, e não incluem chaves que já estão no tipo

#### Scenario: Chaves de um salto
- **WHEN** o cursor está numa linha nova dentro de um salto de um padrão
- **THEN** as sugestões são as chaves do salto, como `starts_from`, `relationship` e `direction`

### Requirement: Autocomplete de valores fixos
Onde a gramática declara uma lista fechada de valores ou um booleano, o servidor SHALL sugerir esses valores.

#### Scenario: Armazenamento
- **WHEN** o cursor está depois de `storage: `
- **THEN** as sugestões são `graph`, `facts` e `events`

#### Scenario: Normalização de um adaptador
- **WHEN** o cursor está no `value` de uma `normalization`
- **THEN** as sugestões são as normalizações de valor existentes

### Requirement: Autocomplete dinâmico
O servidor SHALL sugerir nomes que vêm da ontologia: tipos em `is_a`, `from`, `to`, `required_from`, `start_type` e `type`; mixins em `mixins`; relações em `relationship`; listas e tipos de valor em `range`; propriedades nas condições de regras e em `unique_keys`; valores de uma lista quando a propriedade de uma condição `equals_string` tem essa lista como `range`; ids de saltos anteriores em `starts_from` e `target`; nomes locais de entidades em `from`, `to` e `target` de um adaptador.

#### Scenario: Tipos aceitos num lado de relação
- **WHEN** o cursor está numa lista `from:` de uma relação
- **THEN** as sugestões são os tipos e mixins da ontologia, cada um com sua descrição

#### Scenario: Valores de uma lista da ontologia
- **WHEN** uma regra tem `level: {equals_string: ` e `level` tem `range: AccessLevel`
- **THEN** as sugestões são `read`, `write` e `admin`

#### Scenario: Relação num salto, filtrada pelo tipo
- **WHEN** um salto já tem `from: Compute` e o cursor está em `relationship:`
- **THEN** as relações que aceitam `Compute` na origem aparecem primeiro

#### Scenario: Salto parte de um anterior
- **WHEN** o cursor está em `starts_from` do terceiro salto
- **THEN** as sugestões são `start` e os ids dos dois saltos anteriores, e não os posteriores

### Requirement: Documentação ao passar o mouse
Ao passar o mouse sobre uma palavra da linguagem, o servidor SHALL mostrar a descrição da gramática, de onde a palavra vem (LinkML ou própria) e um link para a página dela no site. Sobre o nome de um tipo, SHALL mostrar a descrição, a cadeia de pais, o armazenamento e as propriedades com as herdadas. Sobre o nome de uma relação, SHALL mostrar a descrição, os tipos aceitos em cada lado e as restrições.

#### Scenario: Palavra da linguagem
- **WHEN** o mouse para sobre `single_source`
- **THEN** aparece o que ela significa, que é própria da COGL e o link para a referência

#### Scenario: Tipo citado num padrão
- **WHEN** o mouse para sobre `Workload` num salto
- **THEN** aparece a descrição de `Workload`, a cadeia `Workload → Compute → Resource`, o armazenamento `graph` e as propriedades, incluindo as herdadas de `Resource`

#### Scenario: Relação citada num adaptador
- **WHEN** o mouse para sobre `USES_IDENTITY`
- **THEN** aparecem os tipos aceitos na origem e no destino e a descrição

### Requirement: Ir para a definição
O servidor SHALL levar do nome de um tipo, mixin, lista ou relação à sua declaração na ontologia, e do id de um salto ou nome local à sua declaração no mesmo arquivo.

#### Scenario: De um padrão para a ontologia
- **WHEN** a pessoa pede a definição de `USES_IDENTITY` num padrão
- **THEN** o editor abre `ontology.yaml` na linha `- name: USES_IDENTITY`

#### Scenario: Dentro do mesmo padrão
- **WHEN** a pessoa pede a definição de `identity` em `starts_from`
- **THEN** o cursor vai para o salto com `id: identity`

### Requirement: Desempenho
Diagnósticos, autocomplete e documentação SHALL responder em até 200 ms para a ontologia do projeto, medidos sem contar a espera de 300 ms dos diagnósticos.

#### Scenario: Medida
- **WHEN** o teste de desempenho pede 50 autocompletes e 50 documentações em posições da ontologia do projeto
- **THEN** o percentil 95 de cada um fica abaixo de 200 ms

### Requirement: Protocolo padrão
O servidor SHALL falar o Language Server Protocol por entrada e saída padrão, iniciado por `python -m cogl.lsp`, de modo que qualquer editor com suporte a LSP possa usá-lo.

#### Scenario: Editor genérico
- **WHEN** um cliente LSP de teste inicia o servidor e abre um adaptador com erro
- **THEN** recebe os diagnósticos pelo protocolo, sem nada específico do VS Code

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
