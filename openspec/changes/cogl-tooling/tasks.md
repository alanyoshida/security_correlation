# Tasks

## 1. Ambiente e esqueleto do pacote

- [x] 1.1 Criar `.venv` na raiz e instalar PyYAML e jsonschema nele; verificar que a suíte atual passa com `.venv/bin/python -m unittest discover -s tests -t .` e registrar a contagem como linha de base
- [x] 1.2 Criar `cogl/pyproject.toml` (layout `src`, versão 0.1.0, dependências PyYAML e jsonschema, extras `lsp` e `docs` com versões fixadas, ponto de entrada `cogl`) e `cogl/src/cogl/__init__.py`; verificar que `.venv/bin/pip install -e './cogl[lsp,docs]'` instala e que `.venv/bin/python -c "import cogl"` funciona
- [x] 1.3 Atualizar `requirements.txt` e `docs/spike/ambiente.md` com a criação do ambiente virtual e a instalação do pacote; verificar seguindo os passos numa cópia limpa do repositório

## 2. Mudança de lugar (só renome)

- [x] 2.1 Mover com `git mv` `language.py`, `model.py`, `normalizations.py` e as gramáticas de ontologia, adaptador e padrão para `cogl/src/cogl/`, e as checagens de adaptadores e padrões de `ontology/validate.py` para `cogl/src/cogl/checks.py`; verificar que `.venv/bin/python -c "from cogl import language, model, checks"` funciona
- [x] 2.2 Mover o núcleo de `context/verify.py` para `cogl/src/cogl/verify.py`, deixando no projeto a leitura do Neo4j e o comando `python3 -m context.verify`; verificar que o comando dá o mesmo resultado sobre o grafo carregado
- [x] 2.3 Mover a gramática das propostas para `discovery/grammar/proposal.schema.yaml`, implementar `language.register_grammar` e registrar a das propostas em `discovery/__init__.py`; verificar com o teste de gramática das propostas
- [x] 2.4 Mover a tabela de nomes para `ontology/name_map.yaml` e as palavras do formato antigo para `cogl/src/cogl/grammar/legacy_keywords.yaml`; verificar que o conversor e a dica "palavra do formato antigo" continuam passando nos testes
- [x] 2.5 Atualizar os imports de `context/`, `discovery/`, `synthetic/`, `ontology/validate.py` e `tests/`; verificar que a suíte inteira passa com as mesmas asserções e a mesma contagem da linha de base
- [x] 2.6 Escrever em `cogl/tests/` o teste de fronteira (nenhum import de `context`, `discovery`, `synthetic` ou `ontology`) e mover para lá os testes que só usam a linguagem; verificar com `.venv/bin/python -m unittest discover -s cogl/tests` e com a suíte do projeto

## 3. Erros estruturados e linha de comando

- [x] 3.1 Criar `cogl/src/cogl/problems.py` e fazer forma, significado e checagens produzirem `Problem` com caminho e gravidade, mantendo as funções públicas com o texto atual; verificar que todos os testes de mensagem passam sem mudança e que cada erro dos testes tem caminho
- [x] 3.2 Implementar `cogl validate <pasta>` com `--lint` e `--strict`; verificar sobre `ontology/` (sai com zero e imprime as contagens) e sobre uma cópia com um adaptador que cita tipo inexistente (sai diferente de zero com arquivo, lugar e motivo)
- [x] 3.3 Implementar `context/export_graph.py`, que exporta o Neo4j para o JSON de nós e arestas só com leitura; verificar sobre os dados carregados (132 nós, 236 arestas)
- [x] 3.4 Implementar `cogl verify --ontology --graph [--json]`, recusando arquivo fora do formato; verificar que o resultado sobre o grafo exportado é igual ao de `python3 -m context.verify` e que um arquivo sem `edges` é recusado com mensagem
- [x] 3.5 Implementar `cogl compare`; verificar com uma cópia da ontologia que acrescenta uma regra que o grafo não cumpre (só defeitos D13 novos, nenhum comum) e com uma que só muda descrições (sem diferença)

## 4. Servidor de linguagem: núcleo

- [x] 4.1 Implementar o contexto do cursor por indentação (chave, valor, lista em bloco, `[...]`, `{...}`, linha incompleta); verificar com testes sobre trechos dos três tipos de arquivo, incluindo YAML quebrado
- [x] 4.2 Implementar o espaço de trabalho: pasta de ontologia de cada arquivo, modelo guardado por pasta, texto aberto não salvo com prioridade, último modelo válido quando a ontologia aberta tem erro; verificar com testes de tipo novo não salvo e de ontologia com erro
- [x] 4.3 Implementar os diagnósticos a partir de `Problem`, com posição pelo YAML composto e erro de leitura na linha certa; verificar que, para todos os arquivos de `tests/data/files` e para os mutantes de digitação, as mensagens são as mesmas de `cogl validate` e caem na chave ou no valor envolvido
- [x] 4.4 Implementar as regras de estilo (descrição ausente, lista sem uso, relação abaixo do marcador sem `proposal`; a convenção de nome já é erro pela gramática) como avisos; verificar com um teste por regra e que `cogl validate` sem `--strict` sai com zero só com avisos
- [x] 4.5 Implementar o autocomplete de palavras e de valores fixos pela gramática; verificar com os cenários de chaves de um tipo, de um salto, de `storage` e de normalização
- [x] 4.6 Implementar o autocomplete dinâmico da tabela da decisão 5 do design; verificar com um teste por linha da tabela, incluindo a ordenação de relações pelo `from` e os valores de `equals_string`
- [x] 4.7 Implementar a documentação ao passar o mouse (palavra, tipo, relação) com o link para a referência; verificar com os cenários de `single_source`, `Workload` num salto e `USES_IDENTITY` num adaptador
- [x] 4.8 Implementar ir para a definição (tipo, mixin, lista, relação na ontologia; id de salto e nome local no mesmo arquivo); verificar com os dois cenários da spec
- [x] 4.9 Escrever o teste de desempenho (50 autocompletes e 50 documentações na ontologia do projeto); verificar que o percentil 95 fica abaixo de 200 ms

