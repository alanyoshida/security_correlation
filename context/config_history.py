"""Derives sources from the configuration history of the resources (openspec/changes/resource-config).

The configuration history (AWS Config configuration items, source aws_config_items) keeps the whole state of a
resource at each change. What a COGL adapter cannot do is compare two items, so this collector does it and
writes three derived sources, each loaded by its adapter as any other source:

  aws_config        one document per changed setting of a resource, with the value before and after;
  config_inventory  snapshots and backups, with their creation and deletion;
  cloud_exposure    the periods in which a security group rule open to the internet reached a load
                    balancer or an instance with a public IP, in the format of the cloud_exposure adapter.

The synthetic generator calls derive() and writes the derived sources with the other raw sources. For data from
outside, run it over the raw index and reprocess the derived sources:

  python -m context.config_history
"""
import argparse
import json
import sys

RAW_SOURCE = "aws_config_items"  # in context.load.COLLECTOR_ONLY_SOURCES
DERIVED = ("aws_config", "config_inventory", "cloud_exposure")
OPEN_RANGES = ("0.0.0.0/0", "::/0")

LOAD_BALANCER = "AWS::ElasticLoadBalancingV2::LoadBalancer"
INSTANCE = "AWS::EC2::Instance"
SECURITY_GROUP = "AWS::EC2::SecurityGroup"
SNAPSHOT = "AWS::RDS::DBSnapshot"
BACKUP = "AWS::Backup::RecoveryPoint"

# The settings that become ConfigChange facts: the project's name of the setting -> where it is in the item.
# A resource type that is not here only gets its creation and deletion (setting "status").
SETTINGS = {
    "AWS::S3::Bucket": {
        "logging": "supplementaryConfiguration.BucketLoggingConfiguration.destinationBucketName",
        "lifecycle_rules": "supplementaryConfiguration.BucketLifecycleConfiguration.rules",
        "public_access": "supplementaryConfiguration.PublicAccessBlockConfiguration",
    },
    SECURITY_GROUP: {"ingress_rules": "configuration.ipPermissions"},
    LOAD_BALANCER: {"security_groups": "configuration.securityGroups", "scheme": "configuration.scheme"},
    INSTANCE: {"security_groups": "configuration.securityGroups", "public_ip": "configuration.publicIpAddress"},
    "AWS::RDS::DBInstance": {"public_access": "configuration.publiclyAccessible",
                             "backup_retention": "configuration.backupRetentionPeriod"},
    SNAPSHOT: {"shared_with": "supplementaryConfiguration.restoreAccounts"},
    BACKUP: {"backup_status": "configuration.status"},
}
DELETED = "ResourceDeleted"


def get(item, path):
    value = item
    for part in path.split("."):
        if not isinstance(value, dict):
            return None
        value = value.get(part)
    return value


def text(value):
    """A setting as text: strings as they are, the rest as sorted JSON; nothing is the empty text."""
    if value in (None, "", [], {}):
        return ""
    return value if isinstance(value, str) else json.dumps(value, sort_keys=True, ensure_ascii=False)


def when(item):
    return item["configurationItemCaptureTime"]


def by_resource(items):
    """{ARN: [items in time order]}."""
    out = {}
    for item in sorted(items, key=lambda i: (when(i), i["ARN"])):
        out.setdefault(item["ARN"], []).append(item)
    return out


def groups_of(item):
    """Security groups of a load balancer or an instance; none once it is deleted."""
    if item["configurationItemStatus"] == DELETED:
        return set()
    groups = get(item, "configuration.securityGroups") or []
    return {g["groupId"] if isinstance(g, dict) else g for g in groups}


def copied(item):
    """The resource a snapshot or a backup copies."""
    if item["resourceType"] == BACKUP:
        return get(item, "configuration.resourceArn")
    return get(item, "configuration.dBInstanceArn")


def base(item):
    return {"cloud": {"provider": "aws", "account": {"id": item["awsAccountId"]}, "region": item.get("awsRegion")},
            **({"synthetic": True} if item.get("synthetic") else {})}


