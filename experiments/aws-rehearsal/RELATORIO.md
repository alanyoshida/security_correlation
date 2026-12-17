# Ensaio da etapa 2 sem cloud: Cartography contra uma AWS simulada

Rodado em 29/11/2026. O objetivo era adiantar a etapa 2 do spike (tarefas 8.2, 8.3 e 8.6 da change `context-graph-spike`) sem acesso à cloud. Para isso, o Cartography rodou contra uma AWS simulada. Depois, o grafo que ele gravou foi traduzido para a ontologia, conferido pelo `cogl verify` e percorrido pelas ferramentas de investigação do projeto.

O resultado vale para o **formato** do que o Cartography grava, não para a cobertura de uma conta real. O simulador só tem o que o `seed.py` criou.

## Como foi montado

| Peça | Versão | Observação |
|---|---|---|
| AWS simulada | Moto 5.2.5 (`motoserver/moto`), em `127.0.0.1:5000` | O LocalStack foi descartado: a versão 2026.10.6 exige um token de licença até para os serviços gratuitos ("License activation failed… LOCALSTACK_AUTH_TOKEN"). |
| Cartography | 0.144.0, numa `.venv` própria com Python 3.12, instalada com `uv` | Com o `pip` no Python 3.14, a resolução de dependências desistiu ("resolution too deep"). O Cartography avisa que é testado só no Python 3.13 ou mais novo. |
| Neo4j do ensaio | 5.26 community, em `127.0.0.1:7688`, sem senha | Separado do grafo do projeto, que não foi tocado. |

O `seed.py` cria um ambiente parecido com o cenário sintético:

- **Organização:** uma organização com a OU `producao`.
- **Identidades:**
  - o usuário `ci-deploy`, com chave de acesso, que pode assumir a `deploy-role`;
  - a `deploy-role`, com `s3:*` no bucket de comprovantes;
  - a `api-checkout-role`, da instância EC2 e da Lambda, que lê os comprovantes, consulta o RDS e pode assumir a `conciliacao-cross-role`;
  - a `conciliacao-cross-role`, que lê e escreve o bucket de logs.
- **Recursos:** a instância `api-checkout` com o IP `10.20.3.17`, o RDS `db-pagamentos`, a Lambda `etl-vendas`, o cluster EKS `eks-pagamentos` e uma imagem no ECR.

Para repetir o ensaio, a partir de `experiments/aws-rehearsal/`:

```bash
docker compose up -d
```

```bash
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python cartography==0.144.0
```

```bash
AWS_ENDPOINT_URL=http://127.0.0.1:5000 .venv/bin/python seed.py
```

```bash
AWS_ENDPOINT_URL=http://127.0.0.1:5000 AWS_ACCESS_KEY_ID=testing AWS_SECRET_ACCESS_KEY=testing AWS_DEFAULT_REGION=us-east-1 .venv/bin/python run_cartography.py --neo4j-uri bolt://127.0.0.1:7688 --selected-modules aws --aws-regions us-east-1 --aws-best-effort-mode --permission-relationships-file "$(.venv/bin/python -c 'import cartography,os;print(os.path.join(os.path.dirname(cartography.__file__),"data","permission_relationships.yaml"))')" --aws-requested-syncs "iam,iaminstanceprofiles,s3,ec2:vpc,ec2:subnet,ec2:instance,ec2:network_interface,ecr,lambda_function,rds,eks,permission_relationships"
```

```bash
.venv/bin/python inspect_graph.py > data/inspection.json
```

O último passo roda da raiz do projeto, com a `.venv` do projeto:

```bash
.venv/bin/python experiments/aws-rehearsal/translate.py
```

## O que o Cartography gravou

A sincronização terminou sem erro. O grafo ficou com 1 conta, 3 roles, 1 usuário e 1 chave de acesso, 2 buckets, 1 instância EC2, 1 RDS, 1 Lambda, 1 cluster EKS, 1 imagem no ECR e a hierarquia da organização, além dos nós auxiliares (políticas, sub-redes, VPCs e interfaces de rede).

