# Design

## Context

Motivação e escopo estão em `proposal.md`. O que molda o desenho:

- **A ontologia é lida como dicionário cru.** `ontologia/validar.py` faz `yaml.safe_load` e devolve o dicionário. Dez arquivos do projeto leem esse dicionário em 37 pontos, com as chaves em português (`onto["tipos"]`, `rel["de"]`, `spec.get("pai")`).
- **A descoberta edita o arquivo como texto.** `descoberta/decisao.py` acrescenta a relação aprovada abaixo de um marcador de comentário e sobe a versão com uma expressão regular, para não perder os comentários.
- **Os nomes da ontologia estão nos bancos.** Tipos são rótulos do Neo4j, relações são tipos de aresta, e as propriedades de aresta (`fonte`, `desde`, `ate`, `confianca`) e os campos `contexto.*` do Elasticsearch aparecem em consultas escritas à mão em `contexto/ferramentas.py` e `contexto/carga.py`.
- **Não há dado real.** Tudo no Neo4j e no Elasticsearch locais vem de `sintetico/gerar.py`. O repositório não tem commit, e não há proposta aprovada nem rejeitada, só 7 pendentes.
- **O validador atual tem 38 linhas** e acusa 6 das 10 classes de defeito do arquivo. Ciclo na hierarquia sai como exceção, não como erro. Os dados do grafo são conferidos só no que a carga rejeita (9 de 18 classes).
- **Já existe material do experimento:** a ontologia em inglês (`experimentos/padroes-semanticos/comparacao/ontology.yaml`), a tabela de tradução (`nomes.py`), o gerador de defeitos (`mutantes.py`) e um verificador em Python que chegou a 18 de 18 classes com 68 linhas (`validadores.py`, função `v1`).
- **Dependências:** hoje só a biblioteca padrão e o PyYAML.

## Goals / Non-Goals

**Goals:**

- Uma pessoa acrescenta um tipo, uma relação, uma lista de valores ou uma regra condicional editando só o YAML.
- Um erro de escrita em qualquer dos quatro tipos de arquivo é acusado com lugar e motivo.
- O resto do código lê a ontologia por um único ponto, que entrega o modelo já resolvido.
- Uma migração futura para LinkML fica mecânica onde os conceitos coincidem.

**Non-Goals:**

- Compatibilidade com as ferramentas do LinkML.
- Remodelar a ontologia. O conteúdo migrado é o de hoje. Mixins entram na linguagem e nos testes, mas a ontologia do projeto só passa a usá-los quando houver necessidade.
- Manter os dois formatos funcionando ao mesmo tempo.
- Medir desempenho do verificador em grafo grande.

## Decisions

### 1. Linguagem própria com vocabulário do LinkML, sem compatibilidade

O arquivo usa as palavras do LinkML com o mesmo sentido, mas a estrutura é nossa: `types` no lugar de `classes`, e `relationships` como lista com `name`, `from` e `to`.

```yaml
language: "1.0"
version: 0.2.0

enums:
  AccessLevel: {permissible_values: {read: {}, write: {}, admin: {}}}

edge_properties:
  attributes:
    source: {required: true, description: System of origin.}
    since: {range: datetime, required: true}
    until: {range: datetime}
    confidence: {range: float, minimum_value: 0, maximum_value: 1}
  rules:
    - description: An inferred relationship must say how confident it is.
      preconditions: {slot_conditions: {source: {equals_string: inferred}}}
      postconditions: {slot_conditions: {confidence: {required: true}}}

types:
  Resource:
    abstract: true
    storage: graph
    key: provider_id
    attributes: {environment: {}, cloud_provider: {}}
  Compute: {is_a: Resource, abstract: true}
  Image:
    storage: graph
    key: digest
    attributes: {digest: {required: true}, tag: {}}
    unique_keys: {image_digest: [digest]}

relationships:
  - name: ACCESSES
    from: [Identity]
    to: [Resource]
    attributes: {level: {range: AccessLevel, required: true}}
  - name: LOCATED_IN
    from: [Resource, Identity]
    to: [Scope]
    required_from: [Resource]
  - name: HAS_ADDRESS
    from: [Resource]
    to: [NetworkAddress]
    single_source: true
```

