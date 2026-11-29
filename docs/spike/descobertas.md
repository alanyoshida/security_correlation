# Descobertas do experimento

## Etapa 1: dados sintéticos, cenário do IP

Concluída em 28/11/2026. Os dados são inventados (ver `dados-sinteticos.md`), então estas respostas valem para o modelo e o fluxo, e não para a qualidade dos dados reais.

**Resultado do cenário.** A partir do IP `10.20.3.17` e do horário do alerta, a investigação chegou em máquina, ambiente, cloud, cluster, imagem, repositório, identidade, alcance, BU, dono, achados, riscos e incidente anterior, tudo conforme o gabarito. Foram 12 consultas ao grafo e 6 ao Elasticsearch, em menos de um segundo. Os 47 testes passam.

### 1. A ontologia expressa o cenário sem tipos específicos de fornecedor?

**Sim, com dois acréscimos.** O mesmo padrão percorreu um workload na AWS e teria percorrido um no GCP sem nenhuma diferença.

- Faltavam duas relações que o cenário de chave comprometida não tinha exigido: `RUNS_ON` (workload para cluster) e `USES_IDENTITY` (computação para identidade). É de esperar que cada novo ponto de partida acrescente uma ou duas relações.
- **Workload de Kubernetes não tem ID nativo do provedor.** A decisão D3 diz para usar o ID do provedor, mas um deployment não tem ARN. O experimento compôs o ID com o do cluster, o namespace e o nome. Essa regra precisa entrar na ontologia.

### 2. A resolução de IP com horário escolhe o recurso certo?

**Sim, mas IP e horário não bastam.**

- O IP reatribuído três vezes resolveu para o workload certo em cada horário, e o intervalo em que ninguém tinha o IP devolveu vazio.
- **IPs privados se repetem entre redes.** O mesmo IP existia ao mesmo tempo em uma conta AWS e em um projeto GCP. Sem o escopo ou a rede do alerta, a resposta correta são dois candidatos.

Mudanças no desenho:

- `resolve_observable` devolve sempre uma lista de candidatos, e a investigação para quando há mais de um.
- O alerta precisa trazer a conta, o projeto ou a rede. Vale conferir se os alertas do SecOps trazem esse campo (tarefa 10.5).
- **Aplicado (tarefa 6.2):** a chave de `NetworkAddress` passou a ser `network/value`, e a investigação aceita `--network` além de `--scope`. A travessia agora parte do endereço da rede certa e o filtro de horário escolhe o recurso, sem precisar fixá-lo à mão.

### 3. Um padrão declarado como dado guia a travessia sem código por cenário?

**Sim.** A função `traverse` executou o padrão do IP (T1071) e o da chave comprometida (T1078.004) sem nenhuma linha específica de cenário. Um cenário novo é um arquivo YAML novo.

O formato do padrão precisou de quatro coisas além de "de, relação, para":

- `starts_from`: de qual salto anterior este parte, podendo ser mais de um.
- `direction`: para percorrer uma relação ao contrário.
- `max_depth`: profundidade máxima quando a relação se repete.
- `pin` (parâmetro da chamada): para restringir um salto depois que o chamador desambiguou.

O validador confere o encadeamento de tipos, e isso pegou erros de digitação nos padrões antes de qualquer consulta rodar.

### 4. A divisão grafo para correlação e Elastic para fatos funciona?

**Sim para a investigação, com uma falha importante na agregação.**

- O Elasticsearch só recebeu filtros por ID e por tipo. Nenhuma consulta precisou correlacionar índices.
- **Quase metade dos achados ficou sem BU.** Dos 127 achados abertos, 68 não têm BU: 43 são de repositório, 18 de imagem e 7 de um recurso órfão. A cascata só cobre recursos, e achado de código aponta para repositório ou imagem.

**Aplicado (tarefa 6.3):** repositórios e imagens agora herdam BU e dono dos recursos que executam o código, com nível de origem `execution`. Os achados abertos sem BU caíram de 68 para 7, e os 7 restantes são do recurso órfão, que de fato não tem dono. Dos 127 achados abertos, 61 têm a BU herdada pela execução.

- Quando recursos de BUs diferentes executam o mesmo código, o achado recebe todas essas BUs. Os dados sintéticos não têm esse caso; ele está coberto só por teste unitário.
- O dono herdado pela execução indica quem opera o código, que pode não ser quem o mantém. Para achados do Snyk, o dono certo provavelmente é o time do repositório, que hoje não tem fonte.

