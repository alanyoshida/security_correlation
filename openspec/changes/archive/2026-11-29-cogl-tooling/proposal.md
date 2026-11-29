# Proposal

## Why

A COGL (Context Ontology Graph Language) está especificada e conferida, mas só depois que o arquivo é salvo e alguém roda `python3 ontology/validate.py`. Quem escreve um tipo, uma relação ou uma regra não tem ajuda enquanto digita: não há autocomplete, o significado de cada palavra está num documento à parte e um erro só aparece no fim. Como a facilidade de criar regras novas é o motivo da escolha da linguagem, o editor precisa ajudar enquanto se escreve.

Hoje a linguagem também está misturada com o projeto: o leitor, o validador e o modelo ficam em `ontology/` ao lado dos dados, e o verificador do grafo fica em `context/`. Para construir ferramentas sobre ela, e para um dia publicá-la à parte, a COGL precisa de uma fronteira clara.

## What Changes

- **Pacote `cogl/` neste repositório.** Leva gramáticas, leitor, validador, modelo resolvido, normalizações dos adaptadores, as checagens de significado de adaptadores e padrões e o núcleo do verificador de grafo. O pacote tem `pyproject.toml`, testes e versão próprios, e não importa nada do projeto.
- **BREAKING: o projeto passa a importar a linguagem de `cogl`.** `ontology/` fica só com os dados (ontologia, adaptadores, padrões) e com o que é deste projeto: a tabela de nomes antigos e o conversor. A gramática das propostas vai para `discovery/`. O ambiente passa a usar um ambiente virtual com o pacote instalado em modo editável.
- **Linha de comando `cogl`.** Valida uma pasta de ontologia, confere um grafo exportado em JSON e compara os defeitos de duas versões da ontologia sobre o mesmo grafo. O projeto ganha um comando que exporta o grafo do Neo4j para esse JSON.
- **Servidor de linguagem (LSP).** Em Python, reaproveitando o validador e o modelo. Oferece:
  - erros e avisos enquanto se digita;
  - autocomplete das palavras da linguagem e de valores fixos;
  - autocomplete dinâmico de tipos, mixins, relações, listas de valores e seus valores, ids de salto e nomes locais;
  - documentação ao passar o mouse sobre cada palavra e sobre cada tipo ou relação;
  - ir para a definição.
- **Extensão do VS Code.** Liga o servidor aos arquivos da COGL. É empacotada localmente como `.vsix`, sem publicação no marketplace.
- **Site de documentação (MkDocs).** Tem quick start, conceitos, referência de cada palavra gerada das gramáticas, guias com exemplos, configuração do editor e um guia de como conferir e comparar um grafo. O texto é em português. `docs/ontology-language.md` passa a ser parte do site.

Fora do escopo:

- O editor web do portal. A change `ontology-portal` reaproveita o mesmo servidor.
- Publicar o pacote no PyPI, a extensão no marketplace ou o site na internet.
- Mudar a linguagem: a COGL continua na versão 1.0.
- Formatação automática dos arquivos e renomear um tipo em todos os arquivos de uma vez.

## Capabilities

### New Capabilities

- `cogl-package`: o pacote da linguagem, sua fronteira com o projeto, a instalação e a linha de comando de validação, conferência e comparação.
- `cogl-language-server`: o servidor de linguagem, com diagnósticos, autocomplete, documentação ao passar o mouse e ir para a definição.
- `cogl-editor-extension`: a extensão do VS Code que liga o servidor aos arquivos da COGL.
- `cogl-documentation`: o site de documentação, com a referência gerada das gramáticas e os guias.

### Modified Capabilities

Nenhuma. As capacidades da change `ontology-language` (`ontology-language`, `ontology-validation`, `graph-validation`, `file-grammars`) ainda não foram arquivadas em `openspec/specs/`. Esta change muda onde o código delas mora e como é chamado, sem mudar o comportamento que elas descrevem.

## Impact

- **Código movido:**
  - `ontology/language.py`, `ontology/model.py`, `ontology/normalizations.py`, as gramáticas de ontologia, adaptador e padrão e as checagens de `ontology/validate.py` vão para `cogl/`;
  - o núcleo de `context/verify.py` vai para `cogl/`; a leitura do Neo4j fica no projeto.
- **Código alterado:** os imports de `context/`, `discovery/`, `synthetic/` e `tests/`; `ontology/validate.py` vira um invólucro que soma a validação das propostas.
- **Código novo:** `cogl/` (pacote, linha de comando, servidor de linguagem, gerador da referência), `cogl/vscode/` (extensão em TypeScript), `cogl/docs/` com `mkdocs.yml`, e o comando de exportação do grafo em `context/`.
- **Dependências novas:**
  - Python: `pygls` no servidor; `mkdocs` e `mkdocs-material` no site, como dependência opcional.
  - Node.js: `vscode-languageclient` e `@vscode/vsce` na extensão.
  - O projeto passa a precisar de um ambiente virtual, porque o Python do sistema não aceita instalação com pip.
- **Documentação do ambiente:** `docs/spike/ambiente.md` ganha a criação do ambiente virtual e a instalação do pacote.
