# Design

## Context

- A empresa terá o CloudTrail pela integração AWS do Elastic (campos `aws.cloudtrail.*`, `event.*`, `cloud.*`). O cenário sintético já usa esse formato, e o adaptador `cloudtrail_data` lê os eventos de dados do S3.
- As bases públicas vêm no formato bruto do CloudTrail (`{"Records": [{eventTime, eventName, eventSource, userIdentity, requestParameters, resources, sourceIPAddress, errorCode, ...}]}`).
- `context.load` aceita `--source-dir` e `--ontology`. Os bancos vêm de `NEO4J_*` e `ELASTIC_*` do ambiente.
- O padrão T1530 já existe na ontologia, e a tela de acessos observados (R26) mostra quem tocou um bucket.
- O ensaio do Cartography (`experiments/aws-rehearsal`) já usou um Neo4j separado, na porta 7688.

## Goals / Non-Goals

**Goals:**
- Ver o pipeline ler CloudTrail real de ponta a ponta, sem mudar o código do pipeline.
- Medir o que se perde na conversão e por quê.
- Medir volume com o flaws.cloud.
- Conferir uma técnica com gabarito.

**Non-Goals:**
- Eventos de gerenciamento (IAM, STS) e um adaptador para eles.
- LANL, BOTS e Azure AD.
- Levar os dados a um LLM.
- Permissões (`ACCESSES`): nenhuma base traz inventário de IAM.

## Decisions

**1. Converter para o formato da integração, em vez de escrever um adaptador para o formato bruto.**
- O que roda em produção é a integração. Testar o adaptador de produção sobre dados reais é o que interessa.
- *Alternativa:* um adaptador novo para o formato bruto. Foi descartada porque testaria um caminho que a empresa não usa.
- *O risco:* a conversão pode esconder diferenças que a integração real teria. Para reduzir isso, ela segue a documentação dos campos da integração AWS do Elastic, e o relatório lista os campos do bruto que ela não usou.

**2. Download com endereço e hash fixos, e nada no repositório.** O `fetch.py` tem uma tabela (base, arquivo, URL, sha256, licença). Uma base sem licença declarada, como o flaws.cloud, nunca vira fixture. Os testes usam amostras escritas à mão.

**3. Entidades a partir do log, sem arestas.**
- Um script (`entities.py`) monta o `graph.json` do experimento com os buckets e as identidades vistos em chamadas bem-sucedidas. Uma role assumida vira a role, sem a sessão, com a mesma normalização `assumed_role_arn` do adaptador.
- O nó leva `context.public_dataset` e não tem permissões.
- A carga põe todo recurso num escopo. Por isso, a conta de cada bucket (`recipientAccountId`) vira um `Scope` (`aws-account:<conta>`) com a aresta `LOCATED_IN`. É estrutura, e não evento.
- Isso segue a regra do R25: nenhum evento cria aresta.
- **As chamadas negadas** viram documentos com `event.outcome: failure`, mas vão para a fonte à parte `cloudtrail_denied`, só no índice bruto. O motivo é que o adaptador `cloudtrail_data` não lê `event.outcome`: uma leitura negada viraria um fato `DataAccess` igual a uma leitura que aconteceu. Isso é um achado para produção, registrado no relatório e no roadmap.

**4. Ambiente e ontologia do experimento.**
- O `docker-compose.yml` sobe um Neo4j 5.26 e um Elasticsearch com outras portas.
- O `run.py` copia `ontology/` para `experiments/public-datasets/data/ontology/` e troca o `fixed` dos adaptadores por `context.public_dataset: <base>`. Depois chama `context.load` passando os bancos do experimento direto (`graph`, `facts`), sem mexer nas variáveis do projeto.
- O código do pipeline não muda.

**5. Gabarito pelo que a tela mostra.** Para o T1530, o experimento chama o endpoint dos acessos observados do portal (R26) sobre o bucket alvo, numa janela de 30 dias, com o app apontado para os bancos do experimento. Ele confere se a identidade atacante aparece.

## Risks / Trade-offs

- **Os endereços das bases mudam.** → Hash fixo. O download falha com uma mensagem clara, e o relatório guarda a data da conferência.
- **O flaws.cloud tem poucos eventos de dados do S3, porque a maioria é de gerenciamento.** → Ele serve para medir volume do índice bruto e o descarte. O relatório diz quantos viraram fatos ("N de M").
- **Atividade real de pessoas.** → Fica só na máquina, em bancos do experimento, sem LLM e sem cópia no repositório. O relatório cita as fontes.