As arestas de permissão saíram exatamente como as políticas do seed definem:

| Principal | Relação | Alvo |
|---|---|---|
| `deploy-role` | `CAN_READ`, `CAN_WRITE` | `comprovantes-pagamentos` |
| `api-checkout-role` | `CAN_READ` | `comprovantes-pagamentos` |
| `api-checkout-role` | `CAN_QUERY` | `db-pagamentos` |
| `conciliacao-cross-role` | `CAN_READ`, `CAN_WRITE` | `logs-centralizados` |

O `ci-deploy` não recebe aresta direta, só o alcance pela `deploy-role`, e isso está certo.

## Os pontos "Conferir" do mapeamento

| Ponto | Resposta no ensaio |
|---|---|
| Propriedade do ARN em `AWSUser` e `AWSRole` | `arn`, e o `id` é igual ao ARN |
| `AWSUser` e `AWSRole` carregam `AWSPrincipal`? | Sim, os dois |
| Chave do `AWSS3Bucket` | O `id` é o **nome** do bucket. O ARN está em `arn`, que deve ser a chave canônica. |
| Chave do `AWSEC2Instance` | `id` e `instanceid` são o ID da instância, e `arn` existe. Usar `arn`. |
| Sentido de `RESOURCE` | Sai do contêiner para o que ele contém. **Mas não é só conta para recurso:** também vai da organização para a raiz, da raiz para a OU e da OU para a conta. Só o `RESOURCE` que sai de `AWSAccount` vira `LOCATED_IN`. A hierarquia vem de `PARENT`. |
| Chave de acesso | `(:AWSAccountAccessKey)-[:OWNED_BY]->(:AWSUser)` e o inverso `AWS_ACCESS_KEY`, como estava no mapeamento |
| Hierarquia | `(:AWSAccount)-[:PARENT]->(:AWSOrganizationalUnit)-[:PARENT]->(:AWSOrganizationRoot)-[:PARENT]->(:AWSOrganization)` |
| IP da instância | Fica na propriedade `privateipaddress` e no `AWSNetworkInterface`, ligado por `NETWORK_INTERFACE`. Os nós `AWSEC2PrivateIp` não se ligaram à instância. Não há histórico, como o mapeamento já dizia. |

## O que o ensaio acrescentou ao mapeamento

- **`USES_IDENTITY` existe no Cartography.** A ligação é `(:AWSEC2Instance|:AWSLambda)-[:ASSUMES]->(:AWSRole)`, pelo instance profile e pela role de execução da Lambda. O mapeamento não tinha essa relação. Também existe `STS_ASSUMEROLE_ALLOW` da instância e da Lambda para a role. Esse caminho não deve virar `CAN_ASSUME`, que é de identidade para identidade.
- **Os níveis de permissão não cabem em `AccessLevel`.** O Cartography usa `CAN_READ`, `CAN_WRITE`, `CAN_QUERY`, `CAN_ADMINISTER`, `GET_SECRET`, `CAN_PASS_ROLE`, `CAN_EXECUTE_COMMAND` e `CAN_START_SESSION`. A ontologia aceita só `read`, `write` e `admin`. Na primeira tradução, o `cogl verify` acusou o nível `query` (defeito D16).
  - A tradução do ensaio converte os níveis assim: `CAN_QUERY` e `GET_SECRET` viram `read`; `CAN_ADMINISTER`, `CAN_PASS_ROLE`, `CAN_EXECUTE_COMMAND` e `CAN_START_SESSION` viram `admin`. O nome original fica em `rule`.
  - **Decidido em 29/11/2026:** `AccessLevel` fica como está (read, write e admin), com essa conversão. O nome original do Cartography continua no `rule` da aresta.
