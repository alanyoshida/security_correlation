# Design

## Context

O que já existe e serve de base:

- **Ontologia e carga.** A ontologia (`ontology/ontology.yaml`) declara os tipos e as relações. A carga (`context/load.py`) lê o inventário (`graph.json`), a planilha de unidades de negócio (`spreadsheet.csv`), as fontes brutas pelos adaptadores, os riscos e os incidentes.
- **Arestas com tempo.** As arestas do grafo têm `source` e `since/until`, e `context.tools.traverse` só usa as que estão em vigor no horário.
- **Padrões.** Um padrão anda salto a salto a partir de um conjunto inicial. Cada linha da travessia tem `from`, `node`, `edge` e `depth`, então dá para remontar as cadeias. Um grupo de fatos pode ter `target: start` desde a mudança anterior.
- **Fatos no Elasticsearch.** Os achados ficam lá, com `context.target.id`, `vulnerability.severity` e `context.public_exploit`.
- **Propostas de edição** (`discovery/edit.py`): só aceitam `ontology.yaml` e `patterns/*.yaml` (`EDITABLE`). A validação usa `cogl.checks.validate_folder`, e `materialize` gera a pasta editada para uma proposta em teste.
- **Gramáticas do projeto.** O projeto registra gramáticas próprias com `cogl.language.register_grammar`, como faz `discovery` para as propostas.
- **O que os dados sintéticos já têm:**
  - a `api-checkout-role` escreve no `db-pagamentos` e lê o `comprovantes-pagamentos`;
  - a `bastion-pagamentos-role` lê os dois;
  - o repositório do `api-checkout` tem a RCE crítica com exploit público (ACH-SYNT-00001);
  - o `comprovantes-pagamentos` tem o achado de bucket público (ACH-SYNT-00006).

## Goals / Non-Goals

**Goals:**
- Exposição e potes de ouro como dados do grafo, com fonte, tempo e proposta em teste, iguais às outras arestas.
- O caminho de ataque como um padrão da COGL. Assim ele é testável por casos e muda por proposta de edição, sem uma linguagem nova de busca de caminhos.
- Uma nota reproduzível, com os pesos em arquivo e os fatores visíveis.

**Non-Goals:**
- Enumerar todos os caminhos possíveis do grafo. Só contam os da forma do padrão.
- Probabilidade de ataque ou uma nota no estilo CVSS: a nota é uma ordem de prioridade, não uma medida de risco.
- Adaptadores reais de exposição.

## Decisions

### D1. `Internet` como nó, exposição como aresta
**Escolha:** um nó único `internet` e a aresta `EXPOSES`, com porta, protocolo, regra, fonte e `since/until`.

**Alternativa descartada:** um atributo `public: true` no recurso. Ele não diria por onde nem desde quando, e não daria para pôr em teste uma proposta que fecha uma regra.

**O que isso permite:** com a aresta, a exposição entra na travessia com o mesmo filtro de tempo e a mesma marca de teste das outras.

**A relação:** `EXPOSES` vai de `Internet` para `[EntryPoint, Compute, DataStore]`. Um `Compute` aceita IP público direto, e um `DataStore` aceita bucket público.

**Os tipos novos:**
- `EntryPoint` fica abaixo de `Network`, com `kind` num enum `EntryPointKind`: `load_balancer`, `ingress`, `api_gateway`, `public_ip`.
- `Internet` é um tipo raiz, sem atributos além do nome.

### D2. Potes de ouro num arquivo da pasta da ontologia, mudando por proposta de edição
**Escolha:** o arquivo `ontology/crown_jewels.yaml`, com uma gramática própria (`crown_jewels.schema.yaml`) registrada pelo projeto em `context/__init__.py`. O formato:

```yaml
crown_jewels:
  - id: dados-de-cartao
    name: Dados de cartão
    reason: Dados de titulares de cartão; PCI-DSS.
    impact: {confidentiality: high, integrity: medium, availability: low}
    owner: time-pagamentos@exemplo.test
    designates:
      - {name: db-pagamentos, scope: pagamentos-prod}
      - {id: "arn:aws:s3:::comprovantes-pagamentos"}
```

Na proposta de edição:
- `EDITABLE` passa a aceitar `crown_jewels.yaml`;
- `create_edit` e `approve_edit` validam o arquivo com a gramática;
- `reload_hint` diz que a aprovação exige recarregar as declarações.