- **O relatório traz ruído.** O repositório do cenário tem 14 achados abertos, e só um explica o incidente. Priorizar é trabalho do agente, mas ele precisa de sinais: exploit público, severidade e, principalmente, a versão em execução. No cenário, a produção roda a `1.8.2` e a correção está na `1.9.0`. Essa comparação hoje é feita por quem lê; deveria ser um fato calculado.

### 5. A cascata resolve a maioria dos recursos e mostra o que não resolveu?

**Sim.** Dos 27 recursos:

| Nível de origem | BU | Dono |
|---|---|---|
| direto | 1 | 1 |
| escopo (conta ou projeto) | 19 | 19 |
| agrupador (OU ou pasta) | 4 | 2 |
| organização | 2 | 2 |
| sem resposta | 1 | 3 |

- As duas linhas da planilha que não casavam foram para a lista de pendências, com o motivo.
- **A herança precisa ser por atributo.** Uma pasta tinha BU mas não tinha dono; os recursos dela herdaram a BU da pasta e ficaram sem dono. Resolver BU e dono juntos teria escondido isso.
- O relatório só marca como "a confirmar" o que veio de agrupador ou organização. O nível de conta ou projeto é tratado como confiável, que é a hipótese do desenho e precisa ser confirmada com a planilha real.

### Outras observações

- **Disco cheio derruba o login do Elasticsearch.** Com o disco acima de 90%, o índice de segurança não é criado e a senha correta é recusada. Custou tempo para diagnosticar; está documentado em `ambiente.md`.
- **Doze consultas ao grafo para um cenário.** É uma por salto. Dá para juntar em uma só consulta Cypher, mas a versão atual é mais fácil de depurar e já é rápida o bastante.
- **O histórico de endereços está no grafo só nesta etapa.** Com dados reais, guardar cada troca de IP de pod no grafo seria caro; a resolução por horário deve consultar os logs.

### O que a etapa 1 deixa pronto para a etapa 2

- Ontologia, dois padrões e o validador.
- As três ferramentas, que não dependem de onde os dados vieram.
- A cascata, que só precisa da planilha real no mesmo formato.
- Os testes, que servem de regressão quando os dados reais entrarem.

## Descoberta de ontologia (change `ontology-discovery`)

Avaliada em 29/11/2026 com `python3 -m discovery evaluate`, sobre os dados sintéticos. Como na etapa 1, o resultado vale para o mecanismo, não para dados reais.

| Medida | Resultado |
|---|---|
| Mudanças esperadas propostas | 5 de 5: os mapeamentos de `hx_ref` e `dbx`, a relação nova computação → banco da `source_x`, e as duas removidas de propósito (o mapeamento do projeto do Snyk e a relação computação → identidade) |
| Propostas falsas | 0 |
| Propostas verdadeiras não exigidas | 4: a conta (`cloud.account.id`) dos achados da Tenable e a regra `LOCATED_IN` que ela sugere, com 0 arestas novas, porque o inventário já as tem |
| Armadilhas | 5 de 5 com o motivo certo: `nm` ambíguo, `tier` com poucos valores, `cnt` e `asset.uuid` sem casamento, `asset.ipv4` com valores ambíguos |
| Tempo e memória | 1,2 s e 0,8 MB de pico para 5 fontes e 218 documentos |

- **Compatibilidade de tipos não basta para escolher uma relação existente.** Na primeira avaliação, o par computação → identidade do inventário foi encaixado em `ACCESSES` ao contrário (identidade → recurso), porque os tipos cabem. Isso gerou uma proposta falsa e escondeu a redescoberta. A regra passou a exigir que o grafo já use a relação entre os tipos observados. Com dados reais, outras relações de tipos largos (`ACCESSES`, `LOCATED_IN`) podem esconder ligações novas do mesmo jeito.
- **Um campo misto vira o tipo comum.** O `hx_ref` traz workloads e uma função, e a proposta foi para `Compute`, não `Workload`. É o resultado certo, mas mostra que o tipo proposto depende de quais valores aparecem na amostra.
- **Poucos valores distintos é normal em fonte pequena.** Com o limite inicial de 5 distintos, o `project.name` do Snyk (4 repositórios) seria descartado. O limite caiu para 3; com dados reais, deve ser recalibrado.
- **Volume.** Os IDs do grafo ficam em memória e cada campo lê até 10.000 valores distintos. Para o volume real, falta medir; o caminho provável é consultar o Neo4j em lotes por chave em vez de carregar tudo.
- **Uma aprovação no projeto real precisa do primeiro commit.** A aprovação faz commit automático e é recusada num repositório sem commits, que é o estado atual deste.

## Portal da ontologia (change `ontology-portal`)

