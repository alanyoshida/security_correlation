## ADDED Requirements

### Requirement: Gramáticas do projeto na extensão
A extensão SHALL ter a configuração `cogl.grammars`, uma lista de gramáticas extras com o tipo, o arquivo da gramática e os padrões de arquivo. Ela SHALL passar a lista ao servidor de linguagem e ativar o servidor também nos arquivos desses padrões. O projeto SHALL declarar em `.vscode/settings.json` as gramáticas dos potes de ouro, dos casos e das propostas.

#### Scenario: Caso aberto no VS Code
- **WHEN** a pessoa abre `cases/case-1a368d85c9.yaml` no projeto, com a extensão instalada
- **THEN** o arquivo recebe os erros de forma da gramática dos casos enquanto ela digita

#### Scenario: Sem a configuração
- **WHEN** `cogl.grammars` está vazia
- **THEN** a extensão ativa só nos arquivos da COGL, como antes
