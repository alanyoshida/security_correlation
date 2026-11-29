# Mapeamento Cartography → ontologia

Liga os rótulos e relações que o Cartography grava no Neo4j aos tipos e relações de `ontology.yaml`. Cobre o que o cenário T1078.004 usa, na AWS, mais Kubernetes e GitHub.

**Origem deste mapeamento**: documentação do esquema do Cartography (docs.cartography.dev), lida em 28/11/2026. Ainda não foi conferido contra um grafo real. A coluna "Conferir" marca o que a documentação não deixou claro e precisa ser verificado depois da primeira sincronização (tarefa 2.2).

## Tipos

| Tipo da ontologia | Rótulo no Cartography | Chave | Conferir |
|---|---|---|---|
| Credential | `AWSAccountAccessKey` | `accesskeyid` | |
| HumanIdentity | `AWSUser` | ARN | nome da propriedade do ARN |
| WorkloadIdentity | `AWSRole` | ARN | nome da propriedade do ARN |
| Identity (genérico) | `AWSPrincipal` | ARN | `AWSUser` e `AWSRole` também carregam este rótulo? |
| Scope, nível `scope` | `AWSAccount` | `id` (número da conta) | |
| Scope, nível `group` | `AWSOrganizationalUnit`, `AWSOrganizationRoot` | | |
| Scope, nível `organization` | `AWSOrganization` | | |
| Bucket | `AWSS3Bucket` | | propriedade-chave não confirmada |
| Database | `AWSRDSInstance` | `id` (igual ao ARN) | |
| VirtualMachine | `AWSEC2Instance` | `instanceid`; também tem `arn` | usar `arn` como chave canônica |
| Function | `AWSLambda` | `id` (igual ao ARN) | |
| Cluster | `AWSEKSCluster`, `KubernetesCluster` | `arn`; no Kubernetes, `external_id` guarda o ARN do EKS | |
| Workload | `KubernetesPod`, `KubernetesContainer` | | **lacuna parcial**, ver abaixo |
| Image | `AWSECRImage` | `digest` | |
| Repository | `GitHubRepository` | `id` (URL do repositório) | |
| NetworkAddress | propriedades `privateipaddress` e `publicipaddress` em `AWSEC2Instance`; nós `AWSEC2PrivateIp`, `AWSElasticIPAddress` | | **lacuna**, ver abaixo |
| BusinessUnit | não existe | | **lacuna**: vem da planilha (tarefa 3.3) |
| Owner | não existe | | **lacuna**: vem da planilha (tarefa 3.3) |
| Service | não existe | | **lacuna**: fora do cenário |

## Relações

| Relação da ontologia | No Cartography | Observação |
|---|---|---|
| AUTHENTICATES_AS | `(:AWSAccountAccessKey)-[:OWNED_BY]->(:AWSUser)` | Também existe o inverso `AWS_ACCESS_KEY`. |
| CAN_ASSUME | `(:AWSPrincipal)-[:STS_ASSUMEROLE_ALLOW]->(:AWSRole)` | |
| ACCESSES | `(:AWSPrincipal)-[:CAN_READ \| CAN_WRITE \| CAN_QUERY \| CAN_ADMINISTER \| …]->(recurso)` | **Cobertura limitada**, ver abaixo. O nome da relação vira o atributo `nivel`. |
| LOCATED_IN | `(:AWSAccount)-[:RESOURCE]->(recurso ou identidade)` | Sentido invertido: no Cartography a aresta sai da conta. |
| CHILD_OF | `(:AWSAccount \| :AWSOrganizationalUnit)-[:PARENT]->(:AWSOrganizationalUnit \| :AWSOrganizationRoot)` | |
| RUNS_IMAGE | `(:KubernetesContainer)-[:HAS_IMAGE]->(:AWSECRImage)` | Só para imagens no ECR. |
| BUILT_FROM | não existe | **lacuna**, ver abaixo |
| BELONGS_TO | não existe | **lacuna**: planilha |
| OWNED_BY | não existe | **lacuna**: planilha |
| HAS_ADDRESS | parcial | **lacuna**, ver abaixo |

Relações auxiliares úteis para a travessia: `(:AWSEKSCluster)-[:MAPS_TO]->(:KubernetesCluster)`, `(:KubernetesNamespace)-[:CONTAINS]->(:KubernetesPod)`, `(:KubernetesPod)-[:CONTAINS]->(:KubernetesContainer)`, `(:GitHubRepository)-[:OWNER]->(:GitHubOrganization)`, `(:AWSEC2Instance)-[:STS_ASSUMEROLE_ALLOW]->(:AWSRole)`.

## Lacunas e o que fazer com cada uma

**ACCESSES cobre pouco por padrão.** O Cartography só cria relações de permissão para o que está no arquivo `permission_relationships.yaml`. O padrão inclui leitura de S3 e mais alguns casos (escrita em S3 e DynamoDB, consulta e administração de RDS, sessão em EC2, leitura de segredos). Para o cenário, o raio de impacto de uma chave fica incompleto sem ampliar esse arquivo (opção `--permission-relationships-file`). É o ponto da tarefa 6.4: comparar com as permissões efetivas do Tenable Cloud Security.

**Credenciais temporárias não estão no grafo.** O inventário só conhece chaves de acesso de usuários IAM. Uma chave temporária de role (prefixo `ASIA`) não vira nó. Nesse caso `resolve_observable` precisa partir do ARN da sessão que o alerta do SecOps traz, e não do ID da chave. Vale registrar isso no padrão T1078.004 depois de ver um alerta real (tarefa 4.5).

**BUILT_FROM não existe.** Não há ligação entre imagem e repositório do GitHub. A ponte prevista são as labels OCI de origem gravadas pelo pipeline (tarefa 5.2), carregadas por um adaptador próprio.

**Workload é só pod e container.** A documentação lida não mostrou rótulo para deployment ou statefulset. Se não houver, o agrupamento por workload sai do nome e do namespace do pod. Conferir na tarefa 2.4.

**RUNS_IMAGE só cobre ECR.** Imagens em outros registries não são ligadas ao container. A propriedade `status_image_sha` do container guarda o digest e permite casar por valor.

**HAS_ADDRESS não é temporal.** O Cartography guarda o IP atual da instância como propriedade, sem `since` e `until`, e não guarda IP de pod. Para um IP em um horário passado, a resolução precisa vir dos logs do SecOps.

**BusinessUnit, Owner, BELONGS_TO e OWNED_BY** vêm da planilha, pela carga da tarefa 3.3.

## Cobertura do cenário T1078.004

| Salto do padrão | Situação |
|---|---|
| identity (AUTHENTICATES_AS) | coberto para chaves de usuário IAM; lacuna para chaves temporárias |
| assumable_identities (CAN_ASSUME) | coberto |
| reach (ACCESSES) | parcial, depende do arquivo de permissões |
| scope (LOCATED_IN) | coberto |
| hierarchy (CHILD_OF) | coberto, se a conta estiver em uma AWS Organization sincronizada |
| business_unit (BELONGS_TO) | lacuna, planilha |
| owner (OWNED_BY) | lacuna, planilha |
| image (RUNS_IMAGE) | coberto para Kubernetes com ECR |
| repository (BUILT_FROM) | lacuna, labels OCI |