- **O arquivo de permissões precisa de caminho absoluto.** O padrão de `--permission-relationships-file` é relativo (`cartography/data/permission_relationships.yaml`). Rodando de outra pasta, o Cartography só avisa e **não cria nenhuma aresta de permissão**. Na conta real, passar o caminho absoluto, ou o arquivo ampliado da tarefa 6.4.
- **O tamanho das permissões precisa ser medido na conta real.** No ensaio saíram 6 arestas para 4 principais. Na conta real, o número depende do arquivo de permissões e de quantas políticas usam `*`.

## Tradução, `cogl verify` e travessia

O `translate.py` lê o grafo do Cartography, converte os rótulos e as relações seguindo o mapeamento corrigido acima e grava o resultado como nós `:Entity` no mesmo Neo4j do ensaio.

| | Resultado |
|---|---|
| Nós traduzidos | 18: 4 escopos, 4 identidades, 1 credencial, 2 buckets, 1 banco, 1 VM, 1 função, 1 cluster, 1 imagem e 1 endereço |
| Arestas traduzidas | 25: 10 `LOCATED_IN`, 6 `ACCESSES`, 3 `CHILD_OF`, 2 `CAN_ASSUME`, 2 `USES_IDENTITY`, 1 `AUTHENTICATES_AS` e 1 `HAS_ADDRESS` |
| `cogl verify` | Nenhum defeito, depois de duas correções: o `digest` da imagem, que faltava na tradução (D11), e o nível de acesso (D16) |

**T1078.004, a partir da chave de acesso** (o cenário de chave comprometida):

| Salto | Alcançado |
|---|---|
| identidade | `user/ci-deploy` |
| identidades assumíveis | `role/deploy-role` |
| alcance | `comprovantes-pagamentos` (read e write) |
| escopo | a conta `123456789012` |
| BU, dono, imagem, repositório | vazios, como o mapeamento previa: vêm da planilha e das labels OCI |

**T1071, a partir do IP da instância** (o cenário do IP):

| Salto | Alcançado |
|---|---|
| recurso | a instância `api-checkout` |
| escopo e hierarquia | a conta, a OU, a raiz e a organização |
| identidade | `role/api-checkout-role`, pelo `ASSUMES` traduzido em `USES_IDENTITY` |
| identidades assumíveis | `role/conciliacao-cross-role` |
| alcance | `db-pagamentos` (read), `comprovantes-pagamentos` (read), `logs-centralizados` (read e write) |
| cluster, imagem, repositório | vazios: a instância é EC2, não workload de Kubernetes |

As duas travessias chegaram exatamente ao que o seed criou.

## Kubernetes com `kind`

Na segunda parte, o ensaio subiu um cluster `kind` (Kubernetes 1.34) chamado `eks-pagamentos`, com o `k8s.yaml`:

- o deployment `api-checkout` com 3 pods e uma service account anotada com a role `api-checkout-role` (IRSA);
- o deployment `worker-conciliacao`;
- as imagens com nome no padrão do ECR, carregadas direto no nó.

O módulo de Kubernetes do Cartography rodou no mesmo Neo4j, ao lado dos dados da AWS:

```bash
.venv/bin/python run_cartography.py --neo4j-uri bolt://127.0.0.1:7688 --selected-modules kubernetes --k8s-kubeconfig data/kubeconfig
```

A sincronização terminou sem erro.

