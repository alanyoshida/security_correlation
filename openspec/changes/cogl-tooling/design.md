# Design

## Context

Motivação e escopo estão em `proposal.md`. O que molda o desenho:

- **Onde o código está hoje:**
  - `ontology/language.py` (321 linhas): leitor, forma e significado da ontologia;
  - `ontology/model.py` (175 linhas): modelo resolvido;
  - `ontology/normalizations.py`: as normalizações dos adaptadores;
  - `ontology/validate.py` (228 linhas): checagens de adaptadores e padrões, mais a validação das propostas;
  - `context/verify.py` (293 linhas): verificador, com a leitura do Neo4j no mesmo arquivo.
- **Quem depende disso:** `context/` (adapt, tools, investigate, load, verify), `discovery/` (proposals, evaluate, trial, decision, discover) e os testes.
- **Os erros são texto.** As checagens devolvem strings no formato `element: key: reason`, sem posição no arquivo. Os testes comparam essas strings.
- **`language.py` lê a tabela de nomes antigos** (`ontology/grammar/name_map.yaml`) para dizer "palavra do formato antigo, use X". A tabela é deste projeto; a dica é útil para a linguagem.
- **O Python do sistema é gerenciado pelo Debian** (`EXTERNALLY-MANAGED`): pip não instala nele. Hoje o projeto roda com PyYAML e jsonschema do sistema; `pygls` e `mkdocs` não estão disponíveis.
- **Na máquina há** Node.js 24, `npm`, o VS Code e a extensão de YAML da Red Hat.

## Goals / Non-Goals

**Goals:**

- A linguagem num pacote que pode sair para outro repositório sem reescrita.
- Ajuda enquanto se digita, nos três tipos de arquivo da linguagem, com a mesma regra do validador: o editor nunca diz algo diferente de `cogl validate`.
- Uma só fonte de documentação de cada palavra: a gramática e seus metadados.

**Non-Goals:**

- Formatação automática, renomear em massa e ações rápidas de correção. Ficam para depois; a arquitetura não as impede.
- Atender arquivos de propostas no editor: são escritos pela descoberta.
- Editor web, que fica com a change `ontology-portal`.

## Decisions

### 1. Pacote em `cogl/`, layout `src`

```
cogl/
  pyproject.toml          versão própria do pacote (0.1.0); COGL continua 1.0
  src/cogl/
    language.py           leitor, forma, significado (vem de ontology/)
    model.py              modelo resolvido (vem de ontology/)
    normalizations.py     (vem de ontology/)
    checks.py             significado de adaptadores e padrões (vem de ontology/validate.py)
    verify.py             núcleo do verificador (vem de context/verify.py, sem o Neo4j)
    problems.py           erro estruturado: caminho, mensagem, gravidade
    cli.py                cogl validate | verify | compare
    refdocs.py            gera a referência do site a partir das gramáticas
    grammar/              ontology, adapter e pattern .schema.yaml; keywords.yaml; legacy_keywords.yaml
    lsp/                  servidor de linguagem
  tests/                  testes do pacote, sem nada do projeto
  vscode/                 extensão em TypeScript
  docs/ + mkdocs.yml      site
```

- **Por que `src/`:** uma pasta `cogl/` com um pacote `cogl/` dentro faria `import cogl` pegar a pasta de fora quando o código roda da raiz do repositório. O layout `src` evita isso e obriga a instalar, o que é o teste real da fronteira.
- **Fronteira:** um teste em `cogl/tests/` lê os imports de todos os módulos e falha se algum apontar para `context`, `discovery`, `synthetic` ou `ontology`.
- **Alternativa descartada: manter o código em `ontology/` e só criar o servidor.** O servidor ficaria preso ao projeto, que é o que a decisão de ter um pacote quer evitar.

### 2. O que fica no projeto

| Fica | Onde passa a morar |
|---|---|
| Ontologia, adaptadores e padrões (os dados) | `ontology/`, como hoje |
| Gramática das propostas | `discovery/grammar/proposal.schema.yaml`, registrada no pacote pelo projeto |
| Tabela de nomes antigos e conversor | `ontology/name_map.yaml` e `ontology/migrate.py` |
| Leitura do Neo4j e exportação do grafo | `context/verify.py` (invólucro) e `context/export_graph.py` |
| Validação do repositório inteiro | `ontology/validate.py`: chama `cogl` e soma as propostas |

- **Registro de gramáticas:** `cogl.language.register_grammar(kind, path)`. As funções de forma aceitam qualquer tipo registrado. O projeto registra `proposal` em `discovery/__init__.py`.
- **Dica de palavra antiga:** só as palavras da linguagem, não os nomes de dados, vão para `cogl/grammar/legacy_keywords.yaml`, como "formato anterior à 1.0". É história da linguagem, não do projeto. A tabela de dados continua no projeto.

