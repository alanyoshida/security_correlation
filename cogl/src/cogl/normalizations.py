"""Normalizations an adapter may use, from a closed list.

Matching a source's raw value with an entity ID has two halves:

  value  transforms the raw value of the field (for example, "org/repo" becomes the URL)
  key    extracts from each graph entity the key the value is compared with
         (for example, the last segment of an ARN, which is the instance ID)

There is a match when value(field) equals key(entity). Both lists are closed:
the validator refuses any name outside them.
"""
import re

DEFAULT_REPO_HOST = "github.com"


def identity(v):
    return v


def lowercase(v):
    return v.lower()


def repo_url(v):
    """Accepts "org/repo", "git@host:org/repo.git" and "https://host/org/repo(.git)"."""
    v = v.strip()
    m = re.fullmatch(r"git@([^:]+):(.+?)(?:\.git)?/?", v)
    if m:
        return f"https://{m.group(1)}/{m.group(2)}"
    m = re.fullmatch(r"https?://([^/]+)/(.+?)(?:\.git)?/?", v)
    if m:
        return f"https://{m.group(1)}/{m.group(2)}"
    if re.fullmatch(r"[\w.-]+/[\w.-]+", v):
        return f"https://{DEFAULT_REPO_HOST}/{v}"
    return None


def strip_digest_prefix(v):
    """"registry/image@sha256:abc" becomes "sha256:abc"."""
    m = re.search(r"(sha256:[0-9a-f]{64})$", v)
    return m.group(1) if m else None


def assumed_role_arn(v):
    """"arn:aws:sts::<account>:assumed-role/<role>/<session>" becomes "arn:aws:iam::<account>:role/<role>".
    Any other value is kept, so that an IAM user or role ARN matches as it is."""
    m = re.fullmatch(r"arn:(aws[\w-]*):sts::(\d{12}):assumed-role/([^/]+)/.+", v.strip())
    if m:
        return f"arn:{m.group(1)}:iam::{m.group(2)}:role/{m.group(3)}"
    return v.strip() if v.strip().startswith("arn:") else None


def key_id(entity):
    return entity["id"]


def key_id_lowercase(entity):
    return entity["id"].lower()


def key_last_segment(entity):
    parts = [p for p in re.split(r"[/:]", entity["id"]) if p]
    return parts[-1] if parts else None


def key_name(entity):
    return entity.get("name")


VALUE = {
    "identity": identity,
    "lowercase": lowercase,
    "repo_url": repo_url,
    "strip_digest_prefix": strip_digest_prefix,
    "assumed_role_arn": assumed_role_arn,
}

KEY = {
    "id": key_id,
    "lowercase_id": key_id_lowercase,
    "last_segment": key_last_segment,
    "name": key_name,
}

# Order of preference when two combinations match equally well: the simplest first.
COMBINATIONS = [(v, c) for c in KEY for v in VALUE]


def apply_value(name, raw):
    if raw is None:
        return None
    result = VALUE[name](str(raw))
    return result or None
