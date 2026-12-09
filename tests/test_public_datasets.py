"""Public log datasets (openspec/changes/archive/2026-12-09-public-datasets).

The unit tests use small CloudTrail records written by hand, never the datasets themselves; the test over the
downloaded datasets skips when they are not there.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

from context import adapt
from ontology import validate

HERE = Path(__file__).resolve().parent.parent / "experiments" / "public-datasets"
sys.path.insert(0, str(HERE))
import entities  # noqa: E402
import fetch  # noqa: E402
import to_ecs  # noqa: E402

ACCOUNT = "123456789012"


def record(name="GetObject", source="s3.amazonaws.com", arn=None, bucket="evidence", key="a/b.txt", error=None,
           event_id="e-1"):
    r = {"eventVersion": "1.08", "eventTime": "2024-05-01T10:00:00Z", "eventSource": source, "eventName": name,
         "awsRegion": "us-east-1", "sourceIPAddress": "203.0.113.9", "userAgent": "aws-cli/2.15",
         "userIdentity": {"type": "AssumedRole",
                          "arn": arn or f"arn:aws:sts::{ACCOUNT}:assumed-role/reader-role/session-1"},
         "requestParameters": {"bucketName": bucket, "key": key} if bucket else {},
         "eventID": event_id, "recipientAccountId": ACCOUNT}
    if bucket:
        r["resources"] = [{"type": "AWS::S3::Object", "ARN": f"arn:aws:s3:::{bucket}/{key}"},
                          {"type": "AWS::S3::Bucket", "ARN": f"arn:aws:s3:::{bucket}"}]
    if error:
        r["errorCode"] = error
    return r


class Convert(unittest.TestCase):
    def test_read_by_assumed_role_becomes_a_data_access(self):
        docs, counts = to_ecs.convert([record()], "sample")
        accepted = docs["cloudtrail_data"]
        self.assertEqual((counts["cloudtrail_data"], counts["denied"]["cloudtrail_data"], docs["cloudtrail_management"]),
                         (1, 0, []))
        doc = accepted[0]
        self.assertEqual(doc["event"]["action"], "GetObject")
        self.assertEqual(doc["aws"]["cloudtrail"]["resources"]["arn"], "arn:aws:s3:::evidence")
        self.assertEqual(doc["aws"]["s3"]["object"]["key"], "a/b.txt")
        self.assertEqual(doc["cloud"]["account"]["id"], ACCOUNT)

        model = validate.load_model()
        ad = validate.load_adapters()["cloudtrail_data"]
        graph, skipped = entities.graph_of(accepted)
        self.assertEqual(sorted((n["type"], n["id"]) for n in graph["nodes"]),
                         [("Bucket", "arn:aws:s3:::evidence"), ("Scope", f"aws-account:{ACCOUNT}"),
                          ("WorkloadIdentity", f"arn:aws:iam::{ACCOUNT}:role/reader-role")])
        # The only edge is structure: the bucket in its account. No edge comes from the event.
        self.assertEqual([(e["from"], e["relationship"], e["to"]) for e in graph["edges"]],
                         [("arn:aws:s3:::evidence", "LOCATED_IN", f"aws-account:{ACCOUNT}")])
        self.assertEqual(skipped, [])
        index = adapt.EntityIndex.from_file(graph["nodes"], model, graph["edges"])
        facts, edges, pending = adapt.apply(ad, accepted, index, model.version)
        self.assertEqual((edges, pending), ([], {}))
        fact = facts[0]
        self.assertEqual(fact["data_access"]["operation"], "read")
        self.assertEqual(fact["context"]["target"]["id"], "arn:aws:s3:::evidence")
        self.assertEqual(fact["context"]["actor"]["id"], f"arn:aws:iam::{ACCOUNT}:role/reader-role")

    def test_management_events_go_to_their_source(self):
        # cloudtrail-management-events: every call with an identity that is not an S3 object call is a
        # management call, including the bucket-level ones (PutBucketAcl).
        role = f"arn:aws:iam::{ACCOUNT}:role/target-role"
        assume = record("AssumeRole", "sts.amazonaws.com", bucket=None, event_id="e-2")
        assume["resources"] = [{"type": "AWS::IAM::Role", "ARN": role}]
        service = record(event_id="e-5")
        service["userIdentity"] = {"type": "AWSService", "invokedBy": "cloudtrail.amazonaws.com"}
        records = [assume, record("PutBucketAcl", event_id="e-3"),
                   record("GetCallerIdentity", "sts.amazonaws.com", bucket=None, event_id="e-4"),
                   record("GetObject", event_id=None), service, record()]
        docs, counts = to_ecs.convert(records, "sample")
        self.assertEqual(len(docs["cloudtrail_data"]), 1)
        management = {d["event"]["id"]: d for d in docs["cloudtrail_management"]}
        self.assertEqual(sorted(management), ["e-2", "e-3", "e-4"])
        self.assertEqual(management["e-2"]["aws"]["cloudtrail"]["resources"]["arn"], role)
        self.assertNotIn("resources", management["e-4"]["aws"]["cloudtrail"])
        self.assertEqual((counts["records"], counts["without_target"]), (6, 1))
        self.assertEqual(counts["discarded"], {"no_event_id": 1, "no_identity_arn": 1})
        self.assertEqual(counts["actions"], {"AssumeRole": 1, "PutBucketAcl": 1, "GetCallerIdentity": 1})

        # Through the production adapter: actor and target; the caller is a node, the target only when known.
        model = validate.load_model()
        graph, _ = entities.graph_of(docs["cloudtrail_management"], data=False)
        self.assertEqual([n["type"] for n in graph["nodes"]], ["WorkloadIdentity"])
        index = adapt.EntityIndex.from_file(graph["nodes"] + [{"id": role, "type": "WorkloadIdentity"}], model, [])
        facts, edges, pending = adapt.apply(validate.load_adapters()["cloudtrail_management"],
                                            docs["cloudtrail_management"], index, model.version)
        by_id = {f["context"]["id"]: f for f in facts}
        self.assertEqual(by_id["e-2"]["context"]["target"]["id"], role)
        self.assertEqual(by_id["e-2"]["api_call"]["action"], "AssumeRole")
        self.assertEqual(list(edges), [])
        # The bucket of PutBucketAcl is not in this graph: it goes to the pending items.
        self.assertEqual([k.split(":", 1)[1] for k in pending], ["aws.cloudtrail.resources.arn:unmatched"] * len(pending))

    def test_denied_call_is_an_attempt_and_creates_no_entity(self):
        docs, counts = to_ecs.convert([record(), record(error="AccessDenied", event_id="e-2")], "sample")
        accepted = [d for d in docs["cloudtrail_data"] if d["event"]["outcome"] == "success"]
        denied = [d for d in docs["cloudtrail_data"] if d["event"]["outcome"] == "failure"]
        self.assertEqual((len(accepted), counts["denied"]["cloudtrail_data"]), (1, 1))
        self.assertEqual(denied[0]["event"]["outcome"], "failure")
        self.assertEqual(denied[0]["aws"]["cloudtrail"]["error_code"], "AccessDenied")
        self.assertEqual(entities.graph_of(denied)[0]["nodes"], [])
        # Through the production adapter, the fact keeps the outcome (openspec/changes/cloudtrail-denied-calls).
        model = validate.load_model()
        graph, _ = entities.graph_of(accepted)
        index = adapt.EntityIndex.from_file(graph["nodes"], model, graph["edges"])
        facts, _, _ = adapt.apply(validate.load_adapters()["cloudtrail_data"], accepted + denied, index, model.version)
        outcome = {f["context"]["id"]: (f["data_access"].get("outcome"), f["data_access"].get("error")) for f in facts}
        self.assertEqual(outcome, {"e-1": ("success", None), "e-2": ("failure", "AccessDenied")})

    def test_identity_kinds(self):
        self.assertEqual(entities.identity_node(f"arn:aws:iam::{ACCOUNT}:user/console"),
                         (f"arn:aws:iam::{ACCOUNT}:user/console", "HumanIdentity", "console"))
        self.assertEqual(entities.identity_node(f"arn:aws:iam::{ACCOUNT}:role/path/app-role")[1:],
                         ("WorkloadIdentity", "app-role"))
        self.assertIsNone(entities.identity_node(f"arn:aws:iam::{ACCOUNT}:root"))
        self.assertIsNone(entities.identity_node(f"arn:aws:sts::{ACCOUNT}:federated-user/bob"))

    def test_record_formats(self):
        with tempfile.TemporaryDirectory() as d:
            one = Path(d, "records.json")
            one.write_text(json.dumps({"Records": [record(), record(event_id="e-2")]}))
            lines = Path(d, "lines.json")
            lines.write_text("\n".join(json.dumps(record(event_id=f"e-{i}")) for i in range(3)))
            self.assertEqual(len(list(to_ecs.read_records(one))), 2)
            self.assertEqual(len(list(to_ecs.read_records(lines))), 3)


class Fetch(unittest.TestCase):
    def test_hash_mismatch_removes_the_file(self):
        import io
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(fetch.HashMismatch):
                fetch.fetch("invictus", Path(d), opener=lambda url: io.BytesIO(b"not the archive"))
            self.assertEqual(list(Path(d, "invictus").iterdir()), [])

    def test_every_dataset_has_license_and_hash(self):
        for name, spec in fetch.DATASETS.items():
            self.assertRegex(spec["sha256"], r"^[0-9a-f]{64}$", name)
            self.assertTrue(spec["license"] and spec["source"], name)

    def test_data_is_ignored_by_git(self):
        import subprocess
        r = subprocess.run(["git", "check-ignore", "-q", str(fetch.DATA / "flaws_cloud" / "x.tar")],
                           cwd=HERE, capture_output=True)
        self.assertEqual(r.returncode, 0)


EXFIL = fetch.path_of("attack_data_t1530_exfil")


@unittest.skipUnless(EXFIL.exists(), "attack_data not downloaded (experiments/public-datasets/fetch.py)")
class DownloadedT1530(unittest.TestCase):
    def test_answer_key(self):
        key = fetch.DATASETS["attack_data_t1530_exfil"]["answer_key"]
        docs, counts = to_ecs.convert(to_ecs.read_records(EXFIL), "attack_data_t1530_exfil")
        accepted = docs["cloudtrail_data"]
        self.assertEqual(counts["cloudtrail_data"], counts["records"])
        graph, _ = entities.graph_of(accepted)
        self.assertEqual({n["id"] for n in graph["nodes"] if n["type"] != "Scope"}, {key["bucket"], key["actor"]})


if __name__ == "__main__":
    unittest.main()
