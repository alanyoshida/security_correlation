"""The collector over the configuration history (context/config_history.py, openspec/changes/resource-config).

No stores: the items are written here.
"""
import unittest

from context import config_history as ch

ACCOUNT = "222222222202"
LB = f"arn:aws:elasticloadbalancing:sa-east-1:{ACCOUNT}:loadbalancer/app/lb-dev/0001"
VM = f"arn:aws:ec2:sa-east-1:{ACCOUNT}:instance/i-0001"
DB = f"arn:aws:rds:sa-east-1:{ACCOUNT}:db:db-dev"
TARGET = "cluster/namespaces/apps/deployments/api"


def item(type_, arn, at, configuration=None, status="OK", **extra):
    return {"resourceType": type_, "ARN": arn, "resourceId": extra.pop("resource_id", arn.rsplit("/", 1)[-1]),
            "resourceName": extra.pop("name", None), "awsAccountId": ACCOUNT, "awsRegion": "sa-east-1",
            "configurationItemCaptureTime": at, "configurationItemStatus": status,
            "configuration": configuration or {}, **extra}


def group(at, cidrs=("0.0.0.0/0",), port=443, status="OK"):
    rules = [{"ipProtocol": "tcp", "fromPort": port, "toPort": port, "ipv4Ranges": [{"cidrIp": c} for c in cidrs]}]
    return item(ch.SECURITY_GROUP, f"arn:aws:ec2:sa-east-1:{ACCOUNT}:security-group/sg-1", at,
                {"groupId": "sg-1", "ipPermissions": rules if cidrs else []}, status=status, resource_id="sg-1")


def balancer(at, groups=("sg-1",), status="OK"):
    return item(ch.LOAD_BALANCER, LB, at, {"loadBalancerName": "lb-dev", "type": "application",
                                           "scheme": "internet-facing", "securityGroups": list(groups)},
                status=status, tags={"Environment": "development"},
                relationships=[{"relationshipName": "Routes to", "resourceId": TARGET}])


class Exposure(unittest.TestCase):
    def test_rule_closed(self):
        docs = ch.exposure([balancer("2026-06-01T00:00:00Z"), group("2026-06-01T00:00:00Z"),
                            group("2026-11-15T00:00:00Z", cidrs=())], {ACCOUNT: "pagamentos-dev"})
        self.assertEqual(len(docs), 1)
        d = docs[0]
        self.assertEqual((d["rule_added_at"], d["rule_removed_at"]), ("2026-06-01T00:00:00Z", "2026-11-15T00:00:00Z"))
        self.assertEqual(d["load_balancer"], {"arn": LB, "name": "lb-dev", "type": "application", "target_arn": TARGET})
        self.assertEqual((d["security_group"]["id"], d["rule"]["from_port"], d["account_name"], d["environment"]),
                         ("sg-1", 443, "pagamentos-dev", "development"))

    def test_rule_reopened_is_two_periods(self):
        docs = ch.exposure([balancer("2026-01-01T00:00:00Z"), group("2026-01-01T00:00:00Z"),
                            group("2026-02-01T00:00:00Z", cidrs=()), group("2026-03-01T00:00:00Z")], {})
        self.assertEqual([(d["rule_added_at"], d["rule_removed_at"]) for d in docs],
                         [("2026-01-01T00:00:00Z", "2026-02-01T00:00:00Z"), ("2026-03-01T00:00:00Z", None)])

    def test_private_range_is_not_exposure(self):
        self.assertEqual(ch.exposure([balancer("2026-01-01T00:00:00Z"), group("2026-01-01T00:00:00Z", ("10.0.0.0/8",))],
                                     {}), [])

    def test_resource_leaves_the_group(self):
        docs = ch.exposure([balancer("2026-01-01T00:00:00Z"), group("2026-01-01T00:00:00Z"),
                            balancer("2026-04-01T00:00:00Z", groups=())], {})
        self.assertEqual([(d["rule_added_at"], d["rule_removed_at"]) for d in docs],
                         [("2026-01-01T00:00:00Z", "2026-04-01T00:00:00Z")])

    def test_instance_needs_a_public_ip(self):
        private = item(ch.INSTANCE, VM, "2026-01-01T00:00:00Z", {"securityGroups": [{"groupId": "sg-1"}]})
        public = item(ch.INSTANCE, VM, "2026-02-01T00:00:00Z",
                      {"securityGroups": [{"groupId": "sg-1"}], "publicIpAddress": "198.51.100.10"},
                      tags={"Name": "bastion"})
        docs = ch.exposure([group("2026-01-01T00:00:00Z", port=22), private, public], {})
        self.assertEqual([(d["rule_added_at"], d["instance"]["name"]) for d in docs], [("2026-02-01T00:00:00Z", "bastion")])


class Changes(unittest.TestCase):
    def test_first_item_and_later_change(self):
        bucket = "arn:aws:s3:::logs"
        on = item("AWS::S3::Bucket", bucket, "2026-01-01T00:00:00Z", resource_id="logs", name="logs",
                  supplementaryConfiguration={"BucketLoggingConfiguration": {"destinationBucketName": "audit"}})
        off = item("AWS::S3::Bucket", bucket, "2026-11-20T00:00:00Z", resource_id="logs", name="logs",
                   supplementaryConfiguration={"BucketLoggingConfiguration": {}})
        docs = ch.changes([off, on])
        self.assertEqual([(d["@timestamp"], d["change"]) for d in docs], [
            ("2026-01-01T00:00:00Z", {"setting": "status", "before": "", "after": "OK"}),
            ("2026-01-01T00:00:00Z", {"setting": "logging", "before": "", "after": "audit"}),
            ("2026-11-20T00:00:00Z", {"setting": "logging", "before": "audit", "after": ""})])
        self.assertEqual({d["target"]["arn"] for d in docs}, {bucket})

    def test_group_change_goes_to_each_resource_using_it(self):
        docs = ch.changes([balancer("2026-01-01T00:00:00Z"), group("2026-01-01T00:00:00Z"),
                           group("2026-02-01T00:00:00Z", cidrs=())])
        rules = [d for d in docs if d["change"]["setting"] == "ingress_rules"]
        self.assertEqual([(d["@timestamp"], d["target"]["arn"]) for d in rules],
                         [("2026-01-01T00:00:00Z", LB), ("2026-02-01T00:00:00Z", LB)])
        self.assertEqual(len({d["change_id"] for d in docs}), len(docs))

    def test_deletion_is_a_status_change(self):
        arn = f"arn:aws:backup:sa-east-1:{ACCOUNT}:recovery-point:rp-1"
        docs = ch.changes([item(ch.BACKUP, arn, "2026-01-01T00:00:00Z", {"resourceArn": DB, "status": "COMPLETED"}),
                           item(ch.BACKUP, arn, "2026-11-01T00:00:00Z", status="ResourceDeleted")])
        self.assertEqual([(d["change"]["setting"], d["change"]["after"], d["target"]["arn"]) for d in docs],
                         [("status", "OK", DB), ("backup_status", "COMPLETED", DB), ("status", "ResourceDeleted", DB)])


class Inventory(unittest.TestCase):
    def test_snapshot_and_deleted_backup(self):
        snap = f"arn:aws:rds:sa-east-1:{ACCOUNT}:snapshot:snap-1"
        backup = f"arn:aws:backup:sa-east-1:{ACCOUNT}:recovery-point:rp-1"
        docs = {d["id"]: d for d in ch.inventory([
            item(ch.SNAPSHOT, snap, "2026-10-01T00:00:00Z", {"dBInstanceArn": DB}, name="snap-1",
                 tags={"Environment": "development"}),
            item(ch.BACKUP, backup, "2026-01-01T00:00:00Z", {"resourceArn": DB}, name="rp-1"),
            item(ch.BACKUP, backup, "2026-11-01T00:00:00Z", status="ResourceDeleted", name="rp-1"),
        ], {ACCOUNT: "pagamentos-dev"})}
        self.assertEqual((docs[snap]["snapshot"]["name"], docs[snap]["source_arn"], docs[snap]["deleted_at"],
                          docs[snap]["environment"]), ("snap-1", DB, None, "development"))
        self.assertEqual((docs[backup]["source_arn"], docs[backup]["created_at"], docs[backup]["deleted_at"]),
                         (DB, "2026-01-01T00:00:00Z", "2026-11-01T00:00:00Z"))
        self.assertNotIn("snapshot", docs[backup])


if __name__ == "__main__":
    unittest.main()