**O que ele grava:**
- **Deployments.** `KubernetesDeployment` e `KubernetesReplicaSet` existem: o pod se liga ao deployment por `WORKLOAD_PARENT` e ao ReplicaSet por `OWNED_BY`. Isso corrige o mapeamento, que dizia "workload é só pod e container". O `id` do deployment é o UID do Kubernetes, por isso a tradução compõe a chave: ARN do cluster + namespace + nome.
- **IRSA.** `(:KubernetesServiceAccount)-[:ASSUMES_ROLE]->(:AWSRole)` liga o workload à role da AWS. É mais uma fonte de `USES_IDENTITY`.
- **Imagem.** O container traz o nome em `image` e o digest em `status_image_id`; `status_image_sha` veio vazio. `HAS_IMAGE` só aparece para imagem baixada de um ECR real, então a tradução liga o workload ao digest do container.
- **Cluster.** O `KubernetesCluster` do `kind` não tem ARN (`external_id` = `kind-eks-pagamentos`). Num EKS, a ligação com o cluster da AWS vem de `--managed-kubernetes eks`. No ensaio, a tradução liga os dois pelo nome, como um atalho que só vale aqui.
- **O pod não tem IP no grafo.** O Cartography não guarda o IP do pod, nem o atual. Para o cenário do IP, esse vínculo precisa de outra fonte. O ensaio usou um retrato da API do Kubernetes (`kubectl get pods -A -o json` em `data/pods.json`), com `since` na criação do pod e `until` quando ele está sendo apagado. Esse retrato faz o papel do SecOps ou dos flow logs.

**A tradução com Kubernetes** chegou a 29 nós e 36 arestas, e o `cogl verify` não acusou defeitos.

**T1071 a partir do IP de um pod da `api-checkout`:**

| Salto | Alcançado |
|---|---|
| recurso | o workload `.../namespaces/apps/deployments/api-checkout` |
| escopo e hierarquia | a conta, a OU, a raiz e a organização |
| cluster | `cluster/eks-pagamentos` |
| imagem | o digest do container |
| identidade | `role/api-checkout-role`, pela IRSA |
| identidades assumíveis | `role/conciliacao-cross-role` |
| alcance | `db-pagamentos` (read), `comprovantes-pagamentos` (read), `logs-centralizados` (read e write) |
| repositório | vazio: depende das labels OCI (tarefa 5.2) |

É o mesmo caminho do cenário sintético, agora a partir do que o Cartography grava, mais o retrato dos IPs de pod.

Para repetir a parte de Kubernetes, a partir de `experiments/aws-rehearsal/`:

```bash
kind create cluster --name eks-pagamentos --kubeconfig data/kubeconfig
```

Com Docker usando o containerd como armazenamento de imagens, o `kind load docker-image` falha em imagens de várias plataformas ("content digest … not found"). O contorno foi salvar só a imagem `linux/amd64` num arquivo (`docker save --platform linux/amd64`) e carregar com `kind load image-archive`. Depois:

```bash
KUBECONFIG=data/kubeconfig kubectl apply -f k8s.yaml
```

```bash
KUBECONFIG=data/kubeconfig kubectl get pods -A -o json > data/pods.json
```

## Exposição à internet (16/12/2026)

Parte da change `exposure-adapters` (R7, fase 2). O `seed.py` cria um ALB `lb-api-checkout` com listener 443, um security group aberto em 443 para `0.0.0.0/0` e a instância do `api-checkout` como alvo; um bastion com IP público e a porta 22 aberta; e o bucket `comprovantes-pagamentos` com ACL pública. O `k8s.yaml` acrescenta um `Service` `LoadBalancer` e um `Ingress` na frente do `api-checkout`.

O Cartography roda como antes, mais `ec2:security_group` e `ec2:load_balancer_v2`, e depois a sincronização `ec2:load_balancer_v2:expose`, que cria a aresta do load balancer até a instância:

```bash
AWS_ENDPOINT_URL=http://127.0.0.1:5000 AWS_ACCESS_KEY_ID=testing AWS_SECRET_ACCESS_KEY=testing AWS_DEFAULT_REGION=us-east-1 .venv/bin/python run_cartography.py --neo4j-uri bolt://127.0.0.1:7688 --selected-modules aws --aws-regions us-east-1 --aws-best-effort-mode --aws-requested-syncs "ec2:load_balancer_v2:expose"
```

Com o grafo traduzido (`translate.py`), o `export_exposure.py` lê o Neo4j do ensaio, escreve `data/cloud_exposure.json` e `data/kubernetes_exposure.json` e carrega os dois com os mesmos adaptadores dos dados sintéticos:

