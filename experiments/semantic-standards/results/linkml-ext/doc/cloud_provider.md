---
search:
  boost: 5.0
---

# Slot: cloud_provider 

<div data-search-exclude markdown="1">



URI: [sec:cloud_provider](https://example.org/security#cloud_provider)
<!-- no inheritance hierarchy -->





## Applicable Classes

| Name | Description | Modifies Slot |
| --- | --- | --- |
| [Entity](Entity.md) | Anything stored as a node of the graph |  no  |
| [Resource](Resource.md) | Qualquer coisa provisionada em cloud |  no  |
| [Compute](Compute.md) |  |  no  |
| [VirtualMachine](VirtualMachine.md) |  |  no  |
| [Workload](Workload.md) | Carga em Kubernetes (deployment, statefulset) e seus pods |  no  |
| [Function](Function.md) | Serverless |  no  |
| [Cluster](Cluster.md) |  |  no  |
| [DataStore](DataStore.md) |  |  no  |
| [Database](Database.md) |  |  no  |
| [Bucket](Bucket.md) |  |  no  |
| [Network](Network.md) |  |  no  |
| [Identity](Identity.md) |  |  no  |
| [HumanIdentity](HumanIdentity.md) |  |  no  |
| [WorkloadIdentity](WorkloadIdentity.md) | Role, service account, service principal, managed identity |  no  |
| [Credential](Credential.md) | Chave de acesso, chave de service account, segredo de cliente |  no  |
| [Scope](Scope.md) | Contêiner da hierarquia do provedor |  no  |
| [BusinessUnit](BusinessUnit.md) | Unidade de negócio |  no  |
| [Owner](Owner.md) | Pessoa ou time dono de algo |  no  |
| [Repository](Repository.md) |  |  no  |
| [Image](Image.md) | Imagem de container |  no  |
| [Service](Service.md) | Agrupamento lógico de recursos e repositórios |  no  |
| [NetworkAddress](NetworkAddress.md) | IP ou hostname dentro de uma rede (VPC, VNet) |  no  |






## Properties

### Type and Range

| Property | Value |
| --- | --- |
| Range | [String](String.md) |
| Domain Of | [Entity](Entity.md) |










## Identifier and Mapping Information





### Schema Source


* from schema: https://example.org/security




## Mappings

| Mapping Type | Mapped Value |
| ---  | ---  |
| self | sec:cloud_provider |
| native | sec:cloud_provider |




## LinkML Source

<details>
```yaml
name: cloud_provider
from_schema: https://example.org/security
rank: 1000
domain_of:
- Entity
range: string

```
</details></div>