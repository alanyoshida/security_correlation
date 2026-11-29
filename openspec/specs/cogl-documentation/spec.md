# cogl-documentation Specification

## Purpose

Dá à COGL uma documentação completa e navegável, com começo rápido, referência de cada termo sempre igual às gramáticas, guias com exemplos e o passo a passo para conferir e comparar um grafo.

## Requirements

### Requirement: Site gerado com MkDocs
A documentação SHALL ser um site estático gerado com MkDocs a partir de `cogl/docs/`, com busca, navegação por seções e exemplos de código com realce. O texto SHALL ser em português e os termos da linguagem em inglês. O site SHALL ser gerado e servido localmente por um comando do repositório.

#### Scenario: Gerar e abrir
- **WHEN** a pessoa roda o comando de geração
- **THEN** o site é gerado sem avisos de link quebrado e pode ser aberto localmente

### Requirement: Seções do site
O site SHALL ter:
- quick start, do ambiente até a primeira validação;
- conceitos (tipos, herança, mixins, propriedades, listas, relações, regras, armazenamentos);
- a referência de cada palavra, por tipo de arquivo;
- guias de como estender a ontologia;
- um guia de como conferir e comparar um grafo;
- a configuração do editor;
- as diferenças em relação ao LinkML e ao STIX;
- as versões da linguagem.

#### Scenario: Navegação
- **WHEN** a pessoa abre o site
- **THEN** encontra cada uma dessas seções no menu

### Requirement: Referência gerada das gramáticas
As páginas de referência SHALL ser geradas a partir das gramáticas: uma página por tipo de arquivo, uma entrada por palavra, com onde ela aparece, a descrição, o tipo de valor, os valores aceitos, se é obrigatória e de onde vem (LinkML ou própria). A origem e os exemplos SHALL ficar num arquivo de metadados ao lado das gramáticas, e um teste SHALL falhar se uma palavra da gramática não tiver metadados ou se as páginas geradas estiverem desatualizadas.

#### Scenario: Palavra nova sem documentação
- **WHEN** alguém acrescenta uma palavra a uma gramática sem acrescentar os metadados
- **THEN** o teste falha dizendo qual palavra está sem documentação

#### Scenario: Página desatualizada
- **WHEN** a descrição de uma palavra muda na gramática e a página não é gerada de novo
- **THEN** o teste falha

#### Scenario: Link do editor
- **WHEN** o servidor de linguagem mostra a documentação de uma palavra
- **THEN** o link leva à entrada dessa palavra na página de referência

### Requirement: Quick start que funciona
O quick start SHALL levar da criação do ambiente até a validação de uma ontologia mínima escrita pela pessoa. Os comandos e o exemplo dele SHALL ser conferidos por teste.

#### Scenario: Seguir o quick start
- **WHEN** o teste extrai os comandos e o YAML do quick start e os executa numa pasta temporária
- **THEN** a validação da ontologia mínima passa

### Requirement: Guias com exemplos verificados
Os guias SHALL mostrar, com exemplos completos, como acrescentar um tipo, uma relação, uma lista de valores, um mixin, uma regra e uma restrição de relação, e como escrever um adaptador e um padrão. Todo exemplo de YAML dos guias SHALL ser extraído e validado por teste.

#### Scenario: Exemplo quebrado
- **WHEN** um exemplo de um guia deixa de passar na validação
- **THEN** o teste falha apontando a página e o exemplo

### Requirement: Guia de conferência e comparação de grafo
O site SHALL ter um guia que mostra:
- como exportar o grafo do Neo4j;
- como rodar `cogl verify` e ler o relatório por classe de defeito, com a explicação de cada classe;
- como usar `cogl compare` para ver o efeito de uma mudança na ontologia antes de aprová-la;
- como rodar a conferência dentro da carga do projeto.

#### Scenario: Seguir o guia com os dados sintéticos
- **WHEN** a pessoa segue o guia com os dados sintéticos carregados
- **THEN** os comandos rodam como escritos e os resultados batem com os mostrados no guia

### Requirement: Documento atual absorvido
O conteúdo de `docs/ontology-language.md` SHALL ser distribuído pelas páginas do site, e o arquivo SHALL ser substituído por um ponteiro para o site, de modo que haja uma só fonte de documentação da linguagem.

#### Scenario: Uma só fonte
- **WHEN** alguém abre `docs/ontology-language.md`
- **THEN** encontra o link para o site e o comando para gerá-lo, sem conteúdo duplicado
