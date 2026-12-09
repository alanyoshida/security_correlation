# Editor

Há dois jeitos de ter ajuda ao escrever os arquivos da COGL no VS Code:

- a **extensão da COGL**, que liga o servidor de linguagem do pacote ao editor e dá tudo: erros de forma e de significado, avisos de estilo, autocomplete, documentação ao passar o mouse e ir para a definição;
- só a **extensão de YAML da Red Hat**, associando as gramáticas aos arquivos. Dá autocomplete das palavras e acusa chave desconhecida, mas só confere a forma.

Use um dos dois, não os dois ao mesmo tempo com as gramáticas associadas: o mesmo erro apareceria duas vezes.

## A extensão da COGL

O código fica em `cogl/vscode/`, e o roteiro de conferência manual está em `cogl/vscode/README.md`.

### Instalar

A extensão não fica no marketplace: ela é empacotada a partir do repositório como um arquivo `.vsix` e instalada localmente. Com Node.js instalado, na raiz do repositório:

```console
$ cd cogl/vscode && npm install && npm run package
$ code --install-extension cogl-0.1.0.vsix
```

O primeiro comando gera `cogl/vscode/cogl-<versão>.vsix`, que fica fora do git, e o segundo o instala. A extensão é só o cliente: o servidor de linguagem é o pacote `cogl`, que roda com `python -m cogl.lsp` no ambiente virtual do projeto. O ambiente do [quick start](quickstart.md) já o tem; se faltar, instale com:

```console
$ .venv/bin/pip install -e './cogl[lsp]'
```

### O que ela faz

Ao abrir um arquivo da COGL, a extensão inicia o servidor, e o realce de YAML continua o mesmo:

- **Diagnósticos.** Os erros e avisos de `cogl validate --lint`, com as mesmas mensagens, sublinhados na chave ou no valor envolvido e listados no painel de problemas. Um adaptador ou padrão aberto é conferido de novo quando a ontologia da mesma pasta muda, mesmo antes de salvar.
- **Autocomplete.** As palavras aceitas naquele lugar, os valores fixos (como `graph`, `facts` e `events` em `storage`, ou as normalizações de um adaptador) e os nomes da ontologia: tipos, mixins, listas de valores e relações.
- **Documentação ao passar o mouse.** Sobre uma palavra, a descrição da gramática, a origem (LinkML ou própria) e o link para a entrada dela na [referência](reference/index.md). Sobre o nome de um tipo, a cadeia de pais, o armazenamento e as propriedades, com as herdadas; sobre uma relação, os tipos aceitos em cada lado e as restrições.
- **Ir para a definição.** De um tipo, mixin, lista ou relação para a declaração na ontologia; de um id de salto ou nome local para onde ele foi definido no mesmo arquivo.

E dois comandos na paleta:

- **COGL: validar pasta da ontologia** roda `cogl validate` e mostra o resultado no painel de saída da extensão; os erros também vão para o painel de problemas.
- **COGL: abrir documentação** abre este site.

### Configurações

| Configuração | Padrão | Para quê |
|---|---|---|
| `cogl.pythonPath` | `${workspaceFolder}/.venv/bin/python` | Interpretador que roda o servidor. |
| `cogl.filePatterns` | `**/ontology.yaml`, `**/adapters/*.yaml`, `**/patterns/*.yaml` | Arquivos atendidos como ontologia, adaptador e padrão. Uma pasta com outro nome, como `**/meus-padroes/*.yaml`, passa a ser atendida ao ser acrescentada aqui. |
| `cogl.docsUrl` | o endereço do `mkdocs serve` (`http://127.0.0.1:8000`) | Base dos links da documentação, que levam a `<docsUrl>/reference/<tipo>/#<palavra>`. |
| `cogl.grammars` | vazia | Gramáticas extras para os arquivos do próprio projeto (veja abaixo). |

### Gramáticas do projeto

Um projeto pode ter arquivos YAML com gramática própria, fora da COGL. Na `cogl.grammars`, cada item dá três coisas:

- **o tipo:** um nome livre, que não pode ser `ontology`, `adapter` nem `pattern`;
- **a gramática:** um JSON Schema em YAML, como as da COGL, com o caminho absoluto ou relativo à pasta aberta;
- **os padrões de arquivo** que ela cobre.

```json
"cogl.grammars": [
  {"kind": "crown_jewels", "schema": "context/grammar/crown_jewels.schema.yaml", "files": ["**/ontology/crown_jewels.yaml"]}
]
```

Nesses arquivos o servidor dá, enquanto se digita:
- os erros de leitura do YAML, incluindo a chave repetida;
- os erros de forma da gramática;
- o autocomplete das chaves;
- a descrição de cada chave ao passar o mouse.

Ele não confere significado nem estilo e não tem "ir para a definição": essas conferências ficam no código do projeto, ao salvar.

Um arquivo da COGL continua sendo da COGL, mesmo que um padrão de gramática extra o cubra. Uma gramática que não existe ou não é um JSON Schema válido fica de fora. Cada arquivo dela recebe um aviso na primeira linha com o motivo, e as outras gramáticas seguem funcionando.

Este repositório já declara, em `.vscode/settings.json`, três gramáticas: os potes de ouro, os casos (`cases/*.yaml`) e as propostas (`proposals/**/*.yaml`).

Quem usa o servidor por outro editor passa a mesma lista nas opções de inicialização, em `grammars`.

Se o interpretador configurado não tiver o pacote `cogl` com o servidor, a extensão mostra uma mensagem com o comando de instalação (`pip install -e ./cogl[lsp]`) e não inicia; o arquivo continua editável como YAML comum.

A extensão não registra as gramáticas na extensão de YAML da Red Hat. Com as duas instaladas, cada erro aparece uma vez, vindo do servidor da COGL; não acrescente as associações da seção abaixo.

## Só a extensão de YAML

Sem a extensão da COGL, a extensão [YAML da Red Hat](https://marketplace.visualstudio.com/items?itemName=redhat.vscode-yaml) usa as gramáticas, que são JSON Schema escrito em YAML. Instale-a e acrescente ao `.vscode/settings.json` do workspace (a raiz do repositório):

```json
{
  "yaml.schemas": {
    "./cogl/src/cogl/grammar/ontology.schema.yaml": ["**/ontology.yaml"],
    "./cogl/src/cogl/grammar/adapter.schema.yaml": ["**/adapters/*.yaml"],
    "./cogl/src/cogl/grammar/pattern.schema.yaml": ["**/patterns/*.yaml"]
  }
}
```

Os caminhos das gramáticas são relativos à raiz do workspace, e as listas dizem quais arquivos seguem cada uma. Use uma versão recente da extensão: as gramáticas seguem o JSON Schema 2020-12.

Com isso, a extensão de YAML passa a completar as palavras de cada lugar, mostrar a `description` de cada uma ao passar o mouse e acusar chave desconhecida, tipo de valor errado e palavra obrigatória ausente.

!!! warning "Só a forma"
    Assim, o editor confere apenas a **forma** do arquivo, a primeira das duas camadas. Não aparecem os erros de significado (tipo, mixin, lista ou relação que não existe; ciclo na hierarquia; tipo não aceito num lado da relação; adaptador ou padrão que não bate com a ontologia), nem os avisos de estilo, nem o autocomplete de nomes de tipos e relações. As mensagens também são as da extensão de YAML, não as da COGL. Antes de salvar uma mudança, rode `.venv/bin/cogl validate ontology`.