def attached_at(history, group, at):
    """ARNs of the resources that used the security group at the instant (their last item up to it)."""
    out = []
    for arn, items in history.items():
        if items[0]["resourceType"] not in (LOAD_BALANCER, INSTANCE):
            continue
        last = [i for i in items if when(i) <= at]
        if last and group in groups_of(last[-1]):
            out.append(arn)
    return sorted(out)


def changes(items):
    """aws_config: one document per setting that changed from the previous item of the same resource."""
    history, docs = by_resource(items), []
    for arn, items_ in history.items():
        previous = None
        for item in items_:
            type_ = item["resourceType"]
            if item["configurationItemStatus"] == DELETED:
                found = [("status", previous["configurationItemStatus"] if previous else "", DELETED)]
            else:
                # The first item says the resource exists (its creation, or the start of the retained history).
                found = [] if previous else [("status", "", item["configurationItemStatus"])]
                for setting, path in SETTINGS.get(type_, {}).items():
                    before = text(get(previous, path)) if previous else ""
                    after = text(get(item, path))
                    if before != after:
                        found.append((setting, before, after))
            if type_ == SECURITY_GROUP:
                targets = attached_at(history, item["resourceId"], when(item)) or [""]
            elif type_ in (SNAPSHOT, BACKUP):
                targets = [copied(item) or (copied(previous) if previous else "") or ""]
            else:
                targets = [arn]
            for setting, before, after in found:
                for target in targets:
                    docs.append({
                        "change_id": f"{arn}@{when(item)}#{setting}" + (f">{target}" if target != arn else ""),
                        "@timestamp": when(item), **base(item),
                        "resource": {"arn": arn, "id": item["resourceId"], "type": type_,
                                     "name": item.get("resourceName") or item["resourceId"]},
                        "target": {"arn": target},
                        "config": {"status": item["configurationItemStatus"]},
                        "change": {"setting": setting, "before": before, "after": after}})
            previous = item
    return docs


def tags(item):
    return item.get("tags") or {}


def inventory(items, account_names):
    """config_inventory: each snapshot and backup with its creation and deletion."""
    docs = []
    for arn, items_ in by_resource(items).items():
        kind = {SNAPSHOT: "snapshot", BACKUP: "backup"}.get(items_[0]["resourceType"])
        if not kind:
            continue
        first, last = items_[0], items_[-1]
        alive = [i for i in items_ if i["configurationItemStatus"] != DELETED] or [first]
        account = first["awsAccountId"]
        docs.append({"id": arn, **base(first), "account_id": account, "account_name": account_names.get(account),
                     "environment": tags(alive[-1]).get("Environment"),
                     kind: {"arn": arn, "name": first.get("resourceName") or first["resourceId"]},
                     "source_arn": copied(alive[-1]),
                     "created_at": when(first),
                     "deleted_at": when(last) if last["configurationItemStatus"] == DELETED else None})
    return docs


def open_rules(item):
    """{(protocol, from, to, range)} of the ingress rules open to the internet; none once it is deleted."""
    if item["configurationItemStatus"] == DELETED:
        return set()
    out = set()
    for p in get(item, "configuration.ipPermissions") or []:
        ranges = [r.get("cidrIp") for r in p.get("ipv4Ranges") or []] + \
                 [r.get("cidrIpv6") for r in p.get("ipv6Ranges") or []]
        for cidr in ranges:
            if cidr in OPEN_RANGES:
                out.add((p.get("ipProtocol"), p.get("fromPort"), p.get("toPort"), cidr))
    return out


def reachable(item):
    """The resource item can be reached from the internet: an internet-facing load balancer or an instance with
    a public IP, not deleted."""
    if item["configurationItemStatus"] == DELETED:
        return False
    if item["resourceType"] == LOAD_BALANCER:
        return get(item, "configuration.scheme") == "internet-facing"
    return bool(get(item, "configuration.publicIpAddress"))


