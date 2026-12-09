# Proposal

## Why

Tudo roda nos dados sintéticos. Os dados reais da empresa dependem do aval da segurança, e não há data para isso. Sem logs reais, não sabemos como o pipeline se comporta com formatos, ruído e volume de verdade. Exemplos: campos ausentes, ARNs fora do padrão, chamadas negadas, milhões de eventos.

Existem bases públicas feitas para pesquisa (R27, páginas conferidas em 2026-12-09). Elas resolvem parte disso sem esperar a segurança.

## What Changes

Primeira fatia, só CloudTrail:

- **`experiments/public-datasets/fetch.py`:** baixa as bases escolhidas para `experiments/public-datasets/data/`, que fica fora do git. Cada arquivo tem endereço fixo e hash conferido. Nada das bases entra no repositório. As bases desta fatia são:
  - [Splunk attack_data](https://github.com/splunk/attack_data) (Apache-2.0), nas pastas de CloudTrail de técnicas de S3, como T1530;
  - [Invictus aws_dataset](https://github.com/invictus-ir/aws_dataset) (MIT);
  - [flaws.cloud](https://summitroute.com/blog/2020/10/09/public_dataset_of_cloudtrail_logs_from_flaws_cloud/), com 1,9 milhão de eventos e sem licença declarada, só para medir volume.
- **`experiments/public-datasets/to_ecs.py`:** converte o CloudTrail bruto (`{"Records": [...]}`) para o formato da integração AWS do Elastic, que é o que a empresa terá em produção. Assim o adaptador `cloudtrail_data` que já existe lê a base sem mudar.
- **Entidades a partir do próprio log:** as bases não trazem inventário. Os buckets e as identidades que aparecem em chamadas bem-sucedidas viram nós `Bucket` e de identidade, marcados com a base de origem. Nenhuma aresta nasce do log, seguindo a regra do R25. A tela de acessos observados (R26) mostra quem tocou cada bucket.
- **Ambiente separado:** a carga das bases roda num Neo4j e num Elasticsearch próprios do experimento, com outras portas, num `docker compose`. Ela usa uma cópia da ontologia em que os adaptadores marcam `context.public_dataset` no lugar de `context.synthetic`. O grafo compartilhado do projeto e os testes não são tocados.
- **Gabarito:** a pasta do attack_data diz a técnica. O experimento confere se o padrão T1530 encontra, a partir do bucket, os acessos da identidade que atacou.
- **Relatório:** `experiments/public-datasets/RELATORIO.md` traz o que o pipeline leu e o que descartou, com os motivos e as contagens "N de M". Traz também o tempo e a conferência da divisão entre os bancos sobre o flaws.cloud.
- **Sem LLM:** nenhum dado dessas bases vai a um modelo. O flaws.cloud tem atividade real de pessoas, ainda que anonimizada. Levar essas bases a um LLM fica para uma decisão à parte.

Fora desta fatia, para changes seguintes:
- um adaptador para os eventos de gerenciamento (IAM, STS);
- o LANL (autenticação e fluxos), junto com a decisão do resumo `CONNECTS_TO` externo do R25;
- o BOTS v3, que vem pré-indexado no Splunk.

## Capabilities

### New Capabilities
- `public-datasets`: baixar, converter e carregar bases públicas de logs num ambiente separado, com gabarito por técnica e relatório do que foi lido.

### Modified Capabilities
(nenhuma)

## Impact

- **Código novo:** só em `experiments/public-datasets/` (`fetch.py`, `to_ecs.py`, `entities.py`, `run.py`, `docker-compose.yml`, `RELATORIO.md`).
- **Testes:**
  - `tests/test_public_datasets.py` usa amostras pequenas escritas à mão no formato do CloudTrail, e não as bases;
  - o teste com as bases baixadas pula quando elas não estão lá.
- **Documentação:**
  - `docs/roadmap.md`: o R27 fica em andamento, com as próximas fatias;
  - um parágrafo em `docs/roteiro-investigacao.md` sobre rodar o experimento.
- O código do pipeline (`context/`, `portal/`, `ontology/`) não deve mudar. Se a conversão mostrar que o adaptador precisa mudar, isso vira tarefa explícita, com teste.