### 3. Erros estruturados, texto igual

Hoje cada checagem devolve `"type Zone: storge: unknown key; ..."`. O servidor precisa saber onde sublinhar.

- `problems.py` define `Problem(path, message, severity, element)`. `path` é o caminho no YAML, como `("types", "Zone", "storge")`; `str(problem)` devolve exatamente o texto de hoje.
- As funções internas passam a produzir `Problem`. As funções públicas de hoje (`check_text`, `check_shape`, `check_meaning`, `validate_*`) continuam devolvendo strings, montadas com `str()`. Os testes existentes não mudam.
- **Do caminho para a posição:** o servidor compõe o YAML com `yaml.compose`, que guarda a linha e a coluna de cada nó, e procura o nó do caminho. Para uma chave desconhecida, sublinha a chave; para um valor errado, o valor. Se o caminho não existir no texto (campo obrigatório ausente), sublinha a chave do bloco que deveria contê-lo.
- **Alternativa descartada: procurar a palavra da mensagem no texto.** Erra quando o mesmo nome aparece mais de uma vez.

### 4. Servidor de linguagem: núcleo puro e invólucro fino

- `cogl/lsp/analysis.py` tem funções puras: `diagnostics(doc, workspace)`, `completions(doc, position, workspace)`, `hover(...)`, `definition(...)`. Elas recebem texto e posição e devolvem estruturas simples. São testadas sem protocolo.
- `cogl/lsp/server.py` liga essas funções ao protocolo com `pygls`, por entrada e saída padrão: `python -m cogl.lsp`. A versão do `pygls` é fixada no `pyproject.toml` com a versão estável no momento da implementação.
- **Contexto do cursor com YAML incompleto:** enquanto se digita, o YAML muitas vezes não é válido. O contexto é calculado pelas linhas: a indentação de cada linha acima do cursor dá a pilha de chaves (`types > Zone > attributes`), e a linha atual diz se o cursor está numa chave, num valor ou numa lista `[...]`. Isso funciona com o arquivo quebrado. O YAML composto só é usado para diagnósticos e definição.
- **Espaço de trabalho:** a pasta de ontologia de um arquivo é a pasta do `ontology.yaml` ou a pasta mãe de `adapters/` e `patterns/`. O modelo resolvido é guardado por pasta e refeito quando o texto da ontologia muda, aberto ou em disco. Se a ontologia aberta tiver erro de forma, adaptadores e padrões usam o último modelo válido e recebem um aviso.
- **Diagnósticos:** espera de 300 ms depois da última mudança; um arquivo da ontologia alterado também reavalia os adaptadores e padrões abertos da mesma pasta.

### 5. De onde vem cada sugestão

| Posição | Sugestões | Fonte |
|---|---|---|
| Chave num bloco | Chaves aceitas ali, sem as já usadas | Gramática (subesquema do caminho) |
| Valor com `enum` ou booleano | Os valores | Gramática |
| `is_a`, `from`, `to`, `required_from`, `start_type`, `type` | Tipos (e mixins, onde aceitos) | Modelo |
| `mixins` | Mixins | Modelo |
| `relationship` | Relações; num salto, primeiro as que aceitam o `from` já escrito | Modelo |
| `range` | Tipos de valor da linguagem e listas da ontologia | Gramática e modelo |
| Propriedade numa condição ou em `unique_keys` | Propriedades do elemento, com as herdadas | Modelo |
| Valor de `equals_string` | Valores da lista do `range` da propriedade | Modelo |
| `starts_from`, `target` de um padrão | `start` e ids de saltos anteriores | O próprio arquivo |
| `from`, `to`, `target` de um adaptador | Nomes locais de `entities` | O próprio arquivo |
| `value` e `key` de `normalization` | Normalizações existentes | `normalizations.py` |

Cada sugestão leva a descrição como documentação. As sugestões de tipo mostram a cadeia de pais.

### 6. Documentação: metadados ao lado da gramática

