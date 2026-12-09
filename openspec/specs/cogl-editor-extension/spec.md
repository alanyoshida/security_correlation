# cogl-editor-extension Specification

## Purpose

Leva o servidor de linguagem da COGL para o VS Code, para que quem edita a ontologia, os adaptadores e os padrões tenha a ajuda sem configurar nada à mão.

## Requirements

### Requirement: Ativação nos arquivos da COGL
A extensão SHALL ativar o servidor de linguagem quando um arquivo da COGL é aberto (`**/ontology.yaml`, `**/adapters/*.yaml`, `**/patterns/*.yaml`), mantendo o realce de sintaxe de YAML. Os padrões de arquivo SHALL ser configuráveis.

#### Scenario: Abrir a ontologia
- **WHEN** `ontology/ontology.yaml` é aberto no VS Code com a extensão instalada
- **THEN** o servidor inicia e os diagnósticos aparecem no painel de problemas

#### Scenario: Pasta com outro nome
- **WHEN** a pessoa configura o padrão `**/meus-padroes/*.yaml`
- **THEN** os arquivos dessa pasta passam a ser atendidos como padrões

### Requirement: Escolha do Python
A extensão SHALL iniciar o servidor com o interpretador configurado em `cogl.pythonPath`, com padrão para o ambiente virtual do workspace. Se o interpretador não tiver o pacote `cogl` com o servidor, SHALL mostrar uma mensagem com o comando de instalação, sem travar o editor.

#### Scenario: Pacote ausente
- **WHEN** o interpretador configurado não tem o pacote `cogl`
- **THEN** aparece uma mensagem com o comando de instalação, e o arquivo continua editável como YAML comum

### Requirement: Convivência com a extensão de YAML
A extensão SHALL NOT registrar as gramáticas da COGL na extensão de YAML da Red Hat, para que um mesmo erro não apareça duas vezes. Para quem não usa a extensão da COGL, a documentação SHALL explicar como associar as gramáticas aos arquivos na extensão de YAML, com o aviso de que assim só há a conferência de forma.

#### Scenario: Sem diagnóstico repetido
- **WHEN** as duas extensões estão instaladas e um tipo tem `storge`
- **THEN** o erro aparece uma vez no painel de problemas

#### Scenario: Só a extensão de YAML
- **WHEN** alguém segue a página de configuração do editor sem instalar a extensão da COGL
- **THEN** a extensão de YAML passa a completar as palavras e acusar chave desconhecida nos arquivos da COGL

### Requirement: Empacotamento local
A extensão SHALL ser empacotada como arquivo `.vsix` por um comando do repositório e instalada com `code --install-extension`. Ela SHALL NOT ser publicada no marketplace por esta change.

#### Scenario: Instalação a partir do repositório
- **WHEN** a pessoa roda o comando de empacotamento e instala o `.vsix`
- **THEN** a extensão aparece instalada, e ao abrir a ontologia do projeto o autocomplete e a documentação ao passar o mouse funcionam

### Requirement: Comandos da extensão
A extensão SHALL oferecer os comandos "COGL: validar pasta da ontologia", que roda `cogl validate` e mostra o resultado, e "COGL: abrir documentação", que abre o site local de documentação.

#### Scenario: Validar pela paleta
- **WHEN** a pessoa roda "COGL: validar pasta da ontologia"
- **THEN** o resultado aparece no painel de saída da extensão, e os erros também no painel de problemas

### Requirement: Gramáticas do projeto na extensão
A extensão SHALL ter a configuração `cogl.grammars`, uma lista de gramáticas extras com o tipo, o arquivo da gramática e os padrões de arquivo. Ela SHALL passar a lista ao servidor de linguagem e ativar o servidor também nos arquivos desses padrões. O projeto SHALL declarar em `.vscode/settings.json` as gramáticas dos potes de ouro, dos casos e das propostas.

#### Scenario: Caso aberto no VS Code
- **WHEN** a pessoa abre `cases/case-1a368d85c9.yaml` no projeto, com a extensão instalada
- **THEN** o arquivo recebe os erros de forma da gramática dos casos enquanto ela digita

#### Scenario: Sem a configuração
- **WHEN** `cogl.grammars` está vazia
- **THEN** a extensão ativa só nos arquivos da COGL, como antes
