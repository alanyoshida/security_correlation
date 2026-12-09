## 1. Download

- [x] 1.1 `experiments/public-datasets/fetch.py`: tabela de bases (URL, sha256, licença, data), download para `data/`, conferência do hash e erro claro se não bater
- [x] 1.2 Escolher no attack_data as pastas de CloudTrail de S3 (T1530 e mais uma, se houver) e no Invictus o arquivo da simulação, registrando os hashes

## 2. Conversão e entidades

- [x] 2.1 `to_ecs.py`: CloudTrail bruto para o formato da integração do Elastic, com os descartes contados por motivo e as chamadas negadas como `event.outcome: failure`
- [x] 2.2 `entities.py`: `graph.json` do experimento com os buckets e as identidades de chamadas bem-sucedidas, sem arestas
- [x] 2.3 `tests/test_public_datasets.py`: amostras escritas à mão (leitura por role assumida, evento de gerenciamento, chamada negada) passando pela conversão e pelo adaptador `cloudtrail_data`

## 3. Ambiente e carga

- [x] 3.1 `docker-compose.yml` com um Neo4j e um Elasticsearch em outras portas, e `run.py` que copia a ontologia com `context.public_dataset` e chama `context.load` com as variáveis do experimento
- [x] 3.2 Conferir que os bancos do projeto não mudam durante a carga

## 4. Medidas e relatório

- [x] 4.1 Rodar o attack_data e o Invictus: fatos, descartes, gabarito do T1530 pelos acessos observados
- [x] 4.2 Rodar o flaws.cloud: tempo de carga, tamanho dos índices, eventos que viram fato e conferência da divisão entre os bancos
- [x] 4.3 `RELATORIO.md` com as fontes, as licenças e as medidas; roadmap com o R27 em andamento e as próximas fatias