**Alternativas descartadas:**
- **Uma planilha externa, como a das unidades de negócio:** sem revisão nem teste.
- **Um tipo novo de proposta:** duplica o ciclo que a edição já tem.
- **Um atributo `criticality` no recurso:** não agrupa recursos sob um motivo e um dono, nem diz o motivo.

**Por que na pasta da ontologia:** para que `materialize` já o inclua na cópia de uma proposta em teste.

### D3. A carga das declarações
`context/load.py` ganha um passo depois do inventário:

1. lê `crown_jewels.yaml` da pasta da ontologia em uso;
2. resolve cada alvo: o ID direto, ou o par nome e escopo por `LOCATED_IN`;
3. cria os nós `CrownJewel` (`id: crown-jewel:<id>`) e as arestas `DESIGNATES`, com `source: declaration`, `since` igual ao horário da carga e `ontology_version`;
4. põe os alvos não resolvidos no resumo, como defeito `crown_jewel_target_missing`.

**Proposta em teste:** uma edição em teste não grava `DESIGNATES` no grafo, pelo mesmo princípio de uma edição em teste não escrever nos bancos. Os caminhos leem as declarações da pasta materializada (D4), e os destinos que só existem na edição aparecem marcados como em teste.

### D4. O caminho como padrão da COGL, as cadeias remontadas pelo servidor
O padrão `ontology/patterns/CAMINHO-ATAQUE.yaml` (`start_type: Internet`) tem estes saltos:

| Salto | Relação |
|---|---|
| `entry` | `EXPOSES` → `EntryPoint` |
| `exposed_compute` | `EXPOSES` → `Compute` |
| `exposed_data` | `EXPOSES` → `DataStore` |
| `routed` | `entry` `ROUTES_TO` → `Compute` |
| `image` | `RUNS_IMAGE`, a partir de `exposed_compute` e `routed` |
| `repository` | `BUILT_FROM` |
| `identity` | `USES_IDENTITY` |
| `assumable` | `CAN_ASSUME`, `max_depth` 3 |
| `reach` | `ACCESSES`, a partir de `identity` e `assumable` |

Os grupos de fatos são os achados de `exposed_compute`, `routed`, `image`, `repository` e `exposed_data`.

O destino não é um salto do padrão. Ele vem das declarações da pasta da ontologia em uso (a vigente ou a materializada de uma edição em teste), resolvidas para IDs como na carga (D3). Assim um pote de ouro em teste vale nos caminhos sem gravar nada, e as arestas `DESIGNATES` do grafo servem para explorar e ver.

`context/attack_paths.py`:

1. **Travessia.** Roda `traverse` a partir de `["internet"]` no horário, com a proposta.
2. **Cadeias.** Remonta as cadeias seguindo `from` de trás para frente. Uma cadeia vale se termina em `reach` ou em `exposed_data` num recurso designado.
3. **Fatos.** Busca os achados dos grupos com `search_facts_with_totals`, num limite alto, indexados por `context.target.id`.
4. **Explorabilidade.** Marca o passo de computação (o exposto, ou o roteado, mais a imagem e o repositório dele) como explorável quando há um achado aberto com `public_exploit` ou com severidade `critical`.
5. **Nota.** Calcula a nota (D5) e devolve os caminhos ordenados, cada um com os passos (nó, aresta, fonte), os achados que o tornam explorável, o pote de ouro e os fatores.

**Alternativa descartada:** uma consulta Cypher de caminhos variáveis escrita no código. Fica fora dos padrões, sem caso de teste e sem proposta de edição. O padrão também deixa o agente e a tela de travessia usarem o mesmo caminho.

**Limite:** `MAX_PATHS = 200` caminhos, com o total contado. O `CAN_ASSUME` fica limitado a 3 no padrão.

### D5. A nota
`nota = round(100 × exposição × explorabilidade × impacto × acesso)`, com cada fator entre 0 e 1. Os pesos ficam em `context/attack_paths.yaml`:

- **exposição:**
  - `load_balancer`, `api_gateway` e `ingress`: 1,0;
  - `public_ip`: 0,9;
  - `DataStore` direto: 1,0.
- **explorabilidade:**
  - exploit público: 1,0;
  - crítico sem exploit: 0,7;
  - nenhum: 0,2 (o caminho é "potencial");
  - `DataStore` exposto direto: 1,0, porque o dado está aberto.
- **impacto:** o maior entre confidencialidade, integridade e disponibilidade, com alto 1,0, médio 0,6 e baixo 0,3.
- **acesso:** `admin` 1,0, `write` 0,8, `read` 0,6. Um `DataStore` exposto direto conta como `read`.

