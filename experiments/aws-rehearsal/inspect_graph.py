"""Reads the graph Cartography wrote and answers the "Conferir" points of ontology/cartography-mapping.md.

Usage (rehearsal Neo4j on 127.0.0.1:7688, no password):
  .venv/bin/python inspect_graph.py > data/inspection.json
"""
import json

from neo4j import GraphDatabase

QUERIES = {
    "labels": "MATCH (n) UNWIND labels(n) AS l RETURN l AS label, count(*) AS n ORDER BY label",
    "relationship_types": "MATCH ()-[r]->() RETURN type(r) AS type, count(*) AS n ORDER BY type",
    "user_and_role_properties":
        "MATCH (n) WHERE n:AWSUser OR n:AWSRole RETURN labels(n) AS labels, keys(n) AS keys, n.arn AS arn, n.id AS id",
    "principal_label_on_users_and_roles":
        "MATCH (n) WHERE n:AWSUser OR n:AWSRole RETURN n.arn AS arn, 'AWSPrincipal' IN labels(n) AS principal",
    "bucket_properties": "MATCH (b:AWSS3Bucket) RETURN keys(b) AS keys, b.id AS id, b.name AS name, b.arn AS arn",
    "ec2_instance": "MATCH (i:AWSEC2Instance) RETURN i.id AS id, i.instanceid AS instanceid, i.arn AS arn, "
                    "i.privateipaddress AS private_ip, i.publicipaddress AS public_ip, keys(i) AS keys",
    "ec2_private_ip_nodes": "MATCH (i:AWSEC2Instance)-[r]-(p:AWSEC2PrivateIp) RETURN type(r) AS rel, "
                            "startNode(r) = i AS from_instance, keys(p) AS keys, p.private_ip_address AS ip",
    "ec2_network_interface": "MATCH (i:AWSEC2Instance)-[r]-(n:AWSNetworkInterface) RETURN type(r) AS rel, "
                             "startNode(r) = i AS from_instance, n.private_ip_address AS ip, keys(n) AS keys",
    "account_resource_edges": "MATCH (a:AWSAccount)-[r:RESOURCE]->(x) RETURN labels(x) AS target, count(*) AS n "
                              "ORDER BY n DESC",
    "resource_edges_into_account": "MATCH (x)-[r:RESOURCE]->(a:AWSAccount) RETURN count(*) AS n",
    "organization_hierarchy": "MATCH p=(a:AWSAccount)-[:PARENT*1..4]->(x) RETURN [n IN nodes(p) | labels(n)[0]] AS path",
    "access_key": "MATCH (k:AWSAccountAccessKey)-[r]-(u:AWSUser) RETURN type(r) AS rel, startNode(r) = k AS from_key, "
                  "keys(k) AS keys, k.accesskeyid AS accesskeyid",
    "assume_role": "MATCH (a)-[r:STS_ASSUMEROLE_ALLOW]->(b:AWSRole) RETURN labels(a) AS from_labels, "
                   "coalesce(a.arn, a.id) AS source, b.arn AS role",
    "permission_edges": "MATCH (p:AWSPrincipal)-[r]->(x) WHERE type(r) STARTS WITH 'CAN_' RETURN p.arn AS principal, "
                        "type(r) AS rel, labels(x) AS target_labels, coalesce(x.arn, x.id, x.name) AS target",
    "instance_to_role": "MATCH p=(i:AWSEC2Instance)-[*1..2]-(r:AWSRole) RETURN [x IN relationships(p) | type(x)] AS rels, "
                        "[n IN nodes(p) | labels(n)[0]] AS nodes",
    "lambda": "MATCH (l:AWSLambda) OPTIONAL MATCH (l)-[r]-(role:AWSRole) RETURN l.id AS id, l.arn AS arn, "
              "type(r) AS role_rel, role.arn AS role",
    "rds": "MATCH (d:AWSRDSInstance) RETURN d.id AS id, d.arn AS arn, d.storage_encrypted AS encrypted, keys(d) AS keys",
    "eks": "MATCH (c:AWSEKSCluster) RETURN c.id AS id, c.arn AS arn, keys(c) AS keys",
    "ecr_image": "MATCH (r:AWSECRRepository)-[x]-(ri:AWSECRRepositoryImage)-[y]-(i:AWSECRImage) RETURN r.uri AS repo, "
                 "type(x) AS repo_rel, type(y) AS image_rel, i.digest AS digest, keys(i) AS image_keys",
}


def main():
    driver = GraphDatabase.driver("bolt://127.0.0.1:7688", auth=None, notifications_min_severity="OFF")
    out = {}
    with driver.session() as session:
        for name, query in QUERIES.items():
            out[name] = [r.data() for r in session.run(query)]
    driver.close()
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
