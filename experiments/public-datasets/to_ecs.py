"""Converts raw CloudTrail records into documents in the format of the Elastic AWS integration.

The public datasets come as raw CloudTrail ({"Records": [...]}, one record per line, gzip or tar of those). The
company will have CloudTrail through the Elastic integration, which is what the cloudtrail_data adapter reads, so
the experiment converts to that format and tests the production adapter as it is
(openspec/changes/archive/2026-12-09-public-datasets).

The first slice keeps only the S3 object-level calls the adapter knows (the keys of data_access.operation). The
rest is discarded and counted by reason. Calls with an errorCode (AccessDenied and others) are converted with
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


def discard_reason(record):
    """Why a record stays out of the slice, or None."""
    if record.get("eventSource") != "s3.amazonaws.com":
        return "not_s3"
    if record.get("eventName") not in S3_OBJECT_CALLS:
        return "s3_not_object_call"
    if not bucket_arn(record):
        return "no_bucket"
    if not (record.get("userIdentity") or {}).get("arn"):
        return "no_identity_arn"
    if not record.get("eventID"):
        return "no_event_id"
    return None


def to_ecs(record, dataset):
    """The document of one record, with the fields the cloudtrail_data adapter reads."""
    identity = record.get("userIdentity") or {}
    params = record.get("requestParameters") or {}
    doc = {
        "@timestamp": record.get("eventTime"),
        "event": {"id": record.get("eventID"), "action": record.get("eventName"),
                  "provider": record.get("eventSource"), "dataset": "aws.cloudtrail",
                  "outcome": "failure" if record.get("errorCode") else "success"},
        "aws": {"cloudtrail": {"user_identity": {"arn": identity.get("arn"), "type": identity.get("type")},
                               "resources": {"arn": bucket_arn(record)}}},
        "cloud": {"provider": "aws", "account": {"id": record.get("recipientAccountId")},
                  "region": record.get("awsRegion")},
        "source": {"ip": record.get("sourceIPAddress")},
        "user_agent": {"original": record.get("userAgent")},
        "public_dataset": dataset,
    }
    if params.get("key"):
        doc["aws"]["s3"] = {"object": {"key": params["key"]}}
    if record.get("errorCode"):
        doc["aws"]["cloudtrail"]["error_code"] = record["errorCode"]
    return doc


def convert(records, dataset):
    """(accepted, denied, counts): the documents of the slice that happened, the denied ones, and the counts."""
    accepted, denied, discarded = [], [], Counter()
    total = 0
    for record in records:
        total += 1
        reason = discard_reason(record)
        if reason:
            discarded[reason] += 1
            continue
        doc = to_ecs(record, dataset)
        (denied if doc["event"]["outcome"] == "failure" else accepted).append(doc)
    return accepted, denied, {"records": total, "accepted": len(accepted), "denied": len(denied),
                              "discarded": dict(discarded.most_common())}


def convert_file(path, dataset):
    return convert(read_records(path), dataset)


if __name__ == "__main__":
    import sys
    for p in sys.argv[1:]:
        print(p, json.dumps(convert_file(p, Path(p).parent.name)[2]))
