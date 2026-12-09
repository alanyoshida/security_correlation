# Teste de volume e de correlação dos fatos

Rodado em 29/11/2026, na máquina local (28 núcleos, 46 GB de RAM), com o Neo4j (heap de 2 GB) e o Elasticsearch (heap de 1 GB) do `docker-compose.yml`. O objetivo era medir:

- a carga, a investigação, a descoberta, o portal e o servidor MCP com centenas de vezes mais dados que o cenário sintético;
- se os fatos (achados, incidentes e riscos) continuam correlacionados certo no Elasticsearch quando há muitos por entidade.

Ao fim de cada execução, a carga normal de `data/synthetic` foi restaurada.

## Como foi feito

O `scale.py` replica o conjunto sintético N vezes. Cada cópia é como outra empresa do mesmo grupo, com:

- contas AWS, organização, IDs de instância EC2 e nomes de bucket S3 próprios;
- projetos e pastas GCP, redes, nomes de escopo, organização do GitHub, digests de imagem e IDs de fatos próprios.

As unidades de negócio e os donos são compartilhados. Os nomes de VM do GCP se repetem entre projetos, como na vida real. A cópia 0 é idêntica ao original (conferido arquivo a arquivo), então o cenário do IP e o gabarito continuam valendo.

A opção `--findings-factor F` multiplica os achados de cada fonte bruta dentro de cada cópia: os mesmos alvos, com IDs novos.

O `measure.py` gera, carrega com o `context.load` e mede, em cada escala:

- a investigação do cenário do IP, na cópia 0 e na última cópia, e o IP sem rede;
- as ferramentas do servidor MCP;
- os endpoints do portal;
- a descoberta, numa cópia da ontologia e sem gravar nada;
- a correlação de cada achado contra o gabarito: o alvo certo e a BU.

Os números deste relatório estão em `experiments/volume/results.json`. Para repetir, da raiz do projeto:

```bash
.venv/bin/python experiments/volume/measure.py --copies 1 10 100 1000 --out experiments/volume/data/results.json
```

```bash
.venv/bin/python experiments/volume/measure.py --copies 10 --findings-factor 100 --out experiments/volume/data/results-facts.json
```

```bash
.venv/bin/python experiments/volume/show.py experiments/volume/data/results.json
```

## Volume

| | x1 | x10 | x100 | x1000 |
|---|---|---|---|---|
| Nós / arestas no Neo4j | 132 / 236 | 1.156 / 2.260 | 11.812 / 23.302 | 118.012 / 233.002 |
| Documentos no Elasticsearch | 395 | 3.950 | 39.500 | 395.000 |
| Carga completa | 1,8 s | 3,4 s | 9,7 s | 84 s |
| Carga consistente e sem defeitos | sim | sim | sim | sim |
| Investigação do IP (12 consultas ao grafo e 6 ao Elasticsearch) | 0,11 s | 0,12 s | 0,11 s | 0,12 a 0,16 s |
| Identidade e alcance certos (cópia 0 e última) | sim | sim | sim | sim |
| IP sem rede: candidatos | 2 | 20 | 200 | 2.000 (0,2 s) |
| MCP: `resolve` + `traverse` + `search_facts` | 0,08 s | 0,08 s | 0,08 s | 0,10 s |
| Portal: busca de entidade | 0,01 s | 0,02 s | 0,06 s | 0,24 s |
| Portal: vizinhança e travessia | 0,02 e 0,11 s | 0,02 e 0,11 s | 0,02 e 0,13 s | 0,02 e 0,13 s |
| Portal: defeitos do grafo (`cogl verify`) | 0,07 s | 0,24 s | 1,2 s | **12,3 s** |
| Descoberta | 1,3 s | 1,5 s | 5,3 s | **38 s** (359 MB de pico) |
| Memória do processo (pico) | 73 MB | 82 MB | 210 MB | 1,7 GB |
| Propostas da descoberta | 7 | 7 | 7 | 7 |

O que parte de uma entidade não cresce com o grafo: a investigação, as ferramentas do MCP, a vizinhança e a travessia do portal.

Crescem com o total:

- a carga, que é linear;
- a descoberta;
- os defeitos do grafo, que leem o grafo inteiro para a memória;
- a busca de entidade, que faz `CONTAINS` sem índice de texto.

## Fatos: correlação no Elasticsearch

