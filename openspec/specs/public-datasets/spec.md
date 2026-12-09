# public-datasets Specification

## Purpose

Testar o pipeline com logs reais de bases públicas de pesquisa, sem copiar as bases para o repositório, sem tocar o grafo compartilhado e sem levar os dados a um LLM.

## Requirements

### Requirement: Download conferido e fora do repositório
O experimento SHALL baixar cada base de um endereço fixo e conferir o hash de cada arquivo. Os arquivos SHALL ficar em `experiments/public-datasets/data/`, que o git ignora. O download SHALL registrar a fonte, a licença e a data de cada base.

#### Scenario: Hash diferente
- **WHEN** um arquivo baixado tem um hash diferente do registrado
- **THEN** o download para com erro, diz o arquivo e não deixa o arquivo na pasta de dados

#### Scenario: Nada no repositório
- **WHEN** o download termina
- **THEN** `git status` não mostra nenhum arquivo das bases

### Requirement: Conversão para o formato da integração do Elastic
A conversão SHALL transformar registros CloudTrail (`{"Records": [...]}`) em documentos no formato da integração AWS do Elastic, com os campos que os adaptadores leem. Registros sem os campos necessários ou fora do escopo da fatia SHALL ser descartados e contados por motivo.

#### Scenario: Leitura de objeto do S3
- **WHEN** a conversão recebe um `GetObject` bem-sucedido de uma role assumida num bucket
- **THEN** o documento traz `event.action`, `event.id`, `@timestamp`, `aws.cloudtrail.user_identity.arn`, `aws.cloudtrail.resources.arn` do bucket, `aws.s3.object.key`, `source.ip` e `cloud.account.id`, e o adaptador `cloudtrail_data` gera um fato `DataAccess` de leitura

#### Scenario: Evento de gerenciamento
- **WHEN** a conversão recebe um `AssumeRole` ou outro evento de gerenciamento
- **THEN** ele vira documento da fonte `cloudtrail_management`, com o alvo em `aws.cloudtrail.resources.arn` quando o registro traz `resources`

#### Scenario: Registro sem identidade
- **WHEN** um registro não tem `userIdentity.arn`, como uma chamada de um serviço da AWS
- **THEN** ele não vira documento e entra na contagem de descartados com o motivo

#### Scenario: Chamada negada
- **WHEN** um registro tem `errorCode` (por exemplo `AccessDenied`)
- **THEN** ele vira documento com `event.outcome: failure` e o código do erro, vai para a fonte à parte `cloudtrail_denied` (só o índice bruto, sem adaptador, porque o `cloudtrail_data` não lê o resultado da chamada) e não cria entidade

### Requirement: Entidades vindas do log
Sem inventário, o experimento SHALL criar nós para os buckets e as identidades que aparecem em chamadas bem-sucedidas, marcados com a base de origem, e um `Scope` para a conta de cada bucket, com a aresta `LOCATED_IN`. Ele MUST NOT criar outras arestas a partir dos eventos.

#### Scenario: Bucket e role de uma leitura
- **WHEN** uma base tem leituras bem-sucedidas da role `r` no bucket `b`
- **THEN** o grafo do experimento tem um nó `Bucket` `b` na sua conta e um nó de identidade para `r`, sem aresta entre eles, e os acessos ficam nos fatos `DataAccess`

### Requirement: Ambiente separado
A carga das bases SHALL rodar num Neo4j e num Elasticsearch do experimento (`docker-compose.yml`, em outras portas), passados à carga sem mudar as variáveis do projeto. Ela SHALL usar uma ontologia do experimento que marca os fatos com `context.public_dataset` e não com `context.synthetic`. O experimento MUST NOT escrever nos bancos do projeto.

#### Scenario: Bancos do projeto intactos
- **WHEN** o experimento roda
- **THEN** a contagem de nós e arestas do Neo4j do projeto e a dos índices do Elasticsearch do projeto ficam iguais

### Requirement: Gabarito por técnica
Para cada pasta do attack_data usada, o experimento SHALL conferir se o padrão da técnica, quando existe na ontologia, encontra os acessos da identidade atacante a partir do bucket alvo. O relatório SHALL dizer, por técnica, se encontrou.

#### Scenario: T1530
- **WHEN** o experimento carrega a pasta T1530 do attack_data
- **THEN** os acessos observados do bucket alvo trazem a identidade que fez as leituras, e o relatório marca a técnica como encontrada

### Requirement: Nenhum dado público a um LLM
O experimento MUST NOT enviar dados das bases públicas a um modelo de linguagem.

#### Scenario: Sem chamada a modelo
- **WHEN** o experimento roda do download ao relatório
- **THEN** nenhum passo chama o agente, o assistente de Cypher ou outro cliente de LLM

### Requirement: Volume do flaws.cloud
O experimento SHALL carregar o flaws.cloud inteiro nos bancos do experimento e registrar no relatório o tempo de carga, o pico de memória, o número de fatos por índice, o tamanho dos índices e o resultado da conferência da divisão entre os bancos.

#### Scenario: Grafo pequeno com fatos grandes
- **WHEN** o flaws.cloud é carregado
- **THEN** o índice `api_calls` tem um fato por evento distinto (as cópias com o mesmo `eventID` contam uma vez), o grafo continua só com as entidades vistas, a conferência da divisão entre os bancos não avisa e o pico de memória do experimento fica abaixo de 2 GB
