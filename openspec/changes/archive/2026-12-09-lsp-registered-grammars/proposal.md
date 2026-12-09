# Proposta: gramáticas do projeto no servidor de linguagem (R15)

## Why

O servidor de linguagem da COGL só confere `ontology.yaml`, os adaptadores e os padrões. O projeto tem outros arquivos com gramática própria, registrada em Python, e neles o erro só aparece ao salvar:

- `ontology/crown_jewels.yaml` (os potes de ouro);
- `cases/*.yaml` (os casos de teste);
- `proposals/**/*.yaml` (as propostas).

Com o R11, a pessoa completa à mão no Editor a declaração de um pote de ouro sugerido. Hoje uma chave errada ou um nível de impacto inválido só aparece quando ela salva.

## What Changes

- **O servidor aceita gramáticas extras.** Nas opções de inicialização vem uma lista, cada item com:
  - o nome do tipo de arquivo;
  - o arquivo da gramática (JSON Schema, como as da COGL);
  - os padrões de arquivo que ele cobre.
- **Arquivos de uma gramática extra recebem:**
  - erros de leitura do YAML e de forma enquanto se digita, com a posição;
  - autocomplete das chaves, com a descrição da gramática;
  - documentação ao passar o mouse sobre uma chave.

  Não recebem as conferências de significado (essas dependem do código do projeto), o lint nem o "ir para a definição".
- **Gramática com problema:** uma gramática que não existe ou não é um JSON Schema válido vira um aviso no primeiro arquivo que a usaria. O servidor segue com as outras.
- **Extensão do VS Code:** a configuração `cogl.grammars` passa a lista ao servidor. O projeto declara as três gramáticas em `.vscode/settings.json`.
- **Editor do portal:** o portal passa a gramática dos potes de ouro ao servidor. O `crown_jewels.yaml` mostra os erros enquanto se digita.
- **Fora desta change:**
  - a conferência de id repetido no `crown_jewels.yaml` continua só ao salvar, porque não é forma;
  - os casos e as propostas não ficam editáveis no portal.

## Capabilities

### New Capabilities

Nenhuma.

### Modified Capabilities

- `cogl-language-server`: gramáticas extras com os padrões de arquivo de cada uma; diagnósticos de forma, autocomplete de chaves e documentação para esses arquivos; aviso de gramática inválida.
- `cogl-editor-extension`: a configuração `cogl.grammars`, passada ao servidor e somada aos arquivos em que a extensão ativa.
- `ontology-editor`: o `crown_jewels.yaml` tem os erros de forma enquanto se digita.

## Impact

- **COGL:** `cogl/src/cogl/lsp/` (workspace, análise e servidor), os testes `cogl/tests/test_lsp_*.py` e `cogl/docs/editor.md`.
- **Extensão do VS Code:** `cogl/vscode/package.json` e `src/extension.ts`.
- **Portal:** `portal/api/lsp.py`, que copia a gramática dos potes de ouro para a pasta da sessão e a passa ao servidor.
- **Projeto:** `.vscode/settings.json`, `docs/portal.md` e o roadmap.
- **Compatibilidade:** sem gramáticas extras, o servidor se comporta como hoje.