| | x1 | x10 | x100 | x1000 | x10 com 100 achados por original |
|---|---|---|---|---|---|
| Achados no índice | 168 | 1.680 | 16.800 | 168.000 | 168.000 (cerca de 140 por recurso) |
| Com o alvo certo | 168 | 1.560 | 15.600 | 156.000 | 156.000 |
| Com o alvo errado | 0 | 0 | 0 | 0 | 0 |
| Sem alvo | 0 | 120 (7,1%) | 1.200 | 12.000 | 12.000 |
| Com BU | 161 | 1.560 | 15.600 | 156.000 | 156.000 |
| Agregação dos abertos por BU | 3 ms | 3 ms | 3 ms | 4 ms | 4 ms |
| Ler o índice inteiro | 0,02 s | 0,05 s | 0,6 s | 5,8 s | 8,1 s |

Nenhum achado ganhou alvo errado. Os achados sem alvo são todos de VM do GCP (ver o primeiro problema abaixo). Os abertos por BU, no teste denso: Pagamentos 79.000, Logística 18.000, Analytics 15.000, sem BU 11.000, Corporativo 3.000, Plataforma 1.000.

## Problemas encontrados

### 1. A correlação por nome de VM quebra com muitos projetos

O adaptador `tenable_vm` liga o achado à VM pelo último segmento do ID (`asset.cloud.instance_id`), sem conta nem projeto. Na AWS, o ID de instância é único, mas no GCP o nome da VM só é único dentro do projeto. Com o mesmo nome em mais de um projeto, o adaptador recusa adivinhar: ele marca o valor como ambíguo e deixa o achado sem alvo. Isso está certo, mas a correlação cai.

O efeito foi 7,1% dos achados sem alvo, incluindo os da cópia 0.

A COGL não tem como dizer "desambigue pela conta ou pelo projeto do documento". **Proposta:** acrescentar ao adaptador algo como `scope_field: cloud.account.id`, que restringe os candidatos aos que estão naquele escopo. É uma mudança da linguagem e merece uma change própria.

**Corrigido em 2026-12-01** (`openspec/changes/adapter-scope-field`, roadmap R3). A entidade do adaptador ganhou `scope` (o campo do documento com a conta ou o projeto), e o `tenable_vm` declara `scope: {field: cloud.account.id, value: identity, key: last_segment}`. Medida de novo na escala de 10 (`data/results-scope.json`):

| | Antes | Depois |
|---|---|---|
| Achados com o alvo certo | 1.560 | 1.680 |
| Sem alvo | 120 (7,1%) | 0 |
| Com o alvo errado | 0 | 0 |

A mesma medida achou um problema no gerador de escala: os IDs dos fluxos de rede, novos, não eram renomeados por cópia, e a carga dava inconsistente. `scale.py` passou a renomeá-los, e a carga da escala de 10 voltou a fechar.

### 2. `search_facts` podia deixar de fora os achados mais graves (corrigido)

A busca pedia ao Elasticsearch os **200 mais recentes** de cada grupo e só depois ordena por gravidade e corta em 50. Com 1.400 achados num repositório, um crítico mais antigo pode nem entrar nos 200, e o agente veria os 50 mais graves entre os mais recentes. Além disso, o "total" que o MCP informa é esse teto de 200, não o total real.

No teste denso, todos os grupos bateram no teto.

**Correção** (em `context/tools.py` e `context/toolbox.py`):
- o próprio Elasticsearch ordena por gravidade, depois pela data mais recente, antes do limite. A ordem vem de um script de ordenação sobre `vulnerability.severity`, então a carga não mudou;
- a busca pede `track_total_hits`, e o MCP informa o total real: no teste denso, 1.400 achados no repositório, em vez de 200.

O teste `test_limit_keeps_the_most_severe_and_counts_all` confere que, com limite 1, o achado que fica é o mais grave e o total conta todos.

### 3. A descoberta descartava mapeamentos quando há muitos fatos por entidade (corrigido)

O limite `min_distinct_ratio: 0.05` (valores distintos divididos por documentos) depende do volume. Com 100 achados por recurso, o campo de conta continua com os mesmos valores distintos, mas fica abaixo de 5% e é tratado como de baixa cardinalidade. A descoberta caiu de 7 para 3 propostas: sumiram os 2 mapeamentos de conta e as 2 regras `LOCATED_IN` que dependem deles.

Com dados reais, em que cada conta tem milhares de achados, isso esconderia justamente os mapeamentos de conta.

**Correção:** saiu o `min_distinct_ratio` e ficou só o mínimo absoluto (`min_distinct: 3`), em `discovery/mappings.py` e `discovery/thresholds.yaml`. As enumerações que passam desse mínimo, como gravidade e estado, continuam de fora pela taxa de casamento, porque os valores delas não identificam entidade nenhuma. As armadilhas do gabarito da descoberta continuam classificadas como antes.

Rodando de novo o teste denso, a descoberta voltou a 7 propostas: 4 mapeamentos, 2 regras e 1 relação nova, tanto em x1 quanto em x10 com 100 achados por original.

