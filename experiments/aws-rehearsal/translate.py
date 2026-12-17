"""Translates the graph Cartography wrote into the ontology and walks the T1078.004 pattern on it.

Follows ontology/cartography-mapping.md, with what the rehearsal found (see RELATORIO.md):
  - Cartography's RESOURCE is generic containment (organization > root > OU > account >
    resource): only RESOURCE edges out of an AWSAccount become LOCATED_IN;
  - the hierarchy comes from PARENT (child -> parent), which becomes CHILD_OF;
  - (:AWSEC2Instance|:AWSLambda)-[:ASSUMES]->(:AWSRole) is the identity a compute acts as:
    it becomes USES_IDENTITY, a relationship the mapping still listed as missing;
  - the CAN_* names do not fit the ontology's AccessLevel (read, write, admin): LEVELS_OF
    converts them and the original name goes to the edge's `rule`;
  - the instance's current private IP becomes a NetworkAddress (network = VPC id, through
    the subnet) with HAS_ADDRESS since the first time Cartography saw it: not temporal;
  - Kubernetes (when the kubernetes module ran): each KubernetesDeployment becomes a Workload
    whose key is "<EKS cluster ARN>/namespaces/<ns>/deployments/<name>" (Cartography's id is
    the Kubernetes UID); RUNS_ON the cluster; USES_IDENTITY through the service account's IRSA
    role, (:KubernetesServiceAccount)-[:ASSUMES_ROLE]->(:AWSRole); RUNS_IMAGE the container's
    digest (status_image_id); LOCATED_IN the account of the EKS cluster;
  - Cartography stores no pod IP at all. HAS_ADDRESS for pods comes from data/pods.json, a
    snapshot of the Kubernetes API (kubectl get pods -A -o json) standing in for the source
    that would bring pod IPs in production (SecOps or flow logs), with since and until.

Rehearsal-only shortcut: a kind cluster has no ARN, so it is matched to the simulated EKS
cluster by name ("kind-eks-pagamentos" -> "eks-pagamentos"). On EKS, Cartography's
--managed-kubernetes eks links them (external_id holds the ARN).

Then it
  1. checks the translated graph with the graph verifier of cogl (the same checks as `cogl verify`);
  2. writes it as :Entity nodes into the rehearsal Neo4j, next to Cartography's own nodes;
  3. walks T1078.004 from the access key with the project's investigation tools.

Run with the project's venv (it uses cogl and context), from the project root:
  .venv/bin/python experiments/aws-rehearsal/translate.py
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from cogl.verify import report, summary, verify  # noqa: E402
from context.stores import Graph  # noqa: E402
from context.tools import traverse  # noqa: E402
from ontology import validate  # noqa: E402

HERE = Path(__file__).resolve().parent
REHEARSAL = Graph(url="http://127.0.0.1:7475", password="")
SOURCE = "cartography"

# (Cartography label, ontology type, key expression, name expression)
TYPES = [
    ("AWSAccountAccessKey", "Credential", "n.accesskeyid", "n.accesskeyid"),
    ("AWSUser", "HumanIdentity", "n.arn", "n.name"),
    ("AWSRole", "WorkloadIdentity", "n.arn", "n.name"),
    ("AWSAccount", "Scope", "n.id", "n.name"),
    ("AWSOrganizationalUnit", "Scope", "n.id", "n.name"),
    ("AWSOrganizationRoot", "Scope", "n.id", "coalesce(n.name, n.id)"),
    ("AWSOrganization", "Scope", "n.id", "n.id"),
    ("AWSS3Bucket", "Bucket", "n.arn", "n.name"),
    ("AWSRDSInstance", "Database", "n.arn", "n.db_instance_identifier"),
    ("AWSEC2Instance", "VirtualMachine", "n.arn", "coalesce(n.name, n.instanceid)"),
    ("AWSLambda", "Function", "n.arn", "n.name"),
    ("AWSEKSCluster", "Cluster", "n.arn", "n.name"),
    ("AWSECRImage", "Image", "n.digest", "n.digest"),
]
# Cartography permission relationship -> AccessLevel of the ontology (the ontology has no "query").
LEVELS_OF = {"CAN_READ": "read", "CAN_QUERY": "read", "GET_SECRET": "read", "CAN_WRITE": "write",
             "CAN_ADMINISTER": "admin", "CAN_PASS_ROLE": "admin", "CAN_EXECUTE_COMMAND": "admin",
             "CAN_START_SESSION": "admin", "CAN_EXEC": "admin"}
LEVELS = {"AWSAccount": "scope", "AWSOrganizationalUnit": "group", "AWSOrganizationRoot": "group",
          "AWSOrganization": "organization"}

# (ontology relationship, Cypher returning a, b, since[, level])
RELATIONSHIPS = [
    ("AUTHENTICATES_AS", "MATCH (a:AWSAccountAccessKey)-[r:OWNED_BY]->(b:AWSUser) RETURN a.accesskeyid AS a, b.arn AS b, r.firstseen AS since"),
    ("CAN_ASSUME", "MATCH (a:AWSPrincipal)-[r:STS_ASSUMEROLE_ALLOW]->(b:AWSRole) WHERE a:AWSUser OR a:AWSRole "
                   "RETURN a.arn AS a, b.arn AS b, r.firstseen AS since"),
    ("USES_IDENTITY", "MATCH (a)-[r:ASSUMES]->(b:AWSRole) WHERE a:AWSEC2Instance OR a:AWSLambda "
                      "RETURN a.arn AS a, b.arn AS b, r.firstseen AS since"),
    ("ACCESSES", "MATCH (a:AWSPrincipal)-[r]->(b) WHERE type(r) STARTS WITH 'CAN_' AND (a:AWSUser OR a:AWSRole) "
                 "AND b.arn IS NOT NULL RETURN a.arn AS a, b.arn AS b, r.firstseen AS since, type(r) AS level"),
    ("LOCATED_IN", "MATCH (s:AWSAccount)-[r:RESOURCE]->(b) WHERE b:AWSS3Bucket OR b:AWSRDSInstance OR b:AWSEC2Instance "
                   "OR b:AWSLambda OR b:AWSEKSCluster OR b:AWSUser OR b:AWSRole "
                   "RETURN b.arn AS a, s.id AS b, r.firstseen AS since"),
    ("CHILD_OF", "MATCH (a)-[r:PARENT]->(b) WHERE (a:AWSAccount OR a:AWSOrganizationalUnit OR a:AWSOrganizationRoot) "
                 "AND (b:AWSOrganizationalUnit OR b:AWSOrganizationRoot OR b:AWSOrganization) "
                 "RETURN a.id AS a, b.id AS b, r.firstseen AS since"),
]


RESOURCE_TYPES = {"Bucket", "Database", "VirtualMachine", "Function", "Cluster"}


def model_resource(type_):
    """region is an attribute of the resources only."""
    return type_ in RESOURCE_TYPES


def iso(millis):
    if millis is None:
        return None
    seconds = millis / 1000 if millis > 10 ** 11 else millis
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def read():
    nodes, edges = {}, []
    for label, type_, key, name in TYPES:
        for row in REHEARSAL.cypher(f"MATCH (n:{label}) RETURN {key} AS id, {name} AS name, n.firstseen AS since, "
                                    "n.region AS region"):
            props = {"name": row["name"], "cloud_provider": "aws", "source": SOURCE}
            if row["region"] and model_resource(type_):
                props["region"] = row["region"]  # the region Cartography keeps (openspec/changes/resource-config)
            if type_ == "Scope":
                props["level"] = LEVELS[label]
            if type_ == "Credential":
                props["credential_type"] = "access_key"
            if type_ == "Image":
                props["digest"] = row["id"]
            nodes[row["id"]] = {"id": row["id"], "type": type_, "props": props}
    for rel, query in RELATIONSHIPS:
        for row in REHEARSAL.cypher(query):
            props = {"source": SOURCE, "since": iso(row["since"]) or "1970-01-01T00:00:00Z"}
            if row.get("level"):
                props["level"] = LEVELS_OF.get(row["level"], "admin")
                props["rule"] = f"cartography:{row['level']}"
            edges.append({"from": row["a"], "relationship": rel, "to": row["b"], "props": props})
    for row in REHEARSAL.cypher("MATCH (i:AWSEC2Instance)-[:PART_OF_SUBNET]->(s:AWSEC2Subnet) "
                                "WHERE i.privateipaddress IS NOT NULL RETURN i.arn AS instance, "
                                "i.privateipaddress AS ip, coalesce(s.vpc_id, s.vpcid) AS vpc, i.firstseen AS since"):
        address = f"{row['vpc']}/{row['ip']}"
        nodes[address] = {"id": address, "type": "NetworkAddress",
                          "props": {"name": row["ip"], "value": row["ip"], "network": row["vpc"], "source": SOURCE}}
        edges.append({"from": row["instance"], "relationship": "HAS_ADDRESS", "to": address,
                      "props": {"source": SOURCE, "since": iso(row["since"])}})
    kubernetes(nodes, edges)
    return list(nodes.values()), edges


SYSTEM_NAMESPACES = ("kube-system", "kube-public", "kube-node-lease", "local-path-storage")


def kubernetes(nodes, edges):
    clusters = REHEARSAL.cypher(
        "MATCH (k:KubernetesCluster) OPTIONAL MATCH (e:AWSEKSCluster) WHERE e.arn = k.external_id "
        "OR 'kind-' + e.name = k.name OPTIONAL MATCH (a:AWSAccount)-[:RESOURCE]->(e) "
        "RETURN k.id AS k8s, k.name AS name, e.arn AS arn, a.id AS account, k.firstseen AS since")
    for c in clusters:
        if not c["arn"]:
            continue
        workloads = {}
        rows = REHEARSAL.cypher(
            "MATCH (k:KubernetesCluster {id: $k8s})-[:RESOURCE]->(d:KubernetesDeployment) "
            "WHERE NOT d.namespace IN $system RETURN d.name AS name, d.namespace AS ns, d.firstseen AS since",
            k8s=c["k8s"], system=list(SYSTEM_NAMESPACES))
        for d in rows:
            wid = f"{c['arn']}/namespaces/{d['ns']}/deployments/{d['name']}"
            workloads[(d["ns"], d["name"])] = wid
            nodes[wid] = {"id": wid, "type": "Workload", "props": {"name": d["name"], "cloud_provider": "aws",
                                                                   "source": SOURCE}}
            since = iso(d["since"])
            edges.append({"from": wid, "relationship": "RUNS_ON", "to": c["arn"], "props": {"source": SOURCE, "since": since}})
            if c["account"]:
                edges.append({"from": wid, "relationship": "LOCATED_IN", "to": c["account"],
                              "props": {"source": SOURCE, "since": since}})
        for row in REHEARSAL.cypher(
                "MATCH (d:KubernetesDeployment)<-[:WORKLOAD_PARENT]-(p:KubernetesPod)-[:USES_SERVICE_ACCOUNT]->"
                "(:KubernetesServiceAccount)-[r:ASSUMES_ROLE]->(role:AWSRole) WHERE d.cluster_name = $name "
                "RETURN DISTINCT d.namespace AS ns, d.name AS name, role.arn AS role, r.firstseen AS since",
                name=c["name"]):
            if (row["ns"], row["name"]) in workloads:
                edges.append({"from": workloads[(row["ns"], row["name"])], "relationship": "USES_IDENTITY",
                              "to": row["role"], "props": {"source": SOURCE, "since": iso(row["since"])}})
        for row in REHEARSAL.cypher(
                "MATCH (d:KubernetesDeployment)<-[:WORKLOAD_PARENT]-(p:KubernetesPod)-[:CONTAINS]->(x:KubernetesContainer) "
                "WHERE d.cluster_name = $name AND x.status_image_id IS NOT NULL "
                "RETURN DISTINCT d.namespace AS ns, d.name AS name, x.status_image_id AS digest, x.image AS image, "
                "x.firstseen AS since", name=c["name"]):
            if (row["ns"], row["name"]) not in workloads:
                continue
            digest = row["digest"].split("@")[-1]
            nodes.setdefault(digest, {"id": digest, "type": "Image", "props": {
                "name": row["image"].rsplit(":", 1)[0], "digest": digest, "tag": row["image"].rsplit(":", 1)[-1],
                "source": SOURCE}})
            edges.append({"from": workloads[(row["ns"], row["name"])], "relationship": "RUNS_IMAGE", "to": digest,
                          "props": {"source": SOURCE, "since": iso(row["since"])}})
        snapshot = HERE / "data" / "pods.json"
        if snapshot.exists():
            pod_addresses(json.loads(snapshot.read_text(encoding="utf-8")), c["name"], workloads, nodes, edges)


def pod_addresses(pods, cluster, workloads, nodes, edges):
    """HAS_ADDRESS from a Kubernetes API snapshot: deployment of each pod by its ReplicaSet (name-hash)."""
    network = f"{cluster}-pods"
    for p in pods["items"]:
        meta, status = p["metadata"], p["status"]
        owners = [o["name"] for o in meta.get("ownerReferences", []) if o["kind"] == "ReplicaSet"]
        if not status.get("podIP") or not owners:
            continue
        deployment = owners[0].rsplit("-", 1)[0]
        wid = workloads.get((meta["namespace"], deployment))
        if not wid:
            continue
        address = f"{network}/{status['podIP']}"
        nodes[address] = {"id": address, "type": "NetworkAddress",
                          "props": {"name": status["podIP"], "value": status["podIP"], "network": network,
                                    "source": "kubernetes_api"}}
        props = {"source": "kubernetes_api", "since": meta["creationTimestamp"], "pod": meta["name"]}
        if meta.get("deletionTimestamp"):
            props["until"] = meta["deletionTimestamp"]
        edges.append({"from": wid, "relationship": "HAS_ADDRESS", "to": address, "props": props})


def write(model, nodes, edges):
    """:Entity nodes (labels: the type and its ancestors) and their edges, as the project loads them."""
    REHEARSAL.cypher("MATCH (n:Entity) DETACH DELETE n")
    for n in nodes:
        labels = ":".join(f"`{t}`" for t in ["Entity", *model.ancestors(n["type"])])
        REHEARSAL.cypher(f"CREATE (x:{labels}) SET x = $props, x.id = $id, x.type = $type",
                         props=n["props"], id=n["id"], type=n["type"])
    for e in edges:
        REHEARSAL.cypher(f"MATCH (a:Entity {{id: $a}}), (b:Entity {{id: $b}}) CREATE (a)-[r:`{e['relationship']}`]->(b) "
                         "SET r = $props", a=e["from"], b=e["to"], props=e["props"])


def main():
    model = validate.load_model()
    nodes, edges = read()
    (HERE / "data").mkdir(exist_ok=True)
    (HERE / "data" / "translated_graph.json").write_text(json.dumps({"nodes": nodes, "edges": edges}, indent=1),
                                                       encoding="utf-8")
    by_type, by_rel = {}, {}
    for n in nodes:
        by_type[n["type"]] = by_type.get(n["type"], 0) + 1
    for e in edges:
        by_rel[e["relationship"]] = by_rel.get(e["relationship"], 0) + 1
    print("nodes:", json.dumps(by_type, sort_keys=True))
    print("edges:", json.dumps(by_rel, sort_keys=True))

    defects = verify(model, nodes, edges)
    print("\ncogl verify:", json.dumps(summary(defects)))
    print(report(defects))

    write(model, nodes, edges)
    key = next(n["id"] for n in nodes if n["type"] == "Credential")
    pattern = validate.load_pattern("T1078.004")
    at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    result = traverse(REHEARSAL, pattern, [key], at)
    print(f"\nT1078.004 from the access key {key}:")
    for hop in pattern["hops"]:
        rows = result.get(hop["id"], [])
        reached = sorted({f"{r['node']['id']}" + (f" ({r['edge'].get('level')})" if r["edge"].get("level") else "")
                          for r in rows})
        print(f"  {hop['id']:<22} {hop['relationship']:<16} {len(reached)}  {reached}")

    pattern = validate.load_pattern("T1071")
    starts = [n["id"] for n in nodes if n["type"] == "NetworkAddress" and n["props"]["source"] == SOURCE][:1]
    starts += sorted(e["to"] for e in edges if e["relationship"] == "HAS_ADDRESS"
                     and "/deployments/api-checkout" in e["from"])[:1]
    for address in starts:
        result = traverse(REHEARSAL, pattern, [address], at)
        print(f"\nT1071 from the address {address}:")
        for hop in pattern["hops"]:
            rows = result.get(hop["id"], [])
            reached = sorted({f"{r['node']['id']}" + (f" ({r['edge'].get('level')})" if r["edge"].get("level") else "")
                              for r in rows})
            print(f"  {hop['id']:<22} {hop['relationship']:<16} {len(reached)}  {reached}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