Percorrido em 29/11/2026 com `python -m portal.checks.walkthrough`, no Chrome, com os três usuários de teste do Keycloak.

O portal trabalha sobre o repositório em que roda. Por isso o percurso usou uma cópia: a cópia da avaliação da descoberta, sem `USES_IDENTITY` e sem o mapeamento do projeto do Snyk. As fontes foram carregadas dessa cópia, e no fim a carga normal foi restaurada. O projeto não recebeu nenhum commit nem arquivo.

### Percurso

| Passo | Quem | O que aconteceu |
|---|---|---|
| 1 | testador | Rodou o cenário do IP. Sem `USES_IDENTITY`, o salto de identidade veio vazio. Salvou a investigação como caso. |
| 2 | testador | Pôs em teste a proposta que recria `USES_IDENTITY`, já com o nome final. |
| 3 | testador | No grafo, com a proposta escolhida, a aresta da identidade apareceu tracejada. |
| 4 | testador | Rodou o caso com a proposta: identidade e alcance entraram, e o caso passou. Registrou o julgamento "faz sentido". |
| 5 | aprovador | O botão de aprovar ficou desligado até o nome final ser informado. Aprovou. |
| 6 | leitor | Sem proposta, a investigação voltou a encontrar a identidade e as 3 entidades do alcance. |
| 7 | testador e aprovador | Para a `source_x`: pôs em teste, rodou os casos e aprovou os dois mapeamentos e depois a relação nova, com o nome `CONNECTS_TO`. A consulta Cypher mostrou as arestas novas, sem proposta. |
| 8 | testador | Salvou um segundo caso, já com identidade e alcance. No editor, tirou o salto de alcance do padrão T1071 e salvou como proposta de edição. |
| 9 | testador | Pôs a edição em teste e rodou os casos: o segundo caso falhou com a proposta. |
| 10 | aprovador | A aprovação sem justificativa foi recusada e a edição continuou pendente. Com justificativa, foi aprovada, e o histórico mostrou as aprovações. |

O repositório da cópia ficou com dez commits:

- uma proposta de edição e uma aprovação de edição;
- dois casos e um julgamento, com o testador como autor;
- cinco aprovações, com o aprovador como autor.

A auditoria registrou 22 ações, entre elas a aprovação recusada e cada aprovação com o seu commit.

### O que o percurso mostrou

- **Uma edição depende da ontologia em que foi feita.** Na cópia da avaliação, o padrão T1071 usa `USES_IDENTITY`, que a cópia não tem. Por isso nenhuma edição passa no validador até essa relação ser aprovada. Isso está certo, mas mostra que a ordem das aprovações importa: uma ontologia com padrão quebrado bloqueia toda edição manual.
- **Um caso pode ficar desatualizado por uma edição aprovada.** Depois que a edição tirou o salto de alcance, o caso que espera o alcance falha com qualquer proposta, e não por causa dela. Como o bloqueio da aprovação vale para qualquer caso falhando, toda aprovação seguinte passou a exigir justificativa. Ficam duas perguntas para decidir:
  - o bloqueio deve valer só para o caso que passa sem a proposta e falha com ela?
  - a aprovação de uma edição deve marcar os casos que ela desatualiza?
- **Resultados de teste de uma cópia não podem ir para o índice real.** Os IDs de caso e de proposta são determinísticos. Resultados de uma cópia antiga se misturaram aos de uma cópia nova com os mesmos IDs, e o portal tratou o caso como já rodado, só que numa versão antiga. A recusa foi correta, mas o índice real ficou poluído. A variável `PORTAL_TESTS_INDEX` passou a separar os resultados de uma cópia, e os 18 resultados das primeiras execuções foram removidos do índice real.
- **O agente não foi rodado de verdade.** Falta `ANTHROPIC_API_KEY` no `.env` (tarefa 5.5). O portal mostrou o agente desligado, com o motivo.

## Etapa 2: dados reais

Ainda não iniciada. Depende de uma conta de cloud.

1. Quanto do ambiente o Cartography cobre, e o que falta: **não respondida**.
2. Se o módulo Tenable do Cartography atende a algum dos dois produtos: **não respondida**.
3. Se o ID de recurso do grafo bate com o dos ativos da Tenable e dos alertas do SecOps: **não respondida**.
4. Se a cadeia Repo → Imagem → Pod → Cluster sai pronta ou precisa de complemento: **não respondida**. O mapeamento feito pela documentação (`ontologia/mapeamento-cartography.md`) indica que o elo entre imagem e repositório não existe.
5. Se o cenário de chave comprometida pode ser respondido com dados reais: **não respondida**.
