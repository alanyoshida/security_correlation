"""Converts raw CloudTrail records into documents in the format of the Elastic AWS integration.

The public datasets come as raw CloudTrail ({"Records": [...]}, one record per line, gzip or tar of those). The
company will have CloudTrail through the Elastic integration, which is what the cloudtrail_data adapter reads, so
the experiment converts to that format and tests the production adapter as it is
(openspec/changes/archive/2026-12-09-public-datasets).

The S3 object-level calls the cloudtrail_data adapter knows (the keys of data_access.operation) go to that source;
every other call with an identity goes to cloudtrail_management, the management events
(openspec/changes/archive/2026-12-09-cloudtrail-management-events). The rest is discarded and counted by reason. Calls with an errorCode (AccessDenied and others) are converted with
event.outcome: failure and the error code; the adapter keeps both in the fact (data_access.outcome,
data_access.error), so a denied call is an attempt, not an access (openspec/changes/cloudtrail-denied-calls).
"""
import gzip
import io
import json
import tarfile
from collections import Counter
from pathlib import Path

# The operations of the cloudtrail_data adapter (ontology/adapters/cloudtrail_data.yaml, data_access.operation).
S3_OBJECT_CALLS = {"GetObject", "HeadObject", "PutObject", "CopyObject", "DeleteObject", "DeleteObjects",
                   "ListObjects", "ListObjectsV2"}


def records_of_text(text):
    """Records of one JSON text: {"Records": [...]}, a list, or one record per line."""
    text = text.strip()
    if not text:
        return []
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    if isinstance(data, dict):
        return data.get("Records", [data])
    return data


def _text(raw, name):
    return gzip.decompress(raw).decode("utf-8") if name.endswith(".gz") else raw.decode("utf-8")


def read_records(path):
    """Yields the CloudTrail records of a .json, .json.gz or a tar (.tar, .tar.gz) of those."""
    path = Path(path)
    if ".tar" in path.suffixes:
        with tarfile.open(path) as tar:
            for member in tar:
                if member.isfile() and member.name.endswith((".json", ".json.gz")):
                    yield from records_of_text(_text(tar.extractfile(member).read(), member.name))
    else:
        yield from records_of_text(_text(path.read_bytes(), path.name))


def bucket_arn(record):
    for r in record.get("resources") or []:
        if r.get("type") == "AWS::S3::Bucket" and r.get("ARN"):
            return r["ARN"]
    name = (record.get("requestParameters") or {}).get("bucketName")
    return f"arn:aws:s3:::{name}" if name else None


DATA, MANAGEMENT = "cloudtrail_data", "cloudtrail_management"


def is_object_call(record):
    return record.get("eventSource") == "s3.amazonaws.com" and record.get("eventName") in S3_OBJECT_CALLS


def first_resource(record):
    """The ARN of the first resource of the event, the target of a management call, or None."""
    for r in record.get("resources") or []:
        if r.get("ARN"):
            return r["ARN"]
    return None


def discard_reason(record):
    """Why a record stays out, or None."""
    if not (record.get("userIdentity") or {}).get("arn"):
        return "no_identity_arn"
    if not record.get("eventID"):
        return "no_event_id"
    if is_object_call(record) and not bucket_arn(record):
        return "no_bucket"
    return None


def source_of(record):
    return DATA if is_object_call(record) else MANAGEMENT


def to_ecs(record, dataset):
    """The document of one record, with the fields its adapter reads (cloudtrail_data or cloudtrail_management)."""
    identity = record.get("userIdentity") or {}
    params = record.get("requestParameters") or {}
    target = bucket_arn(record) if is_object_call(record) else first_resource(record)
    doc = {
        "@timestamp": record.get("eventTime"),
        "event": {"id": record.get("eventID"), "action": record.get("eventName"),
                  "provider": record.get("eventSource"), "dataset": "aws.cloudtrail",
                  "outcome": "failure" if record.get("errorCode") else "success"},
        "aws": {"cloudtrail": {"user_identity": {"arn": identity.get("arn"), "type": identity.get("type")},
                               "resources": {"arn": target}}},
        "cloud": {"provider": "aws", "account": {"id": record.get("recipientAccountId")},
                  "region": record.get("awsRegion")},
        "source": {"ip": record.get("sourceIPAddress")},
        "user_agent": {"original": record.get("userAgent")},
        "public_dataset": dataset,
    }
    if target is None:
        del doc["aws"]["cloudtrail"]["resources"]
    if params.get("key"):
        doc["aws"]["s3"] = {"object": {"key": params["key"]}}
    if record.get("errorCode"):
        doc["aws"]["cloudtrail"]["error_code"] = record["errorCode"]
    return doc


def new_counts():
    return {"records": 0, DATA: 0, MANAGEMENT: 0, "denied": {DATA: 0, MANAGEMENT: 0},
            "without_target": 0, "discarded": Counter(), "actions": Counter()}


def stream(records, dataset, counts):
    """Yields (source, document) one at a time, counting into counts (new_counts()): a large dataset never sits
    in memory whole."""
    for record in records:
        counts["records"] += 1
        reason = discard_reason(record)
        if reason:
            counts["discarded"][reason] += 1
            continue
        source, doc = source_of(record), to_ecs(record, dataset)
        counts[source] += 1
        if doc["event"]["outcome"] == "failure":
            counts["denied"][source] += 1
        if source == MANAGEMENT:
            counts["actions"][doc["event"]["action"]] += 1
            if "resources" not in doc["aws"]["cloudtrail"]:
                counts["without_target"] += 1
        yield source, doc


def summary(counts, top=10):
    """The counts as JSON: the discarded reasons and the most frequent management actions."""
    return {**counts, "discarded": dict(counts["discarded"].most_common()),
            "actions": dict(counts["actions"].most_common(top)), "distinct_actions": len(counts["actions"])}


def convert(records, dataset):
    """({source: [documents]}, counts): for small inputs and the tests."""
    counts, docs = new_counts(), {DATA: [], MANAGEMENT: []}
    for source, doc in stream(records, dataset, counts):
        docs[source].append(doc)
    return docs, summary(counts)


if __name__ == "__main__":
    import sys
    for p in sys.argv[1:]:
        print(p, json.dumps(convert(read_records(p), Path(p).parent.name)[1]))
