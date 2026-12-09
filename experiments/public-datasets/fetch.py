"""Downloads the public log datasets of the experiment, each from a fixed address, and checks the hash of each file.

The files go to experiments/public-datasets/data/<dataset>/, which git ignores: nothing of the datasets enters the
repository (openspec/changes/archive/2026-12-09-public-datasets). A file whose hash does not match is removed and the download stops
with an error. data/sources.json records the source, the license and the date of each download.

Usage: python3 experiments/public-datasets/fetch.py [--only DATASET ...] [--list]
"""
import argparse
import datetime
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"

ATTACK_DATA = ("https://media.githubusercontent.com/media/splunk/attack_data/"
               "6bb3c1b8aaf0023cc8bda4d6db8e6e7aab3ea85f/datasets/attack_techniques/")

# The datasets of the first slice: CloudTrail only. The hashes of attack_data are the Git LFS object IDs of the
# pinned commit; the others were computed at the first download (2026-12-09).
DATASETS = {
    "attack_data_t1530_exfil": {
        "url": ATTACK_DATA + "T1530/aws_exfil_high_no_getobject/cloudtrail.json",
        "file": "cloudtrail.json",
        "sha256": "c71e5bf5d092955415d3a94f446681a1bc55a66f0d765b2cf9b3718edbf7461b",
        "license": "Apache-2.0",
        "source": "https://github.com/splunk/attack_data (T1530/aws_exfil_high_no_getobject)",
        # The answer key: the technique of the folder, its target bucket and the identity that acted.
        "answer_key": {"technique": "T1530", "bucket": "arn:aws:s3:::security-content",
                       "actor": "arn:aws:iam::111111111111:user/console"},
    },
    "attack_data_t1530_public_bucket": {
        "url": ATTACK_DATA + "T1530/aws_s3_public_bucket/aws_cloudtrail_events.json",
        "file": "aws_cloudtrail_events.json",
        "sha256": "a7812406c446a6a2c9864f2fe3b07e6b177c18b893dbd2ed0b11b649ddfc7eda",
        "license": "Apache-2.0",
        "source": "https://github.com/splunk/attack_data (T1530/aws_s3_public_bucket)",
    },
    "attack_data_t1485_decommissioned": {
        "url": ATTACK_DATA + "T1485/decommissioned_buckets/cloudtrail.json",
        "file": "cloudtrail.json",
        "sha256": "ef07feb9a4350482e319a4bda9724fd36c452b0e7a19ef8c8dc7dfbf7e5fc38f",
        "license": "Apache-2.0",
        "source": "https://github.com/splunk/attack_data (T1485/decommissioned_buckets)",
    },
    "invictus": {
        "url": "https://codeload.github.com/invictus-ir/aws_dataset/tar.gz/4667aa9c26330bc3317ed8bd526f4b83cff13602",
        "file": "aws_dataset.tar.gz",
        "sha256": "1755748c7b1ca3290b098aa03876df9b2c1c2e18b9e2c7202d1e74f3fc9e91ea",
        "license": "MIT",
        "source": "https://github.com/invictus-ir/aws_dataset",
    },
    "flaws_cloud": {
        "url": "https://summitroute.com/downloads/flaws_cloudtrail_logs.tar",
        "file": "flaws_cloudtrail_logs.tar",
        "sha256": "f26c2b8da56bb00d695a57f00f86208117582b9216bb52424d68e718ca2a96aa",
        # No license declared: download only, never a fixture, never in the repository.
        "license": "none declared",
        "source": "https://summitroute.com/blog/2020/10/09/public_dataset_of_cloudtrail_logs_from_flaws_cloud/",
    },
}


class HashMismatch(Exception):
    pass


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def path_of(name, data=DATA):
    return data / name / DATASETS[name]["file"]


def fetch(name, data=DATA, opener=urllib.request.urlopen):
    """Downloads one dataset, unless it is already there with the right hash. Returns its path."""
    spec = DATASETS[name]
    target = path_of(name, data)
    if target.exists() and sha256_of(target) == spec["sha256"]:
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".part")
    with opener(spec["url"]) as response, open(partial, "wb") as out:
        for block in iter(lambda: response.read(1 << 20), b""):
            out.write(block)
    got = sha256_of(partial)
    if got != spec["sha256"]:
        partial.unlink()
        raise HashMismatch(f"{name}: {spec['url']} has sha256 {got}, expected {spec['sha256']}; file removed")
    partial.replace(target)
    return target


def record(names, data=DATA, today=None):
    """Writes data/sources.json with the source, the license and the date of each dataset downloaded."""
    path = data / "sources.json"
    sources = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    today = today or datetime.date.today().isoformat()
    for name in names:
        spec = DATASETS[name]
        sources[name] = {"source": spec["source"], "url": spec["url"], "license": spec["license"],
                         "sha256": spec["sha256"], "downloaded": today}
    path.write_text(json.dumps(sources, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--only", nargs="+", choices=sorted(DATASETS), help="download only these datasets")
    parser.add_argument("--list", action="store_true", help="list the datasets and their licenses")
    args = parser.parse_args(argv)
    if args.list:
        for name, spec in DATASETS.items():
            print(f"{name}: {spec['license']} — {spec['source']}")
        return 0
    names = args.only or list(DATASETS)
    try:
        for name in names:
            print(f"{name}: {fetch(name)}")
    except HashMismatch as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    record(names)
    return 0


if __name__ == "__main__":
    sys.exit(main())
