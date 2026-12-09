## 1. Servidor de linguagem (COGL)

- [x] 1.1 Opções `grammars` na inicialização: leitura, caminho relativo à raiz, conferência do schema e motivo das inválidas
- [x] 1.2 Tipo do arquivo pelo workspace: tipos da COGL primeiro, depois as gramáticas extras na ordem
- [x] 1.3 Diagnósticos de forma, autocomplete de chaves e hover para os arquivos de gramática extra; aviso da gramática inválida

## 2. Clientes

- [x] 2.1 Extensão do VS Code: `cogl.grammars` no `package.json`, padrões somados ao seletor e passados ao servidor
- [x] 2.2 `.vscode/settings.json` do projeto com as gramáticas `crown_jewels`, `case` e `proposal`
- [x] 2.3 Portal: o bridge copia a gramática dos potes de ouro para a sessão e a passa nas opções

## 3. Testes

- [x] 3.1 COGL: arquivo coberto, ordem com os tipos da COGL, sem gramáticas, chave desconhecida, autocomplete, arquivo válido, gramática ausente e inválida
- [x] 3.2 Portal: a sessão do editor publica o erro de forma no `crown_jewels.yaml` e não expõe o caminho do servidor; teste de tela com a chave apagada

## 4. Documentação

- [x] 4.1 `cogl/docs/editor.md`, `docs/portal.md` e o roadmap
