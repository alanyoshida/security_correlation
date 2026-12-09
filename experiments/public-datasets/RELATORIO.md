# Bases públicas de logs reais: CloudTrail

Rodado em 09/12/2026, para a change `public-datasets` (R27). A pergunta era: o pipeline lê CloudTrail real de ponta a ponta, sem mudar o código, e o que se perde no caminho?

Nada das bases entra no repositório. O `fetch.py` baixa cada uma de um endereço fixo para `data/`, que o git ignora, e confere o sha256. Nenhum dado das bases foi a um modelo de linguagem.

## Como repetir

A partir da raiz do projeto:

```bash
docker compose -f experiments/public-datasets/docker-compose.yml up -d
```

```bash
.venv/bin/python experiments/public-datasets/fetch.py
```

```bash
.venv/bin/python experiments/public-datasets/run.py
```

O `run.py`:
- converte cada base para o formato da integração AWS do Elastic (`to_ecs.py`);
- monta o grafo a partir do log (`entities.py`);
- copia a ontologia, com os fatos marcados como `context.public_dataset`;
- carrega tudo no Neo4j (porta 7476) e no Elasticsearch (porta 9201) do experimento;
- confere o gabarito pela tela de acessos observados (R26).

O resultado vai para `data/result.json`. Com o flaws.cloud, o experimento usa 1 GB de memória no pico. O `--sample N` lê só os primeiros N registros de cada base.

## As bases

| Base | Licença | Registros | Período |
|---|---|---|---|
| [Splunk attack_data](https://github.com/splunk/attack_data), commit `6bb3c1b`: T1530 `aws_exfil_high_no_getobject` | Apache-2.0 | 100 | 11/04/2023 |
| attack_data: T1530 `aws_s3_public_bucket` | Apache-2.0 | 9 | — |
| attack_data: T1485 `decommissioned_buckets` | Apache-2.0 | 8 | — |
| [Invictus aws_dataset](https://github.com/invictus-ir/aws_dataset), commit `4667aa9` | MIT | 2.900 | 10/07/2023 |
| [flaws.cloud](https://summitroute.com/blog/2020/10/09/public_dataset_of_cloudtrail_logs_from_flaws_cloud/) | sem licença declarada | 1.939.207 | 02/2017 a 10/2020 |

## O que o pipeline leu

A primeira fatia lê só as chamadas de objeto do S3 que o adaptador `cloudtrail_data` conhece (`GetObject`, `PutObject`, `DeleteObject` e as outras do `data_access.operation`). Todo o resto é contado por motivo:

| Base | Viraram fato | Gerenciamento fora do S3 | S3 sem ser de objeto | Negadas |
|---|---|---|---|---|
| attack_data T1530 exfil | 100 de 100 | 0 | 0 | 0 |
| attack_data T1530 bucket público | 0 de 9 | 0 | 9 (`PutBucketAcl`) | 0 |
| attack_data T1485 | 0 de 8 | 0 | 8 (`CreateBucket`, `DeleteBucket`, políticas) | 0 |
| Invictus | 0 de 2.900 | 2.629 | 271 (`GetBucketAcl` e outras) | 0 |
| flaws.cloud | 0 de 1.939.207 | 1.851.216 | 87.991 (`GetBucketAcl`, `ListBuckets`) | 0 |

- **Carga do que virou fato:**
  - o grafo ficou com 3 nós e 1 aresta: o bucket `security-content`, o usuário `console` e a conta, ligados por `LOCATED_IN`;
  - o Elasticsearch ficou com 100 fatos `DataAccess`;
  - a carga levou 2,9 s, ficou consistente e não teve defeitos nem avisos da conferência da divisão entre os bancos.
- **Os bancos do projeto não mudaram:** a contagem de nós, arestas e documentos ficou igual antes e depois.
- **Tempo:** ler e converter o flaws.cloud levou 42 s, com 650 MB de memória no pico.

## Gabarito

| Técnica | Bucket alvo | Identidade | Encontrada | Acessos |
|---|---|---|---|---|
| T1530 | `security-content` | `arn:aws:iam::111111111111:user/console` | sim | 100 de 100, num par só |

A tela de acessos observados mostrou o par `console → security-content` com as 100 leituras. Como não há inventário de IAM, o par aparece como "sem permissão no grafo".

## Leitura

- **O adaptador de produção leu o CloudTrail real sem mudar.** A conversão para o formato da integração foi suficiente nos campos que ele usa, inclusive a identidade de um usuário IAM em vez de uma role assumida.
- **As bases públicas quase não têm eventos de dados do S3.**
  - Só a pasta de exfiltração do attack_data tem leituras de objeto.
  - O flaws.cloud, apesar do tamanho, é 95% de chamadas do EC2 e não traz nenhum evento de dados: a conta não registrava eventos de dados do S3.
  - Por isso, esta fatia não mediu volume nos fatos, só na leitura do bruto. O volume no pipeline depende da próxima fatia, com um adaptador para os eventos de gerenciamento.
- **Ruído real:** 78% dos registros do flaws.cloud (1.507.714) são chamadas com erro, como `AccessDenied` e `UnauthorizedOperation`. É gente testando credenciais vazadas. Com dados reais, um adaptador que não olha o resultado da chamada transforma tentativas em atividade.
- **Achado para produção:** o adaptador `cloudtrail_data` não lia `event.outcome` nem o código do erro.
  - A integração do Elastic traz as chamadas negadas junto com as outras. Em produção, uma leitura negada viraria um fato `DataAccess` igual a uma leitura que aconteceu, e apareceria nos acessos observados.
  - Nenhuma das bases desta fatia tem leitura de objeto negada, então isso não apareceu nos números.
  - A change `cloudtrail-denied-calls` (R29) corrigiu isso: o fato guarda `data_access.outcome` e `data_access.error`, e os acessos observados mostram as tentativas negadas à parte. As negadas das bases passam pelo adaptador como as outras chamadas.
- **Sem inventário, o grafo nasce do log.** Os buckets e as identidades vêm das chamadas bem-sucedidas, e a conta vem do `recipientAccountId`. A carga exige que todo recurso esteja num escopo, então a conta vira um `Scope` com `LOCATED_IN`. Nenhum evento vira aresta.

## Segunda fatia: eventos de gerenciamento

Rodado em 09/12/2026, para a change `cloudtrail-management-events`. Cada chamada que não é de objeto do S3 vira um fato `ApiCall` no índice `api_calls`, pelo adaptador `cloudtrail_management`. A pergunta era: o pipeline aguenta o flaws.cloud inteiro?

| Base | Registros | Chamadas de gerenciamento | Negadas | Sem alvo | Descartadas (sem identidade) |
|---|---|---|---|---|---|
| attack_data T1530 bucket público | 9 | 9 | 0 | 0 | 0 |
| attack_data T1485 | 8 | 8 | 0 | 2 | 0 |
| Invictus | 2.900 | 2.823 | 300 | 2.164 | 77 |
| flaws.cloud | 1.939.207 | 1.878.932 | 1.506.066 | 1.872.592 | 60.275 |

- **Cópias no flaws.cloud:** 713.423 registros repetem o `eventID` de outro, e todos são cópias exatas do mesmo registro. A carga guarda um de cada, então ficaram 1.174.060 fatos `ApiCall`.
- **Ações:** são 1.238 ações diferentes. O `RunInstances` sozinho são 1.323.105 registros (70%), quase todos negados: gente testando chaves vazadas para minerar. Depois vêm `DescribeSnapshots`, `GetBucketAcl`, `AssumeRole` e `GetCallerIdentity`.
- **Alvo:** 99,7% das chamadas do flaws.cloud e 77% das do Invictus não trazem `resources`, então o fato fica sem alvo. Para ações como `RunInstances` e `CreateAccessKey`, o alvo está em `requestParameters`, ação por ação. Se a investigação precisar do alvo dessas chamadas, a extração por ação é o próximo passo.
- **Carga do flaws.cloud inteiro, com as bases pequenas juntas:**
  - converter levou 56 s, com 1 GB de memória no pico, porque a conversão grava em disco um documento por vez;
  - a carga levou 4 min 26 s, com 8,1 GB de memória no pico;
  - o índice `api_calls` ficou com 1.174.060 documentos e 230 MB em disco, e o bruto, com outros 240 MB;
  - o grafo ficou com 33 nós e 1 aresta. A conferência da divisão entre os bancos não avisou, e a carga ficou consistente;
  - 108 alvos e 7 identidades que chamaram ficaram nas pendências, porque o grafo, que nasce do log, não os conhece;
  - os bancos do projeto não mudaram, e o gabarito do T1530 continua encontrado.
- **Achado para produção: a carga lê a fonte bruta inteira para a memória.** Ela usa uns 7 KB por documento: com 6 GB de limite, o flaws.cloud parou por falta de memória, e com mais memória passou em 8,1 GB. A medida em amostras:

  | Amostra do flaws.cloud | Fatos `ApiCall` | Carga | Pico de memória |
  |---|---|---|---|
  | 100.000 registros | 84.559 | 20 s | 670 MB |
  | 300.000 registros | 225.532 | 48 s | 1,6 GB |
  | inteiro | 1.174.060 | 4 min 26 s | 8,1 GB |

  Com o CloudTrail da empresa, que cresce todo dia, a carga precisa ler e enviar cada fonte em lotes. Isso foi feito no R13, descrito logo abaixo.

## Carga em lotes (R13)

Rodado em 09/12/2026, para a change `streaming-load`. A carga passou a ler cada fonte bruta um documento por vez e a gravar em lotes de 5.000 documentos: os brutos, os fatos do adaptador e a unidade de negócio e o dono.

| | Antes | Em lotes |
|---|---|---|
| Limite de memória do processo | 6 GB (parou) e 13 GB (passou) | 4 GB (passou) |
| Pico de memória | 8,1 GB | 1,0 GB |
| Tempo da carga | 4 min 26 s | 5 min |
| Fatos `ApiCall` | 1.174.060 | 1.174.060 |
| Pendências (alvos e identidades) | 108 e 7 | 108 e 7 |
| Conferência da divisão entre os bancos | sem avisos | sem avisos |

- **O pico de 1 GB é da conversão do experimento, e não da carga.** Ele vem do conjunto de `eventID` já vistos e do grafo montado na leitura das bases. A carga em lotes não subiu esse pico.
- **O tempo subiu 13%**, porque cada lote pede um refresh do Elasticsearch para que os documentos fiquem buscáveis.
- **O tamanho dos índices** variou um pouco (266 MB no `api_calls`), porque o Elasticsearch ainda não tinha juntado os segmentos dos lotes.
- **Os fluxos de rede continuam lidos inteiros**, porque o resumo das conexões precisa de todos os registros. Essa leitura em lotes fica para a fatia do LANL.

## O que não foi medido

- O alvo das chamadas que não trazem `resources` (extração de `requestParameters` por ação).
- O LANL, com autenticação e fluxos, nem a decisão dos destinos externos do `CONNECTS_TO` (R25).
- Volume nos fatos e na tela, que depende de uma base com muitos eventos de dados.
