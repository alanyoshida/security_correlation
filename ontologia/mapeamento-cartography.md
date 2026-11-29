# Mapeamento Cartography → ontologia

Liga os rótulos e relações que o Cartography grava no Neo4j aos tipos e relações de `ontologia.yaml`. Cobre o que o cenário T1078.004 usa, na AWS, mais Kubernetes e GitHub.

**Origem deste mapeamento**: documentação do esquema do Cartography (docs.cartography.dev), lida em 28/11/2026. Ainda não foi conferido contra um grafo real. A coluna "Conferir" marca o que a documentação não deixou claro e precisa ser verificado depois da primeira sincronização (tarefa 2.2).

## Tipos

| Tipo da ontologia | Rótulo no Cartography | Chave | Conferir |
|---|---|---|---|
| Credencial | `AWSAccountAccessKey` | `accesskeyid` | |
| IdentidadeHumana | `AWSUser` | ARN | nome da propriedade do ARN |
| IdentidadeDeWorkload | `AWSRole` | ARN | nome da propriedade do ARN |
| Identidade (genérico) | `AWSPrincipal` | ARN | `AWSUser` e `AWSRole` também carregam este rótulo? |
| Escopo, nível `escopo` | `AWSAccount` | `id` (número da conta) | |
| Escopo, nível `agrupador` | `AWSOrganizationalUnit`, `AWSOrganizationRoot` | | |
| Escopo, nível `organizacao` | `AWSOrganization` | | |
| Bucket | `AWSS3Bucket` | | propriedade-chave não confirmada |
| Banco | `AWSRDSInstance` | `id` (igual ao ARN) | |
| MaquinaVirtual | `AWSEC2Instance` | `instanceid`; também tem `arn` | usar `arn` como chave canônica |
| Funcao | `AWSLambda` | `id` (igual ao ARN) | |
| Cluster | `AWSEKSCluster`, `KubernetesCluster` | `arn`; no Kubernetes, `external_id` guarda o ARN do EKS | |
| Workload | `KubernetesPod`, `KubernetesContainer` | | **lacuna parcial**, ver abaixo |
| Imagem | `AWSECRImage` | `digest` | |
| Repo | `GitHubRepository` | `id` (URL do repositório) | |
| EnderecoRede | propriedades `privateipaddress` e `publicipaddress` em `AWSEC2Instance`; nós `AWSEC2PrivateIp`, `AWSElasticIPAddress` | | **lacuna**, ver abaixo |
| BU | não existe | | **lacuna**: vem da planilha (tarefa 3.3) |
| Responsavel | não existe | | **lacuna**: vem da planilha (tarefa 3.3) |
| Servico | não existe | | **lacuna**: fora do cenário |

## Relações

| Relação da ontologia | No Cartography | Observação |
|---|---|---|
| AUTENTICA_COMO | `(:AWSAccountAccessKey)-[:OWNED_BY]->(:AWSUser)` | Também existe o inverso `AWS_ACCESS_KEY`. |
| PODE_ASSUMIR | `(:AWSPrincipal)-[:STS_ASSUMEROLE_ALLOW]->(:AWSRole)` | |
| ACESSA | `(:AWSPrincipal)-[:CAN_READ \| CAN_WRITE \| CAN_QUERY \| CAN_ADMINISTER \| …]->(recurso)` | **Cobertura limitada**, ver abaixo. O nome da relação vira o atributo `nivel`. |
| ESTA_EM | `(:AWSAccount)-[:RESOURCE]->(recurso ou identidade)` | Sentido invertido: no Cartography a aresta sai da conta. |
| FILHO_DE | `(:AWSAccount \| :AWSOrganizationalUnit)-[:PARENT]->(:AWSOrganizationalUnit \| :AWSOrganizationRoot)` | |
| EXECUTA | `(:KubernetesContainer)-[:HAS_IMAGE]->(:AWSECRImage)` | Só para imagens no ECR. |
| CONSTRUIDA_DE | não existe | **lacuna**, ver abaixo |
| PERTENCE_A | não existe | **lacuna**: planilha |
| TEM_DONO | não existe | **lacuna**: planilha |
| TEM_ENDERECO | parcial | **lacuna**, ver abaixo |

Relações auxiliares úteis para a travessia: `(:AWSEKSCluster)-[:MAPS_TO]->(:KubernetesCluster)`, `(:KubernetesNamespace)-[:CONTAINS]->(:KubernetesPod)`, `(:KubernetesPod)-[:CONTAINS]->(:KubernetesContainer)`, `(:GitHubRepository)-[:OWNER]->(:GitHubOrganization)`, `(:AWSEC2Instance)-[:STS_ASSUMEROLE_ALLOW]->(:AWSRole)`.

## Lacunas e o que fazer com cada uma

**ACESSA cobre pouco por padrão.** O Cartography só cria relações de permissão para o que está no arquivo `permission_relationships.yaml`. O padrão inclui leitura de S3 e mais alguns casos (escrita em S3 e DynamoDB, consulta e administração de RDS, sessão em EC2, leitura de segredos). Para o cenário, o raio de impacto de uma chave fica incompleto sem ampliar esse arquivo (opção `--permission-relationships-file`). É o ponto da tarefa 6.4: comparar com as permissões efetivas do Tenable Cloud Security.

**Credenciais temporárias não estão no grafo.** O inventário só conhece chaves de acesso de usuários IAM. Uma chave temporária de role (prefixo `ASIA`) não vira nó. Nesse caso `resolver_observavel` precisa partir do ARN da sessão que o alerta do SecOps traz, e não do ID da chave. Vale registrar isso no padrão T1078.004 depois de ver um alerta real (tarefa 4.5).

**CONSTRUIDA_DE não existe.** Não há ligação entre imagem e repositório do GitHub. A ponte prevista são as labels OCI de origem gravadas pelo pipeline (tarefa 5.2), carregadas por um adaptador próprio.

**Workload é só pod e container.** A documentação lida não mostrou rótulo para deployment ou statefulset. Se não houver, o agrupamento por workload sai do nome e do namespace do pod. Conferir na tarefa 2.4.

**EXECUTA só cobre ECR.** Imagens em outros registries não são ligadas ao container. A propriedade `status_image_sha` do container guarda o digest e permite casar por valor.

**TEM_ENDERECO não é temporal.** O Cartography guarda o IP atual da instância como propriedade, sem `desde` e `ate`, e não guarda IP de pod. Para um IP em um horário passado, a resolução precisa vir dos logs do SecOps.

**BU, Responsavel, PERTENCE_A e TEM_DONO** vêm da planilha, pela carga da tarefa 3.3.

## Cobertura do cenário T1078.004

| Salto do padrão | Situação |
|---|---|
| identidade (AUTENTICA_COMO) | coberto para chaves de usuário IAM; lacuna para chaves temporárias |
| identidades_assumiveis (PODE_ASSUMIR) | coberto |
| alcance (ACESSA) | parcial, depende do arquivo de permissões |
| escopo (ESTA_EM) | coberto |
| hierarquia (FILHO_DE) | coberto, se a conta estiver em uma AWS Organization sincronizada |
| bu (PERTENCE_A) | lacuna, planilha |
| dono (TEM_DONO) | lacuna, planilha |
| imagem (EXECUTA) | coberto para Kubernetes com ECR |
| repo (CONSTRUIDA_DE) | lacuna, labels OCI |
