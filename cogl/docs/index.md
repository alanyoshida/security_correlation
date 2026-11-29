# COGL

A **COGL** (Context Ontology Graph Language) é a linguagem em que se escrevem os arquivos que definem o grafo de contexto de segurança: a **ontologia**, os **adaptadores de fonte** e os **padrões de investigação**. O projeto que usa a COGL acrescenta um quarto tipo, as **propostas da descoberta**, com uma gramática registrada por ele.

As palavras da linguagem são em inglês. Onde o conceito é o mesmo do [LinkML](https://linkml.io), a palavra é a do LinkML, com o mesmo sentido; a referência de cada palavra diz de onde ela vem. A COGL não é LinkML: as ferramentas do LinkML não leem estes arquivos, e a relação é um elemento próprio, escrito em quatro linhas. A comparação está em [Diferenças do LinkML e do STIX](differences.md).

## Por onde começar

- [Quick start](quickstart.md): do ambiente até a validação da primeira ontologia, em cinco minutos.
- [Conceitos](concepts.md): tipos, herança, mixins, propriedades, listas de valores, relações, regras e armazenamentos.
- Guias: [estender a ontologia](guides/extend-ontology.md), [escrever um adaptador](guides/adapter.md), [escrever um padrão](guides/pattern.md) e [conferir e comparar um grafo](guides/verify-graph.md).
- Referência de cada palavra: [ontologia](reference/ontology.md), [adaptador](reference/adapter.md) e [padrão](reference/pattern.md).
- [Editor](editor.md): a extensão do VS Code, ou só a extensão de YAML com as gramáticas.

## Onde está cada coisa

| O quê | Onde |
|---|---|
| Ontologia | `ontology/ontology.yaml` |
| Adaptadores de fonte | `ontology/adapters/<fonte>.yaml` |
| Padrões de investigação | `ontology/patterns/<técnica>.yaml` |
| Propostas da descoberta (do projeto) | `proposals/<estado>/<id>.yaml`, com os estados `pending`, `approved`, `rejected` e `invalid`; gramática em `discovery/grammar/proposal.schema.yaml` |
| Gramáticas da linguagem (JSON Schema escrito em YAML) | `cogl/src/cogl/grammar/{ontology,adapter,pattern}.schema.yaml` |
| Origem, exemplo e nota de cada palavra | `cogl/src/cogl/grammar/keywords.yaml` |
| Leitor, modelo e checagens | `cogl/src/cogl/language.py`, `model.py`, `checks.py` |
| Verificador do grafo | `cogl/src/cogl/verify.py`; a leitura do Neo4j fica em `context/verify.py` |
| Linha de comando | `cogl validate`, `cogl verify`, `cogl compare` (`cogl/src/cogl/cli.py`) |
| Este site | `cogl/docs/`, configurado em `cogl/mkdocs.yml` |

## Como a conferência funciona

Todo arquivo passa por duas camadas, e cada camada devolve todos os erros de uma vez:

1. **Forma.** O YAML não pode ter chave repetida, e o arquivo tem de seguir a gramática. Chave desconhecida é erro, com a sugestão da palavra mais parecida; uma palavra do formato antigo, em português, é acusada junto com a palavra nova.
2. **Significado.** O que a gramática não consegue dizer: referência a tipo, mixin ou lista de valores que não existe, ciclo na hierarquia, tipo raiz sem `storage` ou `key`, subtipo que redeclara o armazenamento, nome repetido. Nos adaptadores e padrões, se o tipo e a relação existem e se o tipo é aceito naquele lado da relação.

Os erros têm a forma `elemento: palavra: motivo`, em inglês. Exemplos:

```text
type Zone: storge: unknown key; did you mean 'storage'?
type Server: pai: keyword of the old format; use 'is_a'
relationship ADJACENT_TO: transitive: 'sim' must be boolean
type Compute: is_a: cycle in the hierarchy (Compute -> VirtualMachine -> Compute)
```

Na linha de comando, cada erro vem com o arquivo na frente (`ontology.yaml: type Zone: ...`). Além dos erros, `cogl validate --lint` mostra avisos de estilo, que nunca tornam o arquivo inválido: tipo, relação ou lista sem `description`, lista declarada e nunca usada em `range`, relação escrita abaixo do marcador de aprovação sem `proposal`. Com `--strict`, aviso também é erro.

## Os comandos

```text
cogl validate <pasta> [--lint] [--strict]
cogl verify --ontology <pasta> --graph <grafo.json> [--json]
cogl compare --ontology <A> --ontology <B> --graph <grafo.json> [--json]
```

`validate` confere `ontology.yaml`, `adapters/*.yaml` e `patterns/*.yaml` de uma pasta. `verify` confere um grafo exportado em JSON contra a ontologia. `compare` confere o mesmo grafo com duas versões da ontologia e mostra o que só uma delas acusa. O guia [Conferir e comparar um grafo](guides/verify-graph.md) mostra os dois últimos com os dados sintéticos do projeto.

## Este site

O site é gerado com MkDocs a partir de `cogl/docs/`. Para abrir localmente, na raiz do repositório:

```console
$ cd cogl && ../.venv/bin/mkdocs serve
```

e acesse `http://127.0.0.1:8000`. `../.venv/bin/mkdocs build --strict` gera a versão estática em `cogl/site/` e falha em qualquer link quebrado. As páginas de referência são geradas das gramáticas por `.venv/bin/python -m cogl.refdocs`; um teste falha se elas estiverem desatualizadas.