def exposure_doc(group, rule, item, since, until, account_names):
    protocol, from_port, to_port, cidr = rule
    account = item["awsAccountId"]
    doc = {"id": f"{group}|{protocol}|{from_port}-{to_port}|{cidr}|{item['ARN']}|{since}",
           "account_id": account, "account_name": account_names.get(account), "cloud": "aws",
           "environment": tags(item).get("Environment"),
           "security_group": {"id": group},
           "rule": {"from_port": from_port, "to_port": to_port, "protocol": protocol, "range": cidr},
           "rule_added_at": since, "rule_removed_at": until,
           **({"synthetic": True} if item.get("synthetic") else {})}
    if item["resourceType"] == LOAD_BALANCER:
        targets = [r["resourceId"] for r in item.get("relationships") or [] if r.get("relationshipName") == "Routes to"]
        return [{**doc, "id": f"{doc['id']}|{t}",
                 "load_balancer": {"arn": item["ARN"], "name": get(item, "configuration.loadBalancerName"),
                                   "type": get(item, "configuration.type"), "target_arn": t}}
                for t in targets or [None]]
    return [{**doc, "instance": {"arn": item["ARN"], "name": tags(item).get("Name") or item["resourceId"],
                                 "public_ip": get(item, "configuration.publicIpAddress")}}]


def exposure(items, account_names):
    """cloud_exposure: the periods in which an open rule of a security group reached a resource of the group.

    A period starts at the first item (of the group or of the resource) with the rule open, the resource in the
    group and reachable from the internet, and ends at the first later item where one of them stops holding.
    The resource as it was at the start of the period gives the names; a period still open has no end."""
    history = by_resource(items)
    groups = {items_[0]["resourceId"]: items_ for items_ in history.values()
              if items_[0]["resourceType"] == SECURITY_GROUP}
    members = {arn: items_ for arn, items_ in history.items() if items_[0]["resourceType"] in (LOAD_BALANCER, INSTANCE)}
    docs = []
    for group, group_items in sorted(groups.items()):
        events = sorted({when(i) for i in group_items} | {when(i) for items_ in members.values() for i in items_})
        active = {}  # (rule, resource) -> (since, resource item at the start)
        for at in events:
            current = [i for i in group_items if when(i) <= at]
            rules = open_rules(current[-1]) if current else set()
            now = {}
            for arn, items_ in members.items():
                last = [i for i in items_ if when(i) <= at]
                if last and group in groups_of(last[-1]) and reachable(last[-1]):
                    for rule in rules:
                        now[(rule, arn)] = last[-1]
            for key in [k for k in active if k not in now]:
                since, item = active.pop(key)
                docs += exposure_doc(group, key[0], item, since, at, account_names)
            for key, item in now.items():
                active.setdefault(key, (at, item))
        for (rule, _), (since, item) in sorted(active.items(), key=lambda kv: (kv[1][0], kv[0][1])):
            docs += exposure_doc(group, rule, item, since, None, account_names)
    return sorted(docs, key=lambda d: d["id"])


def derive(items, account_names=None):
    """{derived source: documents} from the configuration items."""
    names = account_names or {}
    return {"aws_config": changes(items), "config_inventory": inventory(items, names),
            "cloud_exposure": exposure(items, names)}


def account_names_from_graph(graph):
    """{account ID: name} of the scopes at account level (the configuration item has only the ID)."""
    rows = graph.cypher("MATCH (s:Entity:Scope {level: 'scope'}) RETURN s.id AS id, s.name AS name")
    return {r["id"].rsplit("/", 1)[-1].rsplit(":", 1)[-1]: r["name"] for r in rows}


def rederive(graph, facts):
    """Derives the sources again from the raw index of the items and reprocesses each one (data from outside)."""
    from context.load import read_index, reload_source, reset_raw_index, write_raw

    items = read_index(facts, f"raw-{RAW_SOURCE}")
    summary = {}
    for source, docs in derive(items, account_names_from_graph(graph)).items():
        index = reset_raw_index(facts, source)
        write_raw(facts, index, docs, 0)
        facts.call("POST", f"{index}/_refresh")
        summary[source] = {"documents": len(docs), **reload_source(source, graph, facts)}
    return {"items": len(items), "sources": summary}


def main():
    from context.stores import Facts, Graph

    argparse.ArgumentParser(description=__doc__.splitlines()[0]).parse_args()
    print(json.dumps(rederive(Graph(), Facts()), indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