```bash
.venv/bin/python experiments/aws-rehearsal/export_exposure.py
```

Resultado: 2 documentos de `cloud_exposure` e 2 de `kubernetes_exposure`, sem pendências.

| Fonte | Exposto | Porta | Aberto por | Leva a |
|---|---|---|---|---|
| `cloud_exposure` | `lb-api-checkout` (EntryPoint) | 443 | security group do ALB | instância do `api-checkout` |
| `cloud_exposure` | bastion (VirtualMachine) | 22 | security group do bastion | — |
| `kubernetes_exposure` | `Service` `api-checkout` (EntryPoint) | — | — | workload `api-checkout` |
| `kubernetes_exposure` | `Ingress` `api-checkout` (EntryPoint) | 443 | — | workload `api-checkout` |

O `CAMINHO-ATAQUE` a partir da internet chega às duas portas de entrada, ao bastion, ao workload e à instância, segue para a imagem, a `api-checkout-role`, a `conciliacao-cross-role` e os três alvos de acesso: o bucket `comprovantes-pagamentos`, o `db-pagamentos` e o `logs-centralizados`.

O que ficou de fora e por quê está em `ontology/cartography-mapping.md`: o fim da exposição (o Cartography só tem o estado atual), a porta e as anotações do `Service`, o bucket público (vem de CSPM, fonte `cspm_exposure`) e o IP externo, que o kind não tem.

## O que o simulador não cobre

O `run_cartography.py` contorna três lacunas do Moto, todas fora do formato do grafo:

- **"Service last accessed" do IAM.** O Moto não implementa. Sem o contorno, o Cartography tenta por vários minutos com backoff. Na conta real, essa etapa traz as datas de último uso.
- **Entradas de acesso do EKS (`ListAccessEntries`).** O Moto não implementa, e a falha **interrompe a sincronização da conta mesmo no modo best-effort**. Na conta real, vale observar se uma falha parecida (por falta de permissão) interrompe tudo também.
- **Tempo de backoff.** O wrapper limita cada chamada a 2 tentativas e 5 s, para o modo best-effort seguir rápido.
- **Histórico do AWS Config** (16/12/2026, change `resource-config`). Com o gravador do Config ligado no Moto 5.2.5, `GetResourceConfigHistory` devolve erro 500 para o bucket e "recurso não descoberto" para o security group. Por isso o coletor `context/config_history.py` só foi provado nos dados sintéticos. A região dos recursos, que o Cartography grava em `region`, já entra na tradução (`translate.py`).

Ficaram fora do ensaio:

- o módulo do GitHub, e com ele a ponte entre imagem e repositório (tarefas 8.4 e 5.2);
- o Tenable (8.5);
- o volume real (8.3);
- o IP com histórico, que o Cartography não guarda;
- a VPC pelo nome: o nome só vem com a sincronização de tags (`resourcegroupstaggingapi`), que o ensaio não ligou. Por isso a rede do endereço ficou com o ID da VPC.

## O que muda para a etapa 2 real

1. Passar `--permission-relationships-file` com caminho absoluto.
2. Rodar o Cartography no Python 3.13 ou mais novo, que é a versão testada.
3. Na tradução, aplicar as correções do mapeamento: `USES_IDENTITY` a partir de `ASSUMES`, `LOCATED_IN` só a partir da conta, e o nome do bucket fora da chave.
4. Converter os níveis de permissão para `AccessLevel` como no `translate.py` (decidido: read, write e admin, com o original em `rule`).
5. Incluir `resourcegroupstaggingapi` nas sincronizações, para ter o nome da VPC e as tags de ambiente.
6. Rodar o módulo de Kubernetes com `--managed-kubernetes eks`, para ligar o cluster do Kubernetes ao EKS.
7. Escolher a fonte do IP de pod com horário (SecOps, flow logs ou um coletor da API do Kubernetes): o Cartography não traz IP de pod.