### 4. A carga mandava cada índice numa requisição só (corrigido)

Com 1.000 cópias, a carga dos achados (168.000 documentos numa única requisição `_bulk`) passou do limite do Elasticsearch, e a conexão caiu ("Broken pipe").

`Facts.bulk_write` (em `context/stores.py`) passou a enviar em lotes de até 10 MB, pedindo `refresh` só no último. Com isso, a escala de 1.000 carregou em 84 s. As suítes da carga e do cenário continuam passando.

### 5. Defeitos do grafo e descoberta ficam lentos com o grafo grande

O endpoint de defeitos do portal leva 12 s com 118 mil nós, porque lê o grafo inteiro a cada chamada. A descoberta leva 38 s. No teste denso, ela leva 17 s (antes da correção do terceiro problema, 15 s, medindo menos campos). Para o portal, o caminho é calcular os defeitos como trabalho em segundo plano depois de cada carga e guardar o resultado.

**Corrigido em 2026-12-01** (`openspec/changes/archive/2026-12-01-background-computations`, roadmap R5). Quem muda os dados deixa uma marca, e o portal calcula os defeitos e a descoberta em segundo plano quando a marca ou a versão da ontologia mudam, guardando o resultado. O endpoint de defeitos serve o resultado guardado. Medido de novo com `measure.py` (`data/results-background.json`):

| Escala | Nós | Ler os defeitos | Calcular os defeitos (em segundo plano) | Descoberta (em segundo plano) | Caminhos de ataque (na hora) |
|---|---|---|---|---|---|
| 10 | 1.216 | 0,07 s | 0,25 s | 2,5 s | 0,22 s |
| 100 | 12.016 | 0,06 s | 1,5 s | 7,2 s | 0,46 s |

A leitura não depende mais do tamanho do grafo. Os caminhos de ataque continuam calculados a cada pedido, porque dependem do horário, da proposta e do pote de ouro; ficaram abaixo do limite de 2 s que pediria um item novo.

### 6. Listas sem limite

O IP sem rede devolve 2.000 candidatos na escala de 1.000. O MCP corta pelo tamanho da resposta (200 KB), mas o endpoint de travessia do portal devolve todos. Vale limitar e informar o total, como já é feito com os fatos e os saltos.

### 7. Memória da carga

A carga monta tudo em memória antes de gravar: 1,7 GB de pico na escala de 1.000. Para volumes dez vezes maiores, a carga precisa ler e gravar por fonte, em fluxo.

### Caminhos de ataque com o salto lateral (R17)

Medido em 2026-12-01 na escala de 10, com `attack_paths_timing.py` (cinco chamadas, `data/results-lateral.json`). "Antes" é o padrão `CAMINHO-ATAQUE` sem o salto `lateral`, numa cópia da ontologia; "depois" é o padrão em vigor.

| | Antes | Depois |
|---|---|---|
| Mediana | 0,19 s | 0,21 s |
| Máximo | 0,86 s (a primeira chamada) | 0,36 s |
| Caminhos | 5 | 6 (1 lateral) |

O salto custa uma consulta a mais e quase nada de tempo. Os caminhos não crescem com as cópias porque o pote de ouro designa os recursos da cópia 0 pelo nome e pelo escopo.

## Fluxos espalhados: o resumo `CONNECTS_TO` (R25)

Rodado em 09/12/2026, para a change `storage-split-check`. A pergunta: com flow logs reais, em que os destinos são muitos, o resumo dos fluxos em arestas `CONNECTS_TO` e os nós `ExternalEndpoint` crescem com as entidades ou com os eventos?

O `scale.py --flow-destinations N` acrescenta N fluxos a uma cópia (`--copies 1`), das mesmas origens dos fluxos do cenário, cada um para um destino externo diferente na faixa 198.18.0.0/15. Depois da carga, `python3 -m context.storage_check` mediu o grafo:

| N | Nós | Arestas | `CONNECTS_TO` | Média por origem (máx.) | `ExternalEndpoint` | Avisos | Carga |
|---|---|---|---|---|---|---|---|
| 0 (cenário) | 138 | 253 | 3 | 1,5 (2) | 2 (1,5%) | nenhum | — |
| 10 | 147 | 262 | 12 | 6,0 (10) | 11 (7,5%) | nenhum | 4,4 s |
| 1.000 | 972 | 1.087 | 837 | 418,5 (670) | 836 (86%) | média e destinos | 5,5 s |
| 10.000 | 8.472 | 8.587 | 8.337 | 4.168,5 (6.670) | 8.336 (98%) | média e destinos | 8,5 s |

A coluna "Avisos" é da medida original, por nó de origem. Desde a change `storage-check-hubs`, a conferência divide as arestas pelo maior entre origens e destinos distintos. Com destinos sempre novos, essa razão fica perto de 1, e quem avisa nesses casos é só o aviso dos destinos externos.

Um sexto dos fluxos novos fica sem origem (167 de 1.000), porque copia os dois fluxos do cenário cujo IP de origem não tem dono no grafo: é o comportamento esperado.

**Leitura:**

- O resumo junta os fluxos repetidos (mesma origem, destino, porta e protocolo), mas não junta destinos diferentes. Com destinos externos variados, que é o normal em flow logs reais (CDNs, APIs de terceiros, atualizações), cada destino novo vira um nó e uma aresta. O grafo passa a crescer com o tráfego, e não com o número de recursos.
- Com 10.000 destinos, 98% dos nós do grafo são destinos externos, e as duas origens concentram 8.337 arestas. A conferência avisa a partir de algumas dezenas de destinos por origem.
- A carga continua rápida nessa escala: o problema é a forma do grafo, e não o tempo. A travessia e a vizinhança de um recurso que fala com a internet trariam milhares de vizinhos.

**Decisão:** o resumo `CONNECTS_TO` entre recursos internos fica, porque o movimento lateral (R17) depende dele e ele cresce com os pares de recursos. Para destinos externos, o resumo precisa mudar antes de receber flow logs reais. As opções, para uma change própria:

1. **Destinos externos só nos fatos:** o fluxo para fora continua no índice `flows`, com origem, destino, porta e bytes. Nenhum nó `ExternalEndpoint` e nenhuma aresta são criados, e os padrões de exfiltração (T1048) leem os fatos.
2. **Corte com total:** guarda no grafo só os K destinos externos de mais bytes por origem, com a contagem dos demais na própria aresta ("N de M").
3. **Agregar por rede ou por serviço conhecido:** um nó por /24 ou por provedor, em vez de um por IP.

A opção 1 segue a regra do R25 sem exceção. As opções 2 e 3 mantêm a exposição visível no grafo. A medida com um flow log real (o LANL, do R27) deve vir antes da escolha.

## Busca de entidade com índice de texto (R14)

Rodado em 09/12/2026, para a change `entity-search-index`, na escala de 1.000 (120.016 nós, 248.004 arestas, carga em 137 s e consistente). A medida compara a consulta antiga (`toLower(n.id) CONTAINS ... OR toLower(n.name) CONTAINS ...`, que lê todos os nós) com a nova (a união das duas buscas nos índices de texto das chaves `search_id` e `search_name`). O tempo é a mediana de 7 execuções da página (20 resultados) mais o total:

| Texto | Encontrados | Antes | Depois | Mesma página |
|---|---|---|---|---|
| `zzz-nada` | 0 | 0,48 s | 0,008 s | sim |
| `api-checkout` | 9.000 | 0,50 s | 0,10 s | sim |
| `pagamentos` | 49.002 | 0,46 s | 0,29 s | sim |

**Leitura:**

- A consulta antiga custa o mesmo para qualquer texto, cerca de 0,5 s, porque lê os 120 mil nós.
- A nova custa conforme o que encontra. Quando acha pouco, que é o caso de quem digita na sugestão da travessia, fica 5 a 60 vezes mais rápida. Quando acha metade do grafo (`pagamentos` está no nome de 49 mil entidades), o tempo vai para ordenar e contar o que casou, e o ganho cai para 1,6 vez.
- Os resultados e o total são os mesmos das duas consultas.

**Dois achados de passagem:**

- O gerador de escala não renomeava os IDs dos acessos a dados (`ct-data-`, `db-audit-`), que entraram no R22. Na escala de 1.000, as cópias se sobrescreviam no índice `data_access` (117 documentos em vez de 117.000), e a carga dava inconsistente. `scale.py` passou a renomeá-los.
- A conferência da divisão entre os bancos (R25) avisou nessa escala `EXPOSES`, com 4.000 arestas saindo do único nó `Internet`, e `AUTHENTICATES_AS`, com 1.000. São hubs legítimos, que crescem com as entidades e não com eventos: a média por nó de origem dá falso positivo num nó que concentra a estrutura. A change `storage-check-hubs` corrigiu isso. Na mesma escala de 1.000, a conferência não deu aviso: `EXPOSES` ficou com 4.000 arestas para 4.000 destinos (1,0 por nó) e `AUTHENTICATES_AS` com 2.000 para 2.000 (1,0).

## O que não foi medido

- Consultas em paralelo: todas as medidas são de uma chamada por vez.
- Disco e tamanho dos índices.
- A distribuição real dos dados. As cópias repetem a forma do cenário sintético, e a conta real deve ter outra proporção entre recursos, identidades e fatos.
