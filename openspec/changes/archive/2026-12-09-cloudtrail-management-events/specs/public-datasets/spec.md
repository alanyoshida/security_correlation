## MODIFIED Requirements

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

## ADDED Requirements

### Requirement: Volume do flaws.cloud
O experimento SHALL carregar o flaws.cloud inteiro nos bancos do experimento e registrar no relatório o tempo de carga, o número de fatos por índice, o tamanho dos índices e o resultado da conferência da divisão entre os bancos.

#### Scenario: Grafo pequeno com fatos grandes
- **WHEN** o flaws.cloud é carregado
- **THEN** o índice `api_calls` tem um fato por evento distinto (as cópias com o mesmo `eventID` contam uma vez), o grafo continua só com as entidades vistas e a conferência da divisão entre os bancos não avisa