- **Por quê:** a leitura por pessoas foi o critério da decisão. No experimento, a relação como classe do LinkML ocupou 10 linhas onde a nossa ocupa 4.
- **Alternativa descartada: LinkML com extensão.** Avaliada em três testes; ver `experimentos/padroes-semanticos/RELATORIO.pdf`.
- **Alternativa descartada: manter as palavras em português ou inventar palavras em inglês.** Perde o reconhecimento por quem conhece LinkML e fecha a porta da migração.
- **Onde nos afastamos do LinkML,** o documento de referência diz. São três pontos: `unique_keys` é um mapa de nome para lista de propriedades; as regras aceitam só seis condições; `mixins` vale também como lado de relação.

### 2. O que passa para inglês e o que fica

| Passa para inglês | Fica em português |
|---|---|
| Palavras da linguagem; nomes de tipos, relações, enums e seus valores | Texto da documentação em `docs/` e nomes desses arquivos |
| Propriedades de nós e de arestas no Neo4j; campos `context.*` e nomes de índice no Elasticsearch | Artefatos do OpenSpec (o texto; as pastas passam para inglês) |
| Chaves e valores fixos de adaptadores, padrões e propostas; nomes das normalizações | Textos livres dentro dos arquivos (perguntas, resumos, justificativas) |
| Código Python: pacotes, módulos, funções, classes, variáveis, comentários e docstrings | Código, protocolos e relatórios do experimento (só a pasta muda) |
| Mensagens de erro, de log e de linha de comando | Nomes dos campos das fontes brutas, que vêm de fora |
| Pastas do projeto e pastas de change e de capacidade do OpenSpec | |

- **Por quê:** o que é contrato de dados, código ou caminho fica numa língua só, a mesma de quem vai ler o projeto de fora. A documentação é para o time e continua em português.
- **Tabela única.** A correspondência de nomes de dados fica em `ontology/grammar/name_map.yaml`, usada pelo conversor e publicada no documento de referência. Ela parte de `experiments/semantic-standards/nomes.py` e de `comparacao/ontology.yaml`. A correspondência de pastas, módulos e comandos fica numa tabela no documento de referência, para quem procura um caminho antigo.
- **`source`, `since`, `until`, `confidence`** são os nomes das propriedades de aresta. A correspondência com o STIX (`created_by_ref`, `start_time`, `stop_time`, `confidence`) entra no documento de referência, sem efeito no código.

Pastas e módulos principais:

| Antes | Depois |
|---|---|
| `ontologia/` (`ontologia.yaml`, `adaptadores/`, `padroes/`, `validar.py`, `normalizacoes.py`) | `ontology/` (`ontology.yaml`, `adapters/`, `patterns/`, `validate.py`, `normalizations.py`) |
| `contexto/` (`carga.py`, `adaptar.py`, `cascata.py`, `ferramentas.py`, `investigar.py`, `armazenamentos.py`) | `context/` (`load.py`, `adapt.py`, `cascade.py`, `tools.py`, `investigate.py`, `stores.py`) |
| `descoberta/` (`decisao.py`, `propostas.py`, `relacoes.py`, `mapeamentos.py`, `perfil.py`, `avaliar.py`, `espaco.py`, `teste.py`, `limites.yaml`) | `discovery/` (`decision.py`, `proposals.py`, `relationships.py`, `mappings.py`, `profile.py`, `evaluate.py`, `workspace.py`, `trial.py`, `thresholds.yaml`) |
| `sintetico/gerar.py` | `synthetic/generate.py` |
| `propostas/pendentes/`, `aprovadas/`, `rejeitadas/`, `invalidas/` | `proposals/pending/`, `approved/`, `rejected/`, `invalid/` |
| `dados/sintetico/` | `data/synthetic/` |
| `experimentos/padroes-semanticos/` | `experiments/semantic-standards/` |
| `openspec/changes/descoberta-de-ontologia/`, `portal-de-ontologia/`, `spike-grafo-de-contexto/` | `ontology-discovery/`, `ontology-portal/`, `context-graph-spike/` |

