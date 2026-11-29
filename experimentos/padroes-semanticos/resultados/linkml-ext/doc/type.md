---
search:
  boost: 5.0
---

# Slot: type 

<div data-search-exclude markdown="1">



URI: [sec:type](https://example.org/security#type)
<!-- no inheritance hierarchy -->





## Applicable Classes

| Name | Description | Modifies Slot |
| --- | --- | --- |
| [Entity](Entity.md) | Anything stored as a node of the graph |  no  |
| [Relationship](Relationship.md) | A link between two entities |  no  |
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
| [GraphRelationship](GraphRelationship.md) | Stored as an edge in Neo4j |  no  |
| [FactRelationship](FactRelationship.md) | Stored as the target ID inside the Elasticsearch document |  no  |
| [AuthenticatesAs](AuthenticatesAs.md) | A credencial pertence a esta identidade |  no  |
| [CanAssume](CanAssume.md) | Assunção de role, impersonation, delegação |  no  |
| [Accesses](Accesses.md) | Permissão efetiva |  no  |
| [LocatedIn](LocatedIn.md) |  |  no  |
| [ChildOf](ChildOf.md) |  |  no  |
| [BelongsTo](BelongsTo.md) |  |  no  |
| [OwnedBy](OwnedBy.md) |  |  no  |
| [RunsImage](RunsImage.md) |  |  no  |
| [RunsOn](RunsOn.md) |  |  no  |
| [UsesIdentity](UsesIdentity.md) | Identidade com que a computação age (instance profile, service account do wor... |  no  |
| [BuiltFrom](BuiltFrom.md) | Vem das labels OCI de origem gravadas pelo pipeline |  no  |
| [PartOf](PartOf.md) |  |  no  |
| [HasAddress](HasAddress.md) | Sempre com desde e ate |  no  |
| [Affects](Affects.md) |  |  no  |
| [Involves](Involves.md) |  |  no  |
| [RefersTo](RefersTo.md) |  |  no  |






## Properties

### Type and Range

| Property | Value |
| --- | --- |
| Range | [String](String.md) |
| Domain Of | [Entity](Entity.md), [Relationship](Relationship.md) |
### Slot Characteristics

| Property | Value |
| --- | --- |
| Designates Type | Yes |












## Identifier and Mapping Information





### Schema Source


* from schema: https://example.org/security




## Mappings

| Mapping Type | Mapped Value |
| ---  | ---  |
| self | sec:type |
| native | sec:type |




## LinkML Source

<details>
```yaml
name: type
from_schema: https://example.org/security
rank: 1000
designates_type: true
domain_of:
- Entity
- Relationship
range: string

```
</details></div>