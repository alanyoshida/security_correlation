# Mapeamento Cartography → ontologia

Liga os rótulos e relações que o Cartography grava no Neo4j aos tipos e relações de `ontology.yaml`. Cobre o que o cenário T1078.004 usa, na AWS, mais Kubernetes e GitHub.

**Origem deste mapeamento**: documentação do esquema do Cartography (docs.cartography.dev), lida em 28/11/2026.

**Ensaio de 29/11/2026**: o Cartography 0.144.0 rodou contra uma AWS simulada (Moto). Os pontos marcados "confirmado no ensaio" foram vistos no grafo que ele gravou (ver `experiments/aws-rehearsal/RELATORIO.md`). Ainda falta conferir contra uma conta real (tarefa 8.6).

## Tipos

| Tipo da ontologia | Rótulo no Cartography | Chave | Conferir |
|---|---|---|---|
| Credential | `AWSAccountAccessKey` | `accesskeyid` | |
| HumanIdentity | `AWSUser` | `arn` (o `id` é igual) | confirmado no ensaio |
| WorkloadIdentity | `AWSRole` | `arn` (o `id` é igual) | confirmado no ensaio |
| Identity (genérico) | `AWSPrincipal` | `arn` | confirmado no ensaio: `AWSUser` e `AWSRole` também carregam este rótulo |
| Scope, nível `scope` | `AWSAccount` | `id` (número da conta) | |
| Scope, nível `group` | `AWSOrganizationalUnit`, `AWSOrganizationRoot` | | |
| Scope, nível `organization` | `AWSOrganization` | | |
| Bucket | `AWSS3Bucket` | `arn` | confirmado no ensaio: o `id` é o **nome** do bucket, não o ARN |
| Database | `AWSRDSInstance` | `id` (igual ao ARN) | |
| VirtualMachine | `AWSEC2Instance` | `arn` (`id` e `instanceid` são o ID da instância) | confirmado no ensaio |
| Function | `AWSLambda` | `id` (igual ao ARN) | |
| Cluster | `AWSEKSCluster`, `KubernetesCluster` | `arn`; no Kubernetes, `external_id` guarda o ARN do EKS | no ensaio com `kind`, `external_id` é o nome do contexto (`kind-eks-pagamentos`); no EKS, a ligação vem com `--managed-kubernetes eks` |
| Workload | `KubernetesDeployment` (pods ligados por `WORKLOAD_PARENT`, e `KubernetesReplicaSet` por `OWNED_BY`) | composta: `<ARN do cluster EKS>/namespaces/<ns>/deployments/<nome>`; o `id` do Cartography é o UID do Kubernetes | confirmado no ensaio com `kind` |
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
| ACCESSES | `(:AWSPrincipal)-[:CAN_READ \| CAN_WRITE \| CAN_QUERY \| CAN_ADMINISTER \| …]->(recurso)` | **Cobertura limitada**, ver abaixo. O nome da relação **não cabe** em `AccessLevel` (read, write, admin) e precisa de conversão; ver abaixo. |
| LOCATED_IN | `(:AWSAccount)-[:RESOURCE]->(recurso ou identidade)` | Sentido invertido: no Cartography a aresta sai da conta. Confirmado no ensaio, com um cuidado: `RESOURCE` é contenção genérica e também liga organização, raiz, OU e conta. Só o que sai de `AWSAccount` vira `LOCATED_IN`. |
| CHILD_OF | `(:AWSAccount \| :AWSOrganizationalUnit \| :AWSOrganizationRoot)-[:PARENT]->(:AWSOrganizationalUnit \| :AWSOrganizationRoot \| :AWSOrganization)` | Confirmado no ensaio: a cadeia vai até `AWSOrganization`. |
| USES_IDENTITY | `(:AWSEC2Instance \| :AWSLambda)-[:ASSUMES]->(:AWSRole)`; para workload, `(:KubernetesPod)-[:USES_SERVICE_ACCOUNT]->(:KubernetesServiceAccount)-[:ASSUMES_ROLE]->(:AWSRole)` | Descoberto no ensaio: vem do instance profile, da role de execução da Lambda e da anotação IRSA da service account. Também existe `STS_ASSUMEROLE_ALLOW` da computação para a role, que não deve virar `CAN_ASSUME`. |
| RUNS_IMAGE | `(:KubernetesContainer)-[:HAS_IMAGE]->(:AWSECRImage)` | Só para imagens no ECR. Fora dele, o digest está em `status_image_id` do container (confirmado no ensaio; `status_image_sha` veio vazio). |
| RUNS_ON | `(:KubernetesPod)-[:WORKLOAD_PARENT]->(:KubernetesDeployment)` e o cluster do Kubernetes | O workload roda no cluster EKS ligado ao `KubernetesCluster`. |
| BUILT_FROM | não existe | **lacuna**, ver abaixo |
| BELONGS_TO | não existe | **lacuna**: planilha |
| OWNED_BY | não existe | **lacuna**: planilha |
| HAS_ADDRESS | parcial | **lacuna**, ver abaixo |

Relações auxiliares úteis para a travessia: `(:AWSEKSCluster)-[:MAPS_TO]->(:KubernetesCluster)`, `(:KubernetesNamespace)-[:CONTAINS]->(:KubernetesPod)`, `(:KubernetesPod)-[:CONTAINS]->(:KubernetesContainer)`, `(:GitHubRepository)-[:OWNER]->(:GitHubOrganization)`, `(:AWSEC2Instance)-[:STS_ASSUMEROLE_ALLOW]->(:AWSRole)`.

## Lacunas e o que fazer com cada uma

**O arquivo de permissões precisa de caminho absoluto.** O padrão de `--permission-relationships-file` é relativo à pasta de onde o Cartography roda. Fora dela, o Cartography só avisa e não cria nenhuma aresta de permissão (visto no ensaio).

**Os níveis não cabem em `AccessLevel`.** O Cartography usa `CAN_READ`, `CAN_WRITE`, `CAN_QUERY`, `CAN_ADMINISTER`, `GET_SECRET`, `CAN_PASS_ROLE`, `CAN_EXECUTE_COMMAND` e `CAN_START_SESSION`. A ontologia aceita só read, write e admin. **Decidido em 29/11/2026: manter `AccessLevel` como está e converter.** `CAN_READ`, `CAN_QUERY` e `GET_SECRET` viram read; `CAN_WRITE` vira write; `CAN_ADMINISTER`, `CAN_PASS_ROLE`, `CAN_EXECUTE_COMMAND`, `CAN_START_SESSION`, `CAN_EXEC` e qualquer outro viram admin. O nome original fica no atributo `rule` da aresta (`cartography:CAN_QUERY`), então o detalhe não se perde.

**ACCESSES cobre pouco por padrão.** O Cartography só cria relações de permissão para o que está no arquivo `permission_relationships.yaml`. O padrão inclui leitura de S3 e mais alguns casos (escrita em S3 e DynamoDB, consulta e administração de RDS, sessão em EC2, leitura de segredos). Para o cenário, o raio de impacto de uma chave fica incompleto sem ampliar esse arquivo (opção `--permission-relationships-file`). É o ponto da tarefa 6.4: comparar com as permissões efetivas do Tenable Cloud Security.

**Credenciais temporárias não estão no grafo.** O inventário só conhece chaves de acesso de usuários IAM. Uma chave temporária de role (prefixo `ASIA`) não vira nó. Nesse caso `resolve_observable` precisa partir do ARN da sessão que o alerta do SecOps traz, e não do ID da chave. Vale registrar isso no padrão T1078.004 depois de ver um alerta real (tarefa 4.5).

**BUILT_FROM não existe.** Não há ligação entre imagem e repositório do GitHub. A ponte prevista são as labels OCI de origem gravadas pelo pipeline (tarefa 5.2), carregadas por um adaptador próprio.

**Workload: deployment existe, mas o ID é composto.** O ensaio com `kind` mostrou `KubernetesDeployment` e `KubernetesReplicaSet` (corrigindo a leitura da documentação). O `id` deles é o UID do Kubernetes, que muda se o objeto for recriado. Por isso a chave da ontologia é composta do ARN do cluster, do namespace e do nome.

**RUNS_IMAGE só cobre ECR.** Imagens em outros registries não são ligadas ao container. A propriedade `status_image_id` do container guarda o digest (no ensaio, `status_image_sha` veio vazio) e permite casar por valor.

**HAS_ADDRESS não é temporal, e o IP de pod não existe.** O Cartography guarda o IP atual da instância como propriedade (`privateipaddress`, e no `AWSNetworkInterface` ligado por `NETWORK_INTERFACE`), sem `since` e `until`. **Do pod, não guarda IP nenhum**, nem o atual (confirmado no ensaio com `kind`). Para o cenário do IP, o vínculo entre IP de pod, horário e workload tem que vir de outra fonte (SecOps, flow logs ou um coletor da API do Kubernetes). No ensaio, os nós `AWSEC2PrivateIp` não se ligaram à instância. O nome da VPC só vem com a sincronização de tags (`resourcegroupstaggingapi`). Para um IP em um horário passado, a resolução precisa vir dos logs do SecOps.

**Exposição: o Cartography traz o estado de agora** (ensaio de 16/12/2026, `experiments/aws-rehearsal/export_exposure.py`). Rótulos conferidos na versão 0.144.0:

- `LoadBalancerV2` (`scheme: internet-facing`), com `ELBV2_LISTENER` até `ELBV2Listener`, `MEMBER_OF_EC2_SECURITY_GROUP` até `EC2SecurityGroup` e `EXPOSE` até a `EC2Instance` de destino. O `EXPOSE` só aparece com a sincronização `ec2:load_balancer_v2:expose`, que não vem nas padrão;
- a regra aberta é `IpPermissionInbound` (`fromport`, `toport`, `protocol`), ligada ao security group por `MEMBER_OF_EC2_SECURITY_GROUP` (da regra para o grupo) e ao `IpRange` `0.0.0.0/0` por `MEMBER_OF_IP_RULE` (do range para a regra);
- a instância com IP público tem `publicipaddress`, e o security group vem pelo `NetworkInterface`. As propriedades `exposed_internet` vieram vazias;
- no Kubernetes, `KubernetesService` (`type: LoadBalancer`) e `KubernetesIngress`, ligados por `TARGETS` (do ingress para o service e do service para os pods).

Lacunas:

- **Sem fim de exposição.** Uma regra fechada some na sincronização seguinte, sem data. O adaptador aceita `rule_removed_at`, mas do Cartography ela vem sempre vazia. O histórico viria da configuração da conta (R23).
- **O `Service` não guarda porta nem anotações.** A exposição pelo `Service` fica sem porta e sem o security group; a do `Ingress` tem a porta do backend.
- **Bucket público não vem do Cartography.** É um achado de CSPM, pela fonte `cspm_exposure`.
- **O kind não tem load balancer.** O `Service` fica sem IP externo; a exposição vale pelo tipo.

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
| image (RUNS_IMAGE) | coberto para Kubernetes com ECR; fora do ECR, pelo digest do container |
| repository (BUILT_FROM) | lacuna, labels OCI |
