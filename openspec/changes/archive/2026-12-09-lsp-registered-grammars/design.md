# Design: gramáticas do projeto no servidor de linguagem

## Contexto

A COGL já tem um registro de gramáticas (`language.register_grammar(kind, path)`), que o projeto usa em Python:

| Gramática | Registrada em |
|---|---|
| `crown_jewels` | `context/crown_jewels.py` |
| `case` | `portal/api/cases.py` |
| `proposal` | `discovery/__init__.py` |

O servidor de linguagem roda em outro processo (`python -m cogl.lsp`) e não importa o código do projeto, então não enxerga esse registro.

No servidor, o tipo de um arquivo vem do nome e da pasta (`workspace.kind_of`). A análise já trabalha a partir da gramática do tipo:
- `schemas_at` e `_keys_at` dão as chaves de um ponto do documento;
- `check_shape` dá os erros de forma.

## Decisões

**D1. As gramáticas vêm nas opções de inicialização, não de um arquivo de configuração.** O formato é `initializationOptions.grammars: [{kind, schema, files}]`:
- `schema` é um caminho, absoluto ou relativo à raiz do workspace;
- `files` é uma lista de globs, com a mesma regra de `filePatterns`.

É o mesmo canal que já leva `filePatterns` e `docsUrl`. O VS Code lê de uma configuração, e o portal escreve as opções ao iniciar a sessão. Um arquivo próprio da COGL na raiz seria mais um formato para documentar e procurar.

**D2. O tipo de um arquivo é decidido pelo workspace, não por uma função solta.** `kind_of(path)` passa a ser um método do `Workspace`:
- primeiro os tipos da COGL (ontologia, adaptador, padrão), pelos padrões de `filePatterns`;
- depois as gramáticas extras, na ordem da lista.

A análise (diagnósticos, autocomplete e hover) recebe o workspace e pergunta a ele. Assim, um `patterns/*.yaml` continua sendo padrão mesmo que uma gramática extra o cubra por engano.

**D3. Um arquivo de gramática extra tem só forma.** O diagnóstico faz duas coisas: lê o YAML (com chave repetida como erro, como hoje) e roda `check_shape(data, kind)`, com o nome do arquivo antes de cada mensagem. Esse prefixo é o mesmo formato do erro que o portal mostra ao salvar.

Ele não usa o modelo da ontologia nem avisa de ontologia ausente. As conferências de significado (id repetido no `crown_jewels.yaml`, um caso que cita um padrão que não existe) ficam no código do projeto, ao salvar.

**D4. Gramática inválida não derruba o servidor.** Ao iniciar, cada gramática é lida e conferida (`Draft202012Validator.check_schema`). Uma gramática com problema fica de fora e é guardada com o motivo. Um arquivo que ela cobriria recebe um aviso na primeira linha, como "gramática crown_jewels: arquivo não encontrado: …", e nenhum outro diagnóstico. O log do servidor também registra.

**D5. O portal copia a gramática para a pasta da sessão.** O bridge (`portal/api/lsp.py`) já copia a pasta da ontologia para um diretório temporário. Ele passa a copiar também `context/grammar/crown_jewels.schema.yaml` para `grammars/` nessa pasta e injeta `grammars: [{kind: crown_jewels, schema: grammars/crown_jewels.schema.yaml, files: ["**/ontology/crown_jewels.yaml"]}]` nas opções.

Nada do caminho do servidor vai ao navegador, como hoje.

**D6. A extensão soma os padrões das gramáticas ao seletor de documentos.** O cliente só manda ao servidor os arquivos do `documentSelector`. A extensão acrescenta os `files` de cada gramática de `cogl.grammars` e repassa a lista ao servidor como veio.

Os caminhos relativos são resolvidos pelo servidor a partir da raiz do workspace (`rootUri`).

## Riscos

- **Dois tipos para o mesmo arquivo:** um glob largo numa gramática extra poderia cobrir um arquivo da COGL. D2 resolve pela ordem, e o teste cobre o caso.
- **Desempenho:** a forma de um arquivo pequeno é barata. O teste de desempenho existente cobre a ontologia e os padrões, e a nova checagem não muda o caminho deles.

## Alternativas descartadas

- **O servidor importar módulos do projeto para registrar as gramáticas:** misturaria o código do projeto no processo da COGL e exigiria o ambiente do projeto.
- **Descobrir gramáticas por convenção** (`**/*.schema.yaml` ao lado dos arquivos): não diz que arquivos cada uma cobre.
