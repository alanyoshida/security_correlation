# Tasks

## 1. Preparação

- [x] 1.1 Fazer o primeiro commit do repositório no estado atual, incluindo as pastas de configuração de agentes (`.agents`, `.claude`, `.hermes`, `.kimi-code`, `.omp`, `.opencode`, `.zcode`); verificar com `git status` e `git ls-files` que `.env` e `dados/` não foram incluídos
- [x] 1.2 Criar `requirements.txt` com PyYAML e `jsonschema` e verificar que `python3 -c "import yaml, jsonschema"` roda no ambiente do projeto
- [x] 1.3 Rodar a suíte atual e registrar a contagem de testes que passam (esperado: 94), para servir de linha de base

## 2. Pastas e módulos em inglês (só renome)

- [x] 2.1 Renomear com `git mv` os pacotes e módulos (`ontologia/` para `ontology/`, `contexto/` para `context/`, `descoberta/` para `discovery/`, `sintetico/` para `synthetic/`, e os arquivos `.py` e `.yaml` dentro deles, conforme a tabela do design), ajustando imports e caminhos sem mudar lógica; verificar que os 94 testes passam
- [x] 2.2 Renomear `propostas/` para `proposals/` com os estados `pending`, `approved`, `rejected` e `invalid`, e `dados/sintetico` para `data/synthetic`, ajustando `.gitignore` e os caminhos padrão dos comandos; verificar que os 94 testes passam e que `git status` não mostra arquivo de `data/`
- [x] 2.3 Renomear os arquivos de teste para inglês (`test_cenario.py` para `test_scenario.py` e os demais); verificar que a suíte encontra e roda os 94 testes
- [x] 2.4 Renomear `experimentos/padroes-semanticos/` para `experiments/semantic-standards/` e as subpastas dele, ajustando as constantes de caminho dos scripts, e acrescentar uma nota com a correspondência dos caminhos antigos; verificar rodando `rodar.py H2`, que não usa banco, e conferindo que o resultado é igual ao gravado
- [x] 2.5 Renomear as changes do OpenSpec (`descoberta-de-ontologia` para `ontology-discovery`, `portal-de-ontologia` para `ontology-portal`, `spike-grafo-de-contexto` para `context-graph-spike`) e as pastas de capacidade delas para inglês, e corrigir as referências cruzadas entre os artefatos; verificar com `openspec list` e `openspec validate` nas três

## 3. Código Python em inglês (sem mudar comportamento)

- [x] 3.1 Traduzir identificadores, comentários, docstrings e mensagens do pacote `ontology/`, sem mexer nas chaves lidas dos arquivos de dados; verificar que os testes do pacote passam e listar as asserções de texto de mensagem que mudaram
- [x] 3.2 Traduzir o pacote `context/` do mesmo jeito; verificar que os testes de adaptadores, cascata, carga por fonte e cenário passam
- [x] 3.3 Traduzir o pacote `discovery/` do mesmo jeito, incluindo os subcomandos e as mensagens da linha de comando; verificar que os testes de unidade da descoberta passam e que `python3 -m discovery --help` mostra os comandos em inglês
- [x] 3.4 Traduzir `synthetic/` e o código dos testes do mesmo jeito; verificar que a suíte completa passa com 94 testes
- [x] 3.5 Procurar identificadores, comentários e docstrings em português que sobraram no código Python fora de `experiments/`, com um teste que lê os tokens de nome, os comentários e as docstrings e procura acentos e uma lista de palavras portuguesas comuns (literais de texto ficam fora, porque misturam mensagens com chaves de dados); revisar as mensagens à mão; verificar que o teste passa

## 4. Tabela de correspondência e gramática da ontologia

- [x] 4.1 Escrever `ontology/grammar/name_map.yaml` (palavras, tipos, relações, propriedades, valores, normalizações, campos e índices), partindo de `experiments/semantic-standards/nomes.py`; verificar por teste que todo nome usado nos arquivos de dados atuais tem correspondente e que nenhum nome novo se repete
- [x] 4.2 Escrever `ontology/grammar/ontology.schema.yaml` com objetos fechados e descrição em cada chave; verificar por teste que `experiments/semantic-standards/comparacao/ontology.yaml`, ajustado às palavras finais e com `language`, é aceito
- [x] 4.3 Escrever um arquivo de exemplo em `tests/data/full_ontology.yaml` que usa todas as palavras da linguagem (mixins, enums, regras, `unique_keys`, `required_from`, `single_source`); verificar por teste que a gramática o aceita