## 5. Servidor de linguagem: protocolo

- [x] 5.1 Implementar `cogl/src/cogl/lsp/server.py` com `pygls` por entrada e saída padrão (abrir, mudar, fechar, diagnósticos com espera de 300 ms, autocomplete, documentação, definição), iniciado por `python -m cogl.lsp`; verificar com um cliente LSP de teste em Python que abre um adaptador com erro e recebe os diagnósticos
- [x] 5.2 Reavaliar adaptadores e padrões abertos quando a ontologia da mesma pasta muda; verificar pelo cliente de teste que um tipo apagado na ontologia gera erro no padrão aberto sem salvar
- [x] 5.3 Ignorar arquivos YAML fora dos padrões da COGL; verificar pelo cliente de teste que um YAML qualquer não recebe diagnósticos

## 6. Extensão do VS Code

- [x] 6.1 Criar `cogl/vscode/` (package.json, TypeScript, `vscode-languageclient`, configurações `cogl.pythonPath`, `cogl.filePatterns` e `cogl.docsUrl`) e o script `npm run package`; verificar que gera o `.vsix` e que `cogl/vscode/*.vsix` e `node_modules/` ficam fora do git
- [x] 6.2 Implementar a checagem do pacote ausente, com a mensagem de instalação, e os comandos "COGL: validar pasta da ontologia" e "COGL: abrir documentação"; verificar compilando sem erro e com o roteiro da 6.3
- [x] 6.3 Escrever o roteiro de verificação em `cogl/vscode/README.md` (abrir a ontologia, conferir diagnóstico, autocomplete, documentação, definição e os dois comandos, conferir que o erro não aparece duas vezes com a extensão de YAML e o aviso de pacote ausente) e executá-lo; verificar com `npm test`, que roda o roteiro numa cópia do VS Code pela API do editor, com os 12 passos passando

## 7. Site de documentação

- [x] 7.1 Criar `cogl/src/cogl/grammar/keywords.yaml` (origem, exemplo e nota do LinkML por palavra) e `python -m cogl.refdocs`, que gera `cogl/docs/reference/{ontology,adapter,pattern}.md`; verificar com o teste de palavra sem metadados e o de página desatualizada
- [x] 7.2 Criar `cogl/mkdocs.yml` (tema Material, busca, navegação) e as páginas de início, quick start, conceitos, versões e diferenças em relação ao LinkML e ao STIX, distribuindo o conteúdo de `docs/ontology-language.md`; verificar com `mkdocs build --strict` sem avisos
- [x] 7.3 Escrever os guias de como estender (tipo, relação, lista, mixin, regra, restrição, adaptador, padrão) com exemplos marcados e o teste que extrai e valida cada exemplo; verificar que o teste passa e falha quando um exemplo é quebrado de propósito
- [x] 7.4 Escrever o guia de conferência e comparação de grafo (exportar, `cogl verify`, as classes D01 a D18, `cogl compare`, a conferência na carga) e rodá-lo com os dados sintéticos; verificar que os comandos rodam como escritos e os resultados batem com os mostrados
- [x] 7.5 Escrever a página de configuração do editor (extensão da COGL; uso só com a extensão de YAML, associando as gramáticas) e o quick start com o teste que roda seus comandos numa pasta temporária; verificar que o teste passa
- [x] 7.6 Trocar o conteúdo de `docs/ontology-language.md` por um ponteiro para o site e o comando que o gera, e apontar o link da documentação do servidor para as páginas de referência; verificar que não há outra cópia da referência no repositório e que os links do servidor existem no site gerado

## 8. Integração

- [x] 8.1 Rodar a suíte do projeto e a do pacote; verificar que todos os testes passam, sem pulos, e que a contagem do projeto não caiu em relação à linha de base
- [x] 8.2 Conferir o grafo carregado com `cogl verify` sobre a exportação e com `python3 -m context.verify`; verificar que os dois não acusam defeitos e dão o mesmo resultado
- [x] 8.3 Atualizar `docs/descoberta.md`, `docs/spike/ambiente.md` e os artefatos de `ontology-portal` que citam caminhos movidos (`ontology/language.py`, `ontology/model.py`, `context/verify.py`); verificar que os comandos citados rodam
