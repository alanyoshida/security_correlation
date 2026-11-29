# Proposal

## Why

A ontologia, os adaptadores, os padrões de investigação e as propostas são escritos num YAML que só existe no código que o lê: não há documento que diga quais palavras existem, o que significam e o que é erro. Os experimentos em `experimentos/padroes-semanticos/` compararam esse YAML com RDFS/OWL/SHACL e com LinkML e levaram à decisão de mantê-lo, em inglês, usando as palavras do LinkML onde o conceito é o mesmo. Eles também mostraram o que falta: o projeto detecta 9 de 18 classes de defeito nos dados do grafo e 6 de 10 no próprio arquivo da ontologia, e o formato não declara as propriedades dos nós nem as listas de valores permitidos.

Esta change transforma o formato numa linguagem especificada, que as pessoas conseguem ler e estender rápido quando o negócio pede um tipo, uma relação ou uma regra nova. Como a virada já obriga a reescrever todos os nomes, o projeto passa inteiro para inglês ao mesmo tempo: dados, código e pastas.

## What Changes

- **Linguagem da ontologia especificada, com o nome COGL (Context Ontology Graph Language).** Um documento de referência e uma gramática legível por máquina dizem quais palavras existem, onde podem aparecer e o que significam. A linguagem ganha um número de versão próprio, separado da versão da ontologia.
- **BREAKING: palavras em inglês, alinhadas ao LinkML.** `pai` vira `is_a`, `abstrato` vira `abstract`, e passam a existir `enums`, `mixins`, `attributes` e `rules` com o sentido que têm no LinkML. A relação continua sendo elemento próprio (`name`, `from`, `to`), e os conceitos de grafo (`storage`, `index`, `transitive`) são palavras da linguagem.
- **BREAKING: conteúdo em inglês.** Nomes de tipos e de relações, propriedades de nós e de arestas, valores de listas, chaves dos adaptadores, dos padrões e das propostas, campos `contexto.*` dos fatos e nomes dos índices passam para inglês. Os dados sintéticos são recarregados; não há dado real a migrar.
- **BREAKING: código Python em inglês.** Nomes de pacotes, módulos, funções, classes e variáveis, comentários, docstrings e mensagens de erro, de log e de linha de comando passam para inglês. Os comandos mudam de nome (`python3 -m contexto.carga` vira `python3 -m context.load`).
- **BREAKING: pastas em inglês.** `ontologia/` vira `ontology/`, `contexto/` vira `context/`, `descoberta/` vira `discovery/`, `sintetico/` vira `synthetic/`, `propostas/` vira `proposals/` (com `pending/`, `approved/`, `rejected/` e `invalid/`), `dados/` vira `data/` e `experimentos/padroes-semanticos/` vira `experiments/semantic-standards/`. As changes e capacidades do OpenSpec também passam a ter nomes em inglês.
- **Recursos novos na linguagem:**
  - propriedades dos nós e das relações declaradas, com tipo de valor e obrigatoriedade;
  - listas de valores permitidos (`enums`);
  - características compartilhadas entre tipos sem parentesco (`mixins`), utilizáveis como origem ou destino de relação;
  - regras condicionais sobre os dados (`rules`), no formato "se um campo vale X, outro é obrigatório ou limitado";
  - restrições de relação declaradas: tipos que precisam ter a relação e relações em que o destino só pode ter uma origem por vez.
- **Conferência do arquivo da ontologia.** O validador passa a recusar palavra desconhecida, valor inválido, referência a tipo inexistente, relação duplicada e ciclo na hierarquia, com mensagem que diz o lugar e o motivo.
- **Conferência dos dados do grafo.** Um verificador confere nós e arestas contra a ontologia e cobre as 18 classes de defeito medidas no experimento. A carga passa a rodá-lo e a informar o resultado.
- **Gramática dos outros arquivos.** Adaptadores de fonte, padrões de investigação e propostas ganham gramática formal. Uma chave digitada errado deixa de passar em silêncio.
- **Migração.** Um comando converte os arquivos de dados para a linguagem nova. Pastas, código, testes, documentação de uso e artefatos das changes em andamento são atualizados.

Fora do escopo:

- Adotar o LinkML ou as ferramentas dele. O arquivo usa as palavras, mas não é um esquema LinkML.
- Exportar a ontologia para OWL, SHACL ou JSON Schema. O gerador do experimento fica onde está.
- Hierarquia de relações, importação de um arquivo de ontologia por outro e expressões calculadas.
- Traduzir o texto da documentação em `docs/` e dos artefatos do OpenSpec, que continuam em português. Os nomes dos arquivos de `docs/` também ficam como estão.
- Traduzir o código e os relatórios do experimento. A pasta muda de nome; o conteúdo fica como registro do que foi feito.
- Trocar os nomes `source`, `since`, `until` e `confidence` pelos do STIX. A correspondência fica só documentada.

## Capabilities

### New Capabilities

- `ontology-language`: palavras, estrutura e significado do arquivo da ontologia (tipos, herança, mixins, propriedades, listas de valores, relações e regras), com versão da linguagem e documento de referência.
- `ontology-validation`: conferência do arquivo da ontologia contra a linguagem, com os erros que precisam ser acusados e a forma das mensagens.
- `graph-validation`: conferência dos nós e das arestas carregados contra a ontologia, com as classes de defeito cobertas e o relatório produzido.
- `file-grammars`: gramática formal dos adaptadores de fonte, dos padrões de investigação e das propostas, a conferência desses arquivos contra ela e a conversão dos arquivos existentes.

### Modified Capabilities

Nenhuma. O projeto ainda não tem specs publicadas em `openspec/specs/`. As capacidades das changes `descoberta-de-ontologia` e `portal-de-ontologia` existem só como deltas, ainda não arquivados; esta change renomeia essas changes e capacidades para inglês e atualiza os nomes citados nelas, sem mudar o comportamento que descrevem.

## Impact

- **Pastas renomeadas:** todas as pastas do projeto com nome em português, listadas em What Changes, e as pastas de change e de capacidade em `openspec/changes/`.
- **Arquivos de dados reescritos:** a ontologia, os padrões, os adaptadores, as propostas e o histórico de versões, quando existir.
- **Código reescrito em inglês:** os pacotes de contexto, descoberta, ontologia e sintético, e os 94 testes em `tests/`, com nomes de arquivo em inglês (`carga.py` vira `load.py`, `test_cenario.py` vira `test_scenario.py`).
- **Código novo:** verificador dos dados do grafo, gramáticas em `ontology/grammar/`, comando de migração e `docs/ontology-language.md`.
- **Dependência nova:** `jsonschema`, para conferir os arquivos contra as gramáticas. É a primeira dependência além do PyYAML.
- **Bancos locais:** Neo4j e Elasticsearch são recarregados com os dados sintéticos, porque rótulos, tipos de relação, propriedades, campos e índices mudam de nome. Os nomes dos contêineres em `docker-compose.yml` não mudam.
- **Comandos e documentação:** todo comando citado em `docs/` e nos artefatos do OpenSpec muda de nome.
- **Outras changes:** `descoberta-de-ontologia`, `portal-de-ontologia` e `spike-grafo-de-contexto` são renomeadas e atualizadas. O portal ainda não foi implementado, então nasce já em inglês.
- **Propostas pendentes:** as 7 propostas pendentes são convertidas de formato e movidas para `proposals/pending/`. Nenhuma é aprovada nem rejeitada por esta change.
- **Memória e referências externas** que citam caminhos antigos, como o relatório do experimento, passam a apontar para caminhos que não existem. O relatório fica como está, e a pasta nova recebe uma nota com a correspondência.