- As descrições ficam na gramática, como hoje.
- `cogl/src/cogl/grammar/keywords.yaml` guarda, por tipo de arquivo e palavra: a origem (`linkml` ou `cogl`), um exemplo curto e, se houver, a nota sobre a diferença em relação ao LinkML.
- `python -m cogl.refdocs` gera `cogl/docs/reference/{ontology,adapter,pattern}.md`. Um teste gera de novo em memória e compara com os arquivos, e outro falha se uma palavra da gramática não tiver metadados.
- **O texto ao passar o mouse** usa a mesma descrição e o mesmo link, `<docs_url>/reference/<tipo>/#<palavra>`. A URL base é configurável na extensão; o padrão é o endereço do `mkdocs serve`.
- **Site:** MkDocs com o tema Material, `mkdocs build --strict` para que link quebrado seja erro. O tema e o MkDocs entram como dependência opcional `cogl[docs]`.
- **Exemplos verificados:** um teste percorre as páginas de guia e o quick start, extrai os blocos ```` ```yaml ```` marcados com `<!-- check: ontology|adapter|pattern -->` e os valida. Os comandos do quick start rodam numa pasta temporária.
- **Alternativa descartada: manter a tabela escrita à mão em `docs/ontology-language.md`** com o teste de coerência atual. Funciona, mas duplica a descrição, que já está na gramática.

### 7. Linha de comando

- `cogl validate <pasta>`: as duas camadas sobre ontologia, adaptadores e padrões. Avisos de estilo só com `--lint`; com `--strict`, aviso também é erro.
- `cogl verify --ontology <pasta> --graph <json> [--json]`: o núcleo de `verify.py`, que já recebe nós e arestas em memória.
- `cogl compare --ontology A --ontology B --graph <json>`: confere com as duas versões. Um defeito é identificado por `(classe, elemento, mensagem)`; o relatório traz o que só existe em A e o que só existe em B, por classe.
- **Formato do grafo:** `{"nodes": [...], "edges": [...]}`, o mesmo de `data/synthetic/graph.json` e dos testes. `context/export_graph.py` escreve esse arquivo a partir do Neo4j, só com leitura.

### 8. Extensão do VS Code

- TypeScript, com `vscode-languageclient`. O seletor de documentos é YAML mais os padrões de caminho configuráveis, de modo que o realce de YAML continua.
- Configurações: `cogl.pythonPath` (padrão `${workspaceFolder}/.venv/bin/python`), `cogl.filePatterns`, `cogl.docsUrl`.
- Ao iniciar, a extensão roda `python -c "import cogl.lsp"`; se falhar, mostra a mensagem com `pip install -e ./cogl[lsp]` e não inicia o cliente.
- Empacotamento: `npm run package` em `cogl/vscode/`, com `@vscode/vsce`, gera `cogl-<versão>.vsix`, que fica fora do git.
- **Teste:** os testes automáticos ficam no núcleo do servidor e num cliente LSP de teste em Python, que fala o protocolo de verdade. A extensão tem um roteiro de 12 passos, que `npm test` executa numa cópia do VS Code baixada com `@vscode/test-electron`, pela API do editor. A ideia inicial era só um roteiro manual; a automação entrou na implementação porque a conferência pela tela não estava disponível, e ela pode ser repetida a cada mudança.

### 9. Ambiente virtual do projeto

- `python3 -m venv .venv`, depois `.venv/bin/pip install -r requirements.txt -e './cogl[lsp,docs]'`. `.venv/` já está no `.gitignore`.
- `requirements.txt` do projeto passa a listar PyYAML, jsonschema e a referência ao pacote local.
- Testes e comandos do projeto passam a ser documentados com `.venv/bin/python`. O experimento em `experiments/semantic-standards/` mantém o seu próprio ambiente.

## Risks / Trade-offs

- **Mexer em todos os imports outra vez** → a mudança de lugar é um commit só, mecânico, com a suíte passando antes e depois; nada de comportamento junto.
- **API do `pygls` muda entre versões maiores** → versão fixada no `pyproject.toml`; o núcleo puro não depende dele, só o invólucro de `server.py`.
- **O contexto por indentação erra em YAML incomum** (âncoras, blocos literais) → esses recursos não aparecem nos arquivos da COGL; um teste cobre os padrões de escrita usados no projeto, com `{...}`, `[...]` e listas em bloco.
- **Refazer o modelo a cada tecla na ontologia** → o modelo é refeito só depois da espera de 300 ms; o teste de desempenho mede com a ontologia do projeto.
- **Diagnóstico do editor diferente do validador** → o servidor chama as mesmas funções; um teste compara, para todos os arquivos de exemplo, as mensagens do servidor com as de `cogl validate`.
- **O ambiente virtual vira passo obrigatório** → o quick start e `docs/spike/ambiente.md` cobrem o passo, e o teste do quick start roda os comandos.

## Migration Plan

1. Criar o ambiente virtual e o esqueleto do pacote.
2. Mover o código para `cogl/` com `git mv`, ajustar os imports do projeto, e passar a suíte. Só renome.
3. Erros estruturados, registro de gramáticas e linha de comando.
4. Servidor de linguagem: núcleo, depois protocolo.
5. Extensão do VS Code.
6. Site de documentação; `docs/ontology-language.md` vira ponteiro.

Para voltar atrás: reverter os commits da change. Os dados e os bancos não mudam.

## Open Questions

- **Publicar o site internamente** (GitLab Pages, servidor interno) depende de onde o projeto vai morar. A geração local não depende disso.