Os nomes finais de cada módulo são decididos na tarefa de tradução daquele pacote; a tabela é o ponto de partida.

### 3. Gramática em JSON Schema, escrita em YAML

Quatro arquivos em `ontology/grammar/`: `ontology.schema.yaml`, `adapter.schema.yaml`, `pattern.schema.yaml` e `proposal.schema.yaml`. Todo objeto é fechado (`additionalProperties: false`), e cada chave tem `description`.

- **Por quê JSON Schema:** é padrão, tem validador maduro em Python e o experimento mostrou que esse tipo de gramática aceita todos os arquivos reais e rejeita 309 de 309 erros de digitação.
- **Dependência:** `jsonschema`. O projeto ganha um `requirements.txt` com ela e o PyYAML.
- **Alternativa descartada: escrever a gramática em LinkML.** Funcionou no experimento, mas traz 83 pacotes para fazer o que o JSON Schema faz.
- **Alternativa descartada: validador de forma escrito à mão.** É o que existe hoje, e é por isso que chave errada passa.
- **Sugestão de palavra:** quando a gramática acusa chave desconhecida, o validador procura a mais parecida entre as aceitas naquele ponto com `difflib` e põe na mensagem.
- **Chave duplicada:** o JSON Schema não vê, porque o YAML já chegou resolvido. A leitura usa um carregador do PyYAML que recusa chave repetida.
- **Mensagens:** o validador reescreve os tipos de erro do JSON Schema que usamos (chave desconhecida, obrigatória ausente, tipo errado, valor fora da lista) no formato "element: key: reason", em inglês.

### 4. Conferência em duas camadas

A validação de qualquer arquivo roda nesta ordem e junta os erros:

1. **Forma:** carregador sem chave duplicada e gramática.
2. **Significado:** o que a gramática não expressa. Na ontologia: referências, ciclo, raiz sem `storage`, subtipo que redeclara, nomes repetidos entre tipos e enums. Nos outros arquivos: as conferências que hoje estão em `validar_padrao` e `validar_adaptador`.

Se a camada 1 falha, a 2 não roda, porque dependeria de estrutura que não está garantida. O ciclo é detectado percorrendo `is_a` com conjunto de visitados e vira erro comum.

### 5. Um leitor que entrega o modelo resolvido

`ontology/model.py` passa a ser o único ponto de leitura. Ele valida, resolve e devolve um objeto com:

- tipos, cada um com ancestrais, mixins aplicados, armazenamento, índice e chave já herdados, e propriedades acumuladas;
- relações por nome, com os lados expandidos para o conjunto de tipos concretos aceitos;
- enums, regras e restrições.

Os 37 usos do dicionário cru passam a usar esse objeto. Funções que hoje estão em `validar.py` e são usadas fora dele (`ancestrais`, `mesma_linhagem`, `compativel`) viram métodos do modelo (`ancestors`, `same_lineage`, `accepts`).

- **Por quê:** com mixins e herança de propriedades, "quais tipos esta relação aceita" deixa de estar escrito no bloco da relação. Resolver uma vez evita que cada módulo reimplemente a regra.
- **Alternativa descartada: trocar só as chaves e continuar com o dicionário cru.** É menos trabalho agora, mas espalha a lógica de herança e de mixin por dez arquivos.

### 6. Verificador do grafo genérico