## 5. Leitor e validador da ontologia

- [x] 5.1 Implementar o carregador YAML que recusa chave duplicada; verificar com teste de tipo declarado duas vezes
- [x] 5.2 Implementar a camada de forma: gramática, mensagens no formato "element: key: reason", sugestão da palavra mais parecida e recusa de versão de linguagem desconhecida; verificar com testes de chave digitada errado (`storge`, `abstrct`, `isa`), valor inválido (`storage: graph2`, `transitive: sim`) e palavra antiga em português
- [x] 5.3 Implementar a camada de significado: referências inexistentes, ciclo com e sem raiz, raiz sem `storage` ou `key`, fatos sem `index`, subtipo que redeclara, mixin com `storage`, nomes repetidos; verificar com um teste por cenário de `specs/ontology-validation/spec.md`
- [x] 5.4 Implementar `ontology/model.py`, que devolve o modelo resolvido (ancestrais, mixins, propriedades herdadas, lados de relação expandidos, enums, regras e restrições); verificar com testes de herança de armazenamento, propriedade herdada e mixin como lado de relação
- [x] 5.5 Portar as 10 classes de defeito do terceiro experimento (M01 a M10) mais o ciclo entre tipos filhos como teste; verificar que todas são acusadas, que os quatro controles passam e que todos os erros de um arquivo saem numa execução só
- [x] 5.6 Escrever `docs/linguagem-da-ontologia.md` (cada palavra, onde aparece, significado, origem no LinkML ou própria, exemplo, os três desvios do LinkML, a correspondência com o STIX e a tabela de pastas, módulos e comandos antigos e novos) e o teste que compara as palavras do documento com as chaves da gramática nos dois sentidos; verificar que o teste passa

## 6. Verificador do grafo

- [x] 6.1 Implementar `context/verify.py` com entrada em memória (modelo, nós, arestas) e as checagens embutidas: tipo e relação desconhecidos, tipo abstrato ou mixin, lados não permitidos, nó inexistente, relação de fatos no grafo, propriedades de toda aresta e `until` antes de `since`; verificar com um teste por cenário
- [x] 6.2 Implementar a interpretação de `attributes` (obrigatória, faixa, enum), `rules`, `unique_keys`, `required_from` e `single_source`; verificar com os cenários de `specs/graph-validation/spec.md`, incluindo os casos sem defeito (períodos que não se sobrepõem, chave composta)
- [x] 6.3 Trazer o gerador de defeitos de `experiments/semantic-standards/mutantes.py` para `tests/`, em inglês e com os nomes novos, e escrever o teste de cobertura; verificar 180 de 180 grafos com defeito acusados, nas 18 classes, e 0 de 41 controles acusados
- [x] 6.4 Implementar o leitor do Neo4j (só leitura), o relatório por classe e o comando `python3 -m context.verify`; verificar que o código de saída é zero sem defeito e diferente de zero com defeito, usando um grafo de teste em memória

## 7. Gramática dos outros arquivos

- [x] 7.1 Escrever `adapter.schema.yaml`, `pattern.schema.yaml` e `proposal.schema.yaml` em `ontology/grammar/`, com as chaves em inglês e "um valor ou uma lista" onde o formato atual aceita; verificar por teste que os objetos são fechados e que toda chave tem descrição
- [ ] 7.2 Ligar as gramáticas à validação de adaptadores, padrões e propostas, mantendo depois delas as conferências de significado existentes; verificar com testes de chave errada, chave obrigatória ausente, valor fora da lista e relação inexistente num salto
- [x] 7.3 Escrever o teste de erros de digitação (cada chave dos dois primeiros níveis renomeada, um arquivo por vez) sobre exemplos em `tests/data/`; verificar que todos são rejeitados
- [x] 7.4 Acrescentar ao documento de referência as seções de adaptador, padrão e proposta e estender o teste de coerência para as quatro gramáticas; verificar que o teste passa

## 8. Conversão dos dados e troca do código