**Resultado esperado no cenário:**

| Caminho | Nota | Conta |
|---|---|---|
| `api-checkout` até `db-pagamentos` | 80 | 1 × 1 × 1 × 0,8 |
| bucket `comprovantes-pagamentos` exposto | 60 | 1 × 1 × 1 × 0,6 |
| bastion até os dois | 11 | 0,9 × 0,2 × 1 × 0,6 |

### D6. Endpoint e tela
`GET /api/attack-paths?at=&proposal=&crown_jewel=&limit=` (papel leitor) devolve `{paths, total, omitted, crown_jewels, factors}`.

A tela "Caminhos de ataque" mostra:
- a lista ordenada, com a nota, os quatro fatores, os passos e os achados;
- o caminho selecionado no `GraphView`, com o layout `breadthfirst`;
- a lista de potes de ouro, com os alvos não resolvidos.

### D7. Triagem
**No servidor:** depois de entregue o relatório, o servidor busca os caminhos que passam pelo recurso do alerta (o ponto de partida, ou o salto `resource` do `TRIAGEM-IP`) ou pela identidade dele (o salto `identity`), nas travessias do padrão de triagem da execução. Não basta terminar num recurso que a identidade também alcança: os caminhos do bastion até o `db-pagamentos` não passam pelo alerta do `api-checkout`. Eles vão no relatório como `attack_paths` (no máximo 10, com o total).

**No agente:** a triagem ganha a ferramenta `attack_paths(entity_ids, at)`, somente leitura. Ela fica fora de `TOOL_SPECS`, como `check_pattern`, então o servidor MCP não muda.

**Na tela:** a de triagem mostra os caminhos com o link "Ver na tela de caminhos".

### D8. Dados sintéticos
O gerador ganha:

- **o nó `internet`;**
- **o `lb-api-checkout`** (`EntryPoint`, `load_balancer`), com `EXPOSES` na porta 443/tcp pela regra `sg-0a1b-checkout-443` e `ROUTES_TO` para o `api-checkout` de produção;
- **`EXPOSES` direto no `bastion-pagamentos`,** na porta 22, pela regra `sg-0c2d-bastion-22`;
- **`EXPOSES` direto no `comprovantes-pagamentos`,** pela configuração `s3-public-access-block-disabled`;
- **a armadilha:** o `lb-api-checkout-dev`, com `EXPOSES` encerrado antes do horário do alerta e `ROUTES_TO` para o `api-checkout` de desenvolvimento;
- **o arquivo `crown_jewels.yaml`** no exemplo da ontologia, com "Dados de cartão";
- **a resposta esperada dos caminhos** no `scenario.json`.

## Risks / Trade-offs

- **[A explosão de caminhos num grafo grande]** → `CAN_ASSUME` até 3, os caminhos limitados a 200 com o total, e a travessia única a partir de `internet` (uma consulta por salto, não por caminho). Se pesar, os caminhos podem ser calculados em segundo plano, como os defeitos do grafo.
- **[A nota parecer medida de risco]** → A tela chama de "prioridade" e mostra os fatores e os pesos. Os pesos ficam num arquivo versionado.
- **[Declarações desatualizadas, como um recurso renomeado]** → O alvo que não existe vira defeito no resumo da carga e aparece na tela.
- **[A exposição sem fonte real]** → Esta mudança fica nos sintéticos. A primeira fonte real (Cartography ou CSPM) vem num adaptador, com as mesmas arestas.
- **[O servidor de linguagem não conhece `crown_jewels.yaml`]** (conferido na tarefa 4.3) → Ele só analisa `**/ontology.yaml`, `**/adapters/*.yaml` e `**/patterns/*.yaml` (`cogl/lsp/workspace.py`), e roda num processo que não importa as gramáticas registradas pelo projeto. Para esse arquivo, a gramática é verificada ao salvar a edição, com os erros mostrados no editor (`create_edit`), e de novo na aprovação. Ensinar o servidor a ler gramáticas registradas é uma mudança da COGL, que fica para depois (roadmap).

## Migration Plan

1. A ontologia ganha os tipos e as relações. Os padrões atuais continuam válidos, porque nada existente muda.
2. Gerar os dados de novo e recarregar (`python3 -m synthetic.generate && python3 -m context.load`).
3. Para voltar atrás, basta remover o padrão, o arquivo de declarações e os tipos, e recarregar.
