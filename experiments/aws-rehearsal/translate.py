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
    the subnet) with HAS_ADDRESS since the first time Cartography saw it: not temporal.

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


def iso(millis):
    if millis is None:
        return None
    seconds = millis / 1000 if millis > 10 ** 11 else millis
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def read():
    nodes, edges = {}, []
    for label, type_, key, name in TYPES:
        for row in REHEARSAL.cypher(f"MATCH (n:{label}) RETURN {key} AS id, {name} AS name, n.firstseen AS since"):
            props = {"name": row["name"], "cloud_provider": "aws", "source": SOURCE}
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
    return list(nodes.values()), edges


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

    address = next(n["id"] for n in nodes if n["type"] == "NetworkAddress")
    pattern = validate.load_pattern("T1071")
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