- [x] 8.1 Implementar `ontology/migrate.py`, que troca palavras e nomes pela tabela de correspondência preservando comentários e ordem, recalcula a assinatura das propostas e não faz nada em arquivo já convertido; verificar com teste sobre cópias dos arquivos atuais e com segunda execução sem alteração
- [ ] 8.2 Converter a ontologia, os 2 padrões, os 4 adaptadores e as 7 propostas pendentes; verificar que a contagem de tipos (27), relações (16), adaptadores, padrões e propostas é a mesma e que as 7 propostas continuam em `proposals/pending/` com estado pendente
- [ ] 8.3 Enriquecer a ontologia convertida com `attributes`, `enums`, a regra de confiança, `unique_keys`, `required_from` e `single_source`, e atualizar o marcador para `# --- Approved by proposal ---`; verificar que o validador não acusa nada, que o marcador aparece uma vez dentro de `relationships` e que o teste de equivalência (tipos, pais, abstratos, armazenamentos, índices, chaves e pares origem-destino iguais aos de antes, pela tabela) passa
- [ ] 8.4 Trocar `ontology/validate.py` e `ontology/normalizations.py` para o modelo resolvido e os nomes novos; verificar que `python3 ontology/validate.py` sai com zero no repositório convertido e que o teste de ontologia e gerador passa
- [ ] 8.5 Trocar `synthetic/` para produzir tipos, propriedades e campos com os nomes novos; verificar que o gerador roda e que os arquivos gerados não têm nome da tabela antiga, com um teste que procura cada um
- [ ] 8.6 Trocar `context/` para o modelo resolvido, as propriedades de aresta e os campos `context.*`; verificar que os testes de adaptadores, cascata, carga por fonte e cenário passam
- [ ] 8.7 Ligar o verificador ao final da carga e incluir a contagem por classe no resumo, sem desfazer a carga quando houver defeito; verificar com teste que planta um defeito e confere o resumo e os dados carregados
- [ ] 8.8 Trocar `discovery/` para os nomes novos e fazer as propostas geradas passarem pela gramática; verificar que os testes de unidade da descoberta passam
- [ ] 8.9 Trocar a função de edição da ontologia para escrever a relação na linguagem nova e validar o arquivo editado pelas duas camadas, restaurando o arquivo se falhar; verificar com teste de aprovação de relação nova e de relação que cita tipo inexistente
- [ ] 8.10 Conferir que nenhum nome de dado antigo sobrou no código nem nos arquivos de dados, com um teste que procura cada termo da coluna antiga da tabela fora de `experiments/`, `openspec/` e `docs/`; verificar que o teste passa

## 9. Documentação e outras changes

- [ ] 9.1 Atualizar `docs/descoberta.md`, `docs/spike/` e os demais documentos onde citam pastas, comandos, chaves, tipos, relações, campos ou índices antigos, mantendo o texto em português; verificar que os comandos documentados rodam como escritos
- [ ] 9.2 Atualizar os nomes citados nos artefatos de `ontology-discovery`, `ontology-portal` e `context-graph-spike`, sem mudar o comportamento descrito; verificar com `openspec validate` nas três
- [ ] 9.3 Acrescentar ao documento de referência o roteiro "como acrescentar um tipo, uma relação, uma lista de valores e uma regra"; verificar seguindo o roteiro num arquivo de teste e validando o resultado

## 10. Integração

- [ ] 10.1 Recarregar o Neo4j e o Elasticsearch locais com os dados sintéticos gerados na linguagem nova; verificar que a carga termina e que o resumo traz zero defeito do verificador
- [ ] 10.2 Rodar a suíte completa; verificar que os 94 testes da linha de base passam com os nomes traduzidos e listar qualquer teste cuja asserção de comportamento mudou, com o motivo
- [ ] 10.3 Rodar a validação do repositório e os testes de integração da descoberta contra os bancos recarregados; verificar que passam e que as 7 propostas pendentes não mudaram de estado
- [ ] 10.4 Executar um padrão de investigação de ponta a ponta (T1071) e comparar o resultado com o de antes da virada pela tabela de correspondência; verificar que entidades, saltos e fatos são os mesmos
- [ ] 10.5 Conferir que nenhuma pasta com nome em português sobrou no projeto, fora das pastas de configuração de agentes; verificar com `find . -type d` filtrado
