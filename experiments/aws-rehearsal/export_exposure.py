"""Exports the exposure Cartography found into the raw documents of the exposure adapters, loads them with the
same adapters as the synthetic data and walks CAMINHO-ATAQUE from the internet (openspec/changes/exposure-adapters).

What it reads from the Cartography graph (version 0.144.0, labels checked in the rehearsal):
  - cloud_exposure, load balancers: (:LoadBalancerV2 {scheme: 'internet-facing'}) with its listeners
    (-[:ELBV2_LISTENER]->(:ELBV2Listener)), its security groups (-[:MEMBER_OF_EC2_SECURITY_GROUP]->) whose inbound
    rules (:IpPermissionInbound) are members of (:IpRange {id: '0.0.0.0/0'} or '::/0'), and its targets
    (-[:EXPOSE]->(:EC2Instance), from the sync ec2:load_balancer_v2:expose);
  - cloud_exposure, public IPs: (:EC2Instance) with publicipaddress, whose network interfaces are members of a
    security group with such a rule;
  - kubernetes_exposure: (:KubernetesService {type: 'LoadBalancer'}) and (:KubernetesIngress), down to the
    deployment of the pods they target (-[:TARGETS]->(:KubernetesPod)). Cartography keeps neither the ports nor the
    annotations of a Service: those documents have no port and no rule that opens them.

Cartography shows the state of now: an exposure that was closed is gone, with no date (no rule_removed_at).
cspm_exposure does not come from Cartography (a public bucket is a CSPM finding).

Run after translate.py, which writes the translated graph (:Entity) into the rehearsal Neo4j:
  .venv/bin/python experiments/aws-rehearsal/export_exposure.py      (the project's venv, from the project root)
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from context.adapt import EntityIndex, apply  # noqa: E402
from context.load import create_edges, external_nodes, write_external  # noqa: E402
from context.stores import Graph  # noqa: E402
from context.tools import traverse  # noqa: E402
from ontology import validate  # noqa: E402

HERE = Path(__file__).resolve().parent
REHEARSAL = Graph(url="http://127.0.0.1:7475", password="")
OPEN = ["0.0.0.0/0", "::/0"]
# A rule is open to the internet when its range is one of OPEN; the port range is the rule's.
OPEN_RULES = ("MATCH (sg)-[:MEMBER_OF_EC2_SECURITY_GROUP]-(p:IpPermissionInbound)-[:MEMBER_OF_IP_RULE]-(r:IpRange) "
              "WHERE r.id IN $open")


def iso(millis):
    if millis is None:
        return None
    seconds = millis / 1000 if millis > 10 ** 11 else millis
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def port(p):
    return str(p["from"]) if p["from"] == p["to"] else f"{p['from']}-{p['to']}"


def cloud_exposure():
    docs = []
    rows = REHEARSAL.cypher(
        "MATCH (a:AWSAccount)-[:RESOURCE]->(lb:LoadBalancerV2 {scheme: 'internet-facing'})"
        "-[:MEMBER_OF_EC2_SECURITY_GROUP]-(sg:EC2SecurityGroup) " + OPEN_RULES + " "
        "MATCH (lb)-[:EXPOSE]->(t:EC2Instance) "
        "RETURN a.id AS account, lb.arn AS arn, lb.name AS name, lb.type AS type, lb.firstseen AS seen, "
        "sg.id AS sg, p.fromport AS from_port, p.toport AS to_port, p.protocol AS protocol, r.id AS range, "
        "t.arn AS target ORDER BY arn, sg, from_port, target", open=OPEN)
    for r in rows:
        docs.append({"id": f"{r['arn']}|{r['sg']}|{r['from_port']}|{r['target']}", "account_id": r["account"],
                     "cloud": "aws", "security_group": {"id": r["sg"]},
                     "rule": {"from_port": port({"from": r["from_port"], "to": r["to_port"]}),
                              "to_port": r["to_port"], "protocol": r["protocol"], "range": r["range"]},
                     "load_balancer": {"arn": r["arn"], "name": r["name"], "type": r["type"], "target_arn": r["target"]},
                     "rule_added_at": iso(r["seen"]), "rule_removed_at": None})
    rows = REHEARSAL.cypher(
        "MATCH (a:AWSAccount)-[:RESOURCE]->(i:EC2Instance)-[:NETWORK_INTERFACE]-(:NetworkInterface)"
        "-[:MEMBER_OF_EC2_SECURITY_GROUP]-(sg:EC2SecurityGroup) " + OPEN_RULES + " "
        "AND i.publicipaddress IS NOT NULL "
        "RETURN DISTINCT a.id AS account, i.arn AS arn, coalesce(i.name, i.instanceid) AS name, "
        "i.publicipaddress AS ip, i.firstseen AS seen, sg.id AS sg, p.fromport AS from_port, p.toport AS to_port, "
        "p.protocol AS protocol, r.id AS range ORDER BY arn, sg, from_port", open=OPEN)
    for r in rows:
        docs.append({"id": f"{r['arn']}|{r['sg']}|{r['from_port']}", "account_id": r["account"], "cloud": "aws",
                     "security_group": {"id": r["sg"]},
                     "rule": {"from_port": port({"from": r["from_port"], "to": r["to_port"]}),
                              "to_port": r["to_port"], "protocol": r["protocol"], "range": r["range"]},
                     "instance": {"arn": r["arn"], "name": r["name"], "public_ip": r["ip"]},
                     "rule_added_at": iso(r["seen"]), "rule_removed_at": None})
    return docs


def kubernetes_exposure():
    """Services of type LoadBalancer and Ingresses, with the workload (translated graph) of the pods they target."""
    workloads = {w["id"].split("/namespaces/", 1)[1]: w for w in REHEARSAL.cypher(
        "MATCH (w:Entity:Workload)-[:LOCATED_IN]->(s:Entity:Scope) RETURN w.id AS id, s.id AS account")}
    docs = []
    rows = REHEARSAL.cypher(
        "MATCH (e) WHERE (e:KubernetesService AND e.type = 'LoadBalancer') OR e:KubernetesIngress "
        "OPTIONAL MATCH (e)-[:TARGETS]->(:KubernetesService)-[:TARGETS]->(p1:KubernetesPod) "
        "OPTIONAL MATCH (e)-[:TARGETS]->(p2:KubernetesPod) "
        "WITH e, collect(DISTINCT coalesce(p1, p2)) AS pods "
        "UNWIND pods AS p MATCH (p)-[:WORKLOAD_PARENT]->(d:KubernetesDeployment) "
        "RETURN DISTINCT CASE WHEN e:KubernetesIngress THEN 'Ingress' ELSE 'Service' END AS kind, e.name AS name, "
        "e.namespace AS namespace, e.cluster_name AS cluster, e.creation_timestamp AS created, e.rules AS rules, "
        "d.name AS deployment ORDER BY kind, name")
    for r in rows:
        workload = workloads.get(f"{r['namespace']}/deployments/{r['deployment']}")
        if not workload:
            continue
        ports = sorted({p["backend_service_port_number"] for rule in json.loads(r["rules"] or "[]")
                        for p in rule.get("paths", []) if p.get("backend_service_port_number")})
        plural = "ingresses" if r["kind"] == "Ingress" else "services"
        docs.append({"kind": r["kind"], "account_id": workload["account"], "cloud": "aws",
                     "metadata": {"name": r["name"], "namespace": r["namespace"],
                                  "creationTimestamp": iso(r["created"])},
                     "spec": {"type": "LoadBalancer" if r["kind"] == "Service" else None,
                              **({"port": ",".join(map(str, ports))} if ports else {})},
                     "workload": {"id": workload["id"]},
                     "load_balancer": {"arn": f"k8s:{r['cluster']}/namespaces/{r['namespace']}/{plural}/{r['name']}",
                                       "name": r["name"]},
                     "deleted_at": None})
    return docs


def main():
    model, adapters = validate.load_model(), validate.load_adapters()
    raw = {"cloud_exposure": cloud_exposure(), "kubernetes_exposure": kubernetes_exposure()}
    (HERE / "data").mkdir(exist_ok=True)
    index = EntityIndex.from_graph(REHEARSAL, model)
    edges, pending = [], {}
    for source, docs in raw.items():
        (HERE / "data" / f"{source}.json").write_text(json.dumps(docs, indent=1), encoding="utf-8")
        _, new_edges, new_pending = apply(adapters[source], docs, index, model.version)
        edges += new_edges
        pending.update(new_pending)
        print(f"{source}: {len(docs)} documents, {len(new_edges)} edges")
    REHEARSAL.cypher("MATCH (:Entity)-[r]->(:Entity) WHERE r.source IN $sources DELETE r", sources=list(raw))
    write_external(REHEARSAL, model, external_nodes(index, edges))
    create_edges(REHEARSAL, edges)
    print("pending:", json.dumps(pending, indent=1))

    exposures = REHEARSAL.cypher(
        "MATCH (:Entity:Internet)-[x:EXPOSES]->(e:Entity) OPTIONAL MATCH (e)-[:ROUTES_TO]->(c:Entity) "
        "RETURN e.type AS type, e.name AS name, x.port AS port, x.opened_by AS opened_by, x.source AS source, "
        "collect(c.name) AS routes_to ORDER BY source, name")
    print("\nexposures:")
    for e in exposures:
        print(f"  {e['source']:<20} {e['type']:<15} {e['name']:<22} port {e['port']}  "
              f"opened by {e['opened_by']}  -> {e['routes_to']}")
    pattern = validate.load_pattern("CAMINHO-ATAQUE")
    at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    result = traverse(REHEARSAL, pattern, ["internet"], at)
    print("\nCAMINHO-ATAQUE from the internet:")
    for hop in pattern["hops"]:
        reached = sorted({r["node"].get("name") or r["node"]["id"] for r in result.get(hop["id"], [])})
        print(f"  {hop['id']:<22} {hop['relationship']:<16} {len(reached)}  {reached}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
