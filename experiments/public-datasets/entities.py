"""The graph of the experiment, from the log itself: the datasets bring no inventory.

The buckets of the object calls and the identities of successful calls (object or management) become nodes, marked with the dataset they came from. The account
of each bucket (cloud.account.id) becomes a Scope, with a LOCATED_IN edge, because the load places every resource in a
scope. That is the only edge, and it is structure: no edge comes from an event, which stays in the DataAccess facts
(openspec/specs/public-datasets, openspec/specs/storage-split).
"""
from cogl.normalizations import assumed_role_arn


def identity_node(arn):
    """(id, type, name) of an identity ARN, or None for the kinds the slice does not model (root, federated)."""
    arn = assumed_role_arn(arn or "")
    if not arn or ":iam::" not in arn:
        return None
    resource = arn.split(":", 5)[5]
    kind, _, name = resource.partition("/")
    name = name.rsplit("/", 1)[-1]
    if kind == "user":
        return arn, "HumanIdentity", name
    if kind == "role":
        return arn, "WorkloadIdentity", name
    return None


def scope_id(account):
    return f"aws-account:{account}"


class GraphBuilder:
    """The graph built one document at a time, so that a large dataset is never in memory whole."""

    def __init__(self):
        self.nodes, self.located, self.skipped = {}, {}, set()

    def add(self, doc, data=True):
        """data: the document is an object call, whose bucket becomes a node."""
        if doc["event"]["outcome"] != "success":
            return
        dataset = doc["public_dataset"]
        account = doc["cloud"]["account"]["id"] or "unknown"
        # Only the bucket of an object call becomes a node; the target of a management call is looked up in the
        # graph by the adapter and, when unknown, goes to the pending items.
        bucket = doc["aws"]["cloudtrail"].get("resources", {}).get("arn") if data else None
        if bucket:
            self.nodes.setdefault(bucket, {"id": bucket, "type": "Bucket",
                                           "props": {"name": bucket.rsplit(":", 1)[-1], "cloud_provider": "aws",
                                                     "public_dataset": dataset}})
            self.nodes.setdefault(scope_id(account), {
                "id": scope_id(account), "type": "Scope",
                "props": {"name": account, "level": "scope", "cloud_provider": "aws", "public_dataset": dataset}})
            first = self.located.get(bucket)
            if first is None or (doc["@timestamp"] or "") < first["props"]["since"]:
                self.located[bucket] = {"from": bucket, "relationship": "LOCATED_IN", "to": scope_id(account),
                                        "props": {"since": doc["@timestamp"] or "", "until": None, "source": dataset}}
        arn = doc["aws"]["cloudtrail"]["user_identity"]["arn"]
        identity = identity_node(arn)
        if identity is None:
            self.skipped.add(arn)
            return
        id_, type_, name = identity
        self.nodes.setdefault(id_, {"id": id_, "type": type_,
                                    "props": {"name": name, "cloud_provider": "aws", "public_dataset": dataset}})

    def result(self):
        return ({"nodes": sorted(self.nodes.values(), key=lambda n: n["id"]),
                 "edges": sorted(self.located.values(), key=lambda e: e["from"])}, sorted(self.skipped))


def graph_of(docs, data=True):
    """{"nodes", "edges"} with the buckets (of the object calls, when data), their accounts and the identities of
    the successful documents, and the identity ARNs the slice does not model."""
    builder = GraphBuilder()
    for doc in docs:
        builder.add(doc, data)
    return builder.result()