`context/verify.py` recebe o modelo e os nós e arestas, e devolve defeitos classificados. Nenhuma regra da ontologia tem código próprio: o verificador interpreta `attributes`, `rules`, `unique_keys`, `required_from` e `single_source`.

- **Entrada em memória.** A função principal recebe listas de nós e arestas. Um leitor separado as busca no Neo4j, só com leitura. Isso deixa os testes sem banco.
- **Embutido na linguagem, sem declaração:** tipo e relação desconhecidos, lados não permitidos, nó inexistente, relação de fatos no grafo, `until` antes de `since`. Valem sempre.
- **Classes de defeito:** os mesmos 18 códigos do experimento (D01 a D18), para que a medida seja comparável.
- **Teste de cobertura:** o gerador de defeitos do experimento vai para `tests/`, adaptado aos nomes novos. Ele planta cada classe em 10 lugares e gera os 41 controles. O teste exige 180 de 180 acusados e 0 de 41 controles acusados.
- **Na carga:** roda ao final e entra no resumo. Não desfaz nada, porque a carga já tem o seu caminho de rejeição, e fonte real suja não pode impedir o carregamento do resto.

### 7. Regras condicionais: seis condições

`equals_string`, `equals_number`, `required`, `minimum_value`, `maximum_value` e `range`, sempre sobre propriedades do próprio nó ou da própria aresta.

- **Por quê só isso:** cobre o que os dados pediram até agora, e cada condição tem significado óbvio. Comparar duas propriedades, olhar vizinhos ou contar ficam com as restrições nomeadas (`unique_keys`, `required_from`, `single_source`) ou com as checagens embutidas.
- **Regra que não couber** entra como palavra nova da linguagem, com versão, documento e teste. Não haverá expressão livre nem trecho de código dentro do YAML.

### 8. Migração em etapas que não misturam renomear com mudar comportamento

Não há período com dois formatos de dados. A ordem separa o que é só renomear (refatoração, testes iguais) do que muda comportamento (linguagem nova):

1. **Primeiro commit** do repositório no estado atual, com as pastas de configuração de agentes, sem `.env` e sem `dados/`.
2. **Pastas e módulos em inglês**, com `git mv` e ajuste dos imports e dos caminhos. Nenhuma linha de lógica muda. Aceite: os 94 testes passam.
3. **Identificadores, comentários, docstrings e mensagens em inglês**, um pacote por vez. Os arquivos de dados ainda estão em português, então as chaves lidas (`onto["tipos"]`) não mudam nesta etapa. Aceite por pacote: os testes daquele pacote passam; asserções sobre texto de mensagem mudam junto e são listadas.
4. **Linguagem nova**: gramáticas, leitor, validador e verificador, escritos já em inglês e testados contra a ontologia em inglês, sem tocar no que roda.
5. **Conversão dos dados** (`ontology/migrate.py`), que troca palavras e nomes pela tabela de correspondência. Trabalha linha a linha sobre chaves e valores conhecidos, para preservar comentários e ordem. É idempotente: se o arquivo já declara `language`, não faz nada.
6. **Enriquecimento manual** da ontologia convertida: `attributes`, `enums`, `rules`, `unique_keys`, `required_from` e `single_source`, a partir do que `comparacao/ontology.linkml.yaml` e `shapes-*.ttl` do experimento já declaram.
7. **Troca do código para o modelo resolvido e os nomes de dados novos**, módulo por módulo.
8. **Recarga dos bancos locais** e execução completa dos testes.

