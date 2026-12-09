"""Minimal Neo4j and Elasticsearch clients, using only the standard library.

The passwords come from the .env file at the project root or from the environment.
"""
import base64
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

from context.search_index import without_keys

ROOT = Path(__file__).resolve().parent.parent


def config():
    """Variables from .env, overridden by the environment."""
    values = {}
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip()
    values.update({k: v for k, v in os.environ.items() if k in values or k.startswith(("NEO4J_", "ELASTIC_"))})
    return values


class StoreError(RuntimeError):
    pass


def _request(url, user, password, method="GET", body=None, content_type="application/json"):
    data = None
    if body is not None:
        data = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method)
    credential = base64.b64encode(f"{user}:{password}".encode()).decode()
    req.add_header("Authorization", f"Basic {credential}")
    req.add_header("Content-Type", content_type)
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            return json.loads(response.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        raise StoreError(f"{method} {url}: HTTP {e.code} {e.read().decode('utf-8')[:400]}") from e
    except urllib.error.URLError as e:
        raise StoreError(f"{method} {url}: {e.reason}") from e


class Graph:
    """Neo4j through the HTTP transaction API."""

    def __init__(self, url=None, user="neo4j", password=None):
        cfg = config()
        self.url = (url or cfg.get("NEO4J_URL") or "http://127.0.0.1:7474").rstrip("/")
        self.user = user
        self.password = password or cfg.get("NEO4J_PASSWORD", "")
        self.queries = 0

    def cypher(self, query, **parameters):
        """Runs a query and returns the rows as dictionaries."""
        self.queries += 1
        body = {"statements": [{"statement": query, "parameters": parameters}]}
        response = _request(f"{self.url}/db/neo4j/tx/commit", self.user, self.password, "POST", body)
        if response.get("errors"):
            raise StoreError(f"Cypher: {response['errors'][0]['message']}")
        result = response["results"][0]
        # The search keys of the entities never leave the store (context/search_index.py).
        return [dict(zip(result["columns"], without_keys(row["row"]))) for row in result["data"]]


class Facts:
    """Elasticsearch through the REST API."""

    def __init__(self, url=None, user="elastic", password=None):
        cfg = config()
        self.url = (url or cfg.get("ELASTIC_URL") or "http://127.0.0.1:9200").rstrip("/")
        self.user = user
        self.password = password or cfg.get("ELASTIC_PASSWORD", "")
        self.queries = 0

    def call(self, method, path, body=None, content_type="application/json"):
        return _request(f"{self.url}/{path.lstrip('/')}", self.user, self.password, method, body, content_type)

    def search(self, index, body):
        self.queries += 1
        return self.call("POST", f"{index}/_search", body)

    BULK_BYTES = 10 * 2**20  # one _bulk request at most; Elasticsearch refuses bodies over 100 MB

    def bulk_write(self, index, documents, id_field, skip_fields=()):
        """id_field: dotted path to the ID, or a function that receives the document.

        Sends in requests of up to BULK_BYTES; only the last one asks for a refresh, so the
        documents are searchable when this returns.
        """
        chunks, lines, size = [], [], 0
        for doc in documents:
            if callable(id_field):
                id_ = id_field(doc)
            else:
                id_ = doc
                for part in id_field.split("."):
                    id_ = id_[part]
            body = {k: v for k, v in doc.items() if k not in skip_fields}
            pair = json.dumps({"index": {"_index": index, "_id": id_}}) + "\n" + json.dumps(body, ensure_ascii=False)
            pair_size = len(pair.encode("utf-8")) + 1
            if lines and size + pair_size > self.BULK_BYTES:
                chunks.append(lines)
                lines, size = [], 0
            lines.append(pair)
            size += pair_size
        if lines or not chunks:
            chunks.append(lines)
        for n, chunk in enumerate(chunks):
            body = ("\n".join(chunk) + "\n").encode("utf-8")
            refresh = "true" if n == len(chunks) - 1 else "false"
            response = self.call("POST", f"_bulk?refresh={refresh}", body, content_type="application/x-ndjson")
            if response.get("errors"):
                first = next(i for i in response["items"] if i["index"].get("error"))
                raise StoreError(f"bulk into {index}: {first['index']['error']}")
        return len(documents)
