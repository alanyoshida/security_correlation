# cogl-package Specification

## Purpose

Isola a linguagem COGL num pacote próprio dentro do repositório, com fronteira, instalação e linha de comando, para que ferramentas e outros projetos a usem sem depender do código do grafo de contexto.

## Requirements

### Requirement: Pacote com fronteira
O pacote `cogl` SHALL conter as gramáticas da ontologia, do adaptador e do padrão, o leitor, as checagens de forma e de significado, o modelo resolvido, as normalizações dos adaptadores e o núcleo do verificador de grafo. Nenhum módulo do pacote SHALL importar módulos de `context`, `discovery`, `synthetic` ou `ontology` do projeto.

#### Scenario: Fronteira conferida por teste
- **WHEN** os imports de todos os módulos de `cogl` são analisados
- **THEN** nenhum aponta para pacotes do projeto

#### Scenario: Pacote usado isolado
- **WHEN** o pacote é instalado num ambiente vazio e usado numa pasta que só tem uma ontologia, adaptadores e padrões
- **THEN** a validação e a conferência de um grafo em arquivo funcionam

### Requirement: O que fica no projeto
A gramática das propostas, a tabela de nomes antigos, o conversor do formato antigo e a leitura do grafo no Neo4j SHALL ficar no projeto. O pacote SHALL aceitar gramáticas adicionais registradas por quem o usa, e o projeto SHALL registrar a das propostas.

#### Scenario: Proposta validada pelo projeto
- **WHEN** a validação do projeto roda sobre `proposals/`
- **THEN** cada proposta é conferida contra a gramática das propostas, registrada pelo projeto, com mensagens no mesmo formato das demais

### Requirement: Comportamento preservado
Mover o código para o pacote SHALL NOT mudar o resultado de nenhuma validação ou conferência: os mesmos arquivos e grafos SHALL produzir os mesmos erros e os mesmos defeitos de antes da mudança.

#### Scenario: Suíte do projeto
- **WHEN** a suíte de testes do projeto roda depois da mudança
- **THEN** todos os testes que existiam antes passam, com os imports atualizados e as mesmas asserções de comportamento

### Requirement: Instalação
O pacote SHALL ter `pyproject.toml` com versão própria e dependências declaradas, e SHALL ser instalável em modo editável dentro do ambiente virtual do projeto. O servidor de linguagem e o site de documentação SHALL ser dependências opcionais.

#### Scenario: Instalação do projeto
- **WHEN** alguém segue os passos de `docs/spike/ambiente.md` numa máquina nova
- **THEN** o ambiente virtual é criado, o pacote é instalado em modo editável e a suíte do projeto roda

### Requirement: Validar uma pasta pela linha de comando
O comando `cogl validate <pasta>` SHALL validar a ontologia, os adaptadores e os padrões da pasta pelas duas camadas e SHALL sair com código diferente de zero quando houver erro.

#### Scenario: Pasta válida
- **WHEN** `cogl validate ontology/` roda sobre a ontologia do projeto
- **THEN** imprime a contagem de tipos, relações, padrões e adaptadores e sai com zero

#### Scenario: Pasta com erro
- **WHEN** a pasta tem um adaptador que cita um tipo inexistente
- **THEN** o erro aparece com arquivo, lugar e motivo, e o código de saída é diferente de zero

### Requirement: Conferir um grafo em arquivo
O comando `cogl verify --ontology <pasta> --graph <arquivo>` SHALL conferir um grafo em JSON, no formato de nós e arestas do verificador, e SHALL imprimir o relatório por classe de defeito, em texto ou em JSON.

#### Scenario: Grafo exportado do projeto
- **WHEN** o grafo carregado no Neo4j é exportado pelo comando do projeto e conferido com `cogl verify`
- **THEN** o resultado é igual ao de `python3 -m context.verify` sobre o mesmo grafo

#### Scenario: Arquivo fora do formato
- **WHEN** o arquivo não tem `nodes` e `edges` no formato esperado
- **THEN** o comando recusa com mensagem que diz o que falta, sem relatório de defeitos

### Requirement: Comparar duas versões da ontologia sobre um grafo
O comando `cogl compare --ontology <pasta A> --ontology <pasta B> --graph <arquivo>` SHALL conferir o mesmo grafo contra as duas ontologias e SHALL listar os defeitos que só aparecem numa delas, por classe.

#### Scenario: Regra nova acusa dados existentes
- **WHEN** a versão B acrescenta uma regra que o grafo não cumpre
- **THEN** o relatório mostra os defeitos novos da classe D13, que só existem em B, e nenhum defeito que exista nas duas

#### Scenario: Versões equivalentes
- **WHEN** A e B diferem só em descrições
- **THEN** o relatório diz que não há diferença de defeitos

### Requirement: Exportar o grafo do Neo4j
O projeto SHALL oferecer um comando que exporta, só com leitura, os nós e arestas do Neo4j para o JSON aceito por `cogl verify`.

#### Scenario: Exportação
- **WHEN** a exportação roda sobre os dados sintéticos carregados
- **THEN** o arquivo tem os 132 nós e as 236 arestas, e `cogl verify` sobre ele não acusa defeitos