- **Por quê nessa ordem:** quando um teste quebra, a etapa diz se a causa é renome, tradução ou comportamento. Misturar as três num commit só torna a revisão impossível.
- **Critério de aceite final:** os 94 testes de hoje passam com os nomes traduzidos e as mesmas asserções de comportamento. Teste que muda de asserção é listado na tarefa, com o motivo.
- **Alternativa descartada: aceitar os dois formatos de dados por um tempo.** Dobraria o leitor e o validador para proteger dados que não existem.
- **Alternativa descartada: traduzir o código numa change separada, depois.** Seria tocar os mesmos arquivos duas vezes, e a etapa 7 já reescreve boa parte deles.
- **Assinatura das propostas:** é um resumo do conteúdo. O conversor a recalcula depois de traduzir. Como não há proposta rejeitada, nenhuma decisão anterior depende da assinatura antiga.
- **Rollback:** reverter os commits da change, que são separados por etapa, e recarregar os dados sintéticos.

### 9. Edição automática pela descoberta

A função de edição da ontologia (hoje `editar_ontologia`) continua editando texto abaixo do marcador, agora escrevendo `name`, `from`, `to`, `description` e `proposal`, e subindo `version`. O marcador passa a ser `# --- Approved by proposal ---`. Depois de editar, a aprovação valida o arquivo pelas duas camadas; hoje valida só pelo validador de 38 linhas.

### 10. Documento de referência conferido por teste

`docs/linguagem-da-ontologia.md` tem, para cada palavra, onde aparece, o que significa, se vem do LinkML e um exemplo. Um teste extrai as chaves das quatro gramáticas e compara com as palavras documentadas, nos dois sentidos. Isso impede que a linguagem cresça sem documento.

## Risks / Trade-offs

- **A virada toca quase todos os arquivos** → etapas separadas (decisão 8), commits por etapa e por pacote, cada um com seus testes passando, e só recarregar os bancos no fim.
- **Caminhos antigos citados fora do código** (memória dos agentes, relatório do experimento, documentos já enviados) deixam de existir → a tabela de pastas no documento de referência e uma nota na pasta do experimento dizem onde cada coisa foi parar.
- **Tradução de identificadores pode mudar comportamento por engano** (um nome trocado pela metade, uma chave de dicionário confundida com variável) → a etapa 3 não toca nas chaves dos dados, e a suíte roda a cada pacote.
- **Mesma palavra do LinkML com comportamento diferente confunde quem conhece LinkML** → os três desvios ficam numa seção própria do documento de referência.
- **A linguagem pode crescer até virar outra LinkML** → nenhuma palavra entra sem gramática, documento e teste (decisão 10), e a lista de condições das regras é fechada (decisão 7).
- **Preservar comentários com conversor de linha é frágil** → o conversor só precisa rodar uma vez, sobre 14 arquivos conhecidos; o resultado é revisado à mão e validado pelas gramáticas.
- **Os artefatos de `portal-de-ontologia` foram escritos com os nomes antigos** → renomear e atualizar os artefatos nesta change, antes de o portal começar.
- **`required_from` em `LOCATED_IN` pode acusar dados reais incompletos** → o verificador informa e não bloqueia a carga; a contagem por classe mostra o tamanho do problema.
- **Primeira dependência além do PyYAML** → `jsonschema` é pequena e só é usada na validação; a leitura para investigação continua funcionando com o modelo já validado.
- **O verificador lê o grafo inteiro em memória** → aceitável no spike (132 nós, 236 arestas); escala fica como questão aberta.

## Migration Plan

As etapas da decisão 8, cada uma em seus commits. Os bancos locais só são recarregados na etapa 8, com `python3 -m synthetic.generate` e `python3 -m context.load`. Antes disso, os dados carregados continuam com os nomes antigos e só são lidos pelos testes de integração.

Rollback: reverter os commits da change e recarregar os dados sintéticos.

## Open Questions

- **Escala do verificador.** Em grafo real, ler tudo em memória pode não servir. A alternativa é traduzir cada restrição em uma consulta Cypher. Fica para a etapa 2 do spike, quando houver volume real.
- **Página gerada da ontologia.** O portal vai mostrar a ontologia; se ele deve gerar essa página a partir do modelo resolvido é decisão da change `ontology-portal`.
