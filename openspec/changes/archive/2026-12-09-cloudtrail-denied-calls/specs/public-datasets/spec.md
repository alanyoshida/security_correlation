## MODIFIED Requirements

### Requirement: Conversão para o formato da integração do Elastic
A conversão SHALL transformar registros CloudTrail (`{"Records": [...]}`) em documentos no formato da integração AWS do Elastic, com os campos que os adaptadores leem. Registros sem os campos necessários ou fora do escopo da fatia SHALL ser descartados e contados por motivo.

#### Scenario: Leitura de objeto do S3
- **WHEN** a conversão recebe um `GetObject` bem-sucedido de uma role assumida num bucket
- **THEN** o documento traz `event.action`, `event.id`, `@timestamp`, `aws.cloudtrail.user_identity.arn`, `aws.cloudtrail.resources.arn` do bucket, `aws.s3.object.key`, `source.ip` e `cloud.account.id`, e o adaptador `cloudtrail_data` gera um fato `DataAccess` de leitura

#### Scenario: Evento de gerenciamento
- **WHEN** a conversão recebe um `AssumeRole` ou outro evento sem bucket
- **THEN** ele não vira documento e entra na contagem de descartados com o motivo

#### Scenario: Chamada negada
- **WHEN** um registro tem `errorCode` (por exemplo `AccessDenied`)
- **THEN** ele vira documento com `event.outcome: failure` e o código do erro, passa pelo adaptador `cloudtrail_data` como um fato `DataAccess` com resultado `failure` e não cria entidade
