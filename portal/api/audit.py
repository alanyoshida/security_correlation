"""Audit records of the portal in an append-only Elasticsearch index (design P3).

Every action that changes state, every free Cypher query and every refusal writes
one record: person, role, action, target, params (summarised), result (ok,
refused or error), at and, when there is one, commit. The API has no endpoint
that deletes records.
"""
import json
from datetime import datetime, timezone

from context.stores import Facts, StoreError

INDEX = "portal-audit"
RESULTS = ("ok", "refused", "error")
MAX_PARAM_CHARS = 500

MAPPING = {
    "dynamic": "strict",
    "properties": {
        "person": {"type": "keyword"},
        "name": {"type": "keyword"},
        "role": {"type": "keyword"},
        "action": {"type": "keyword"},
        "target": {"type": "keyword"},
        "params": {"type": "object", "enabled": False},
        "query": {"type": "text"},
        "result": {"type": "keyword"},
        "detail": {"type": "text"},
        "commit": {"type": "keyword"},
        "method": {"type": "keyword"},
        "path": {"type": "keyword"},
        "transport": {"type": "keyword"},
        "proposal": {"type": "keyword"},
        "at": {"type": "date"},
    },
}


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def summarise(params):
    """Keeps short values and cuts long ones, so a record never carries a whole file."""
    out = {}
    for key, value in (params or {}).items():
        text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)
        out[key] = text if len(text) <= MAX_PARAM_CHARS else text[:MAX_PARAM_CHARS] + f"... ({len(text)} chars)"
    return out


def action_of(request):
    route = request.scope.get("route")
    return getattr(route, "name", None) or request.url.path


def target_of(request):
    params = request.path_params or {}
    return ",".join(f"{v}" for v in params.values()) or None


class Audit:
    """Writes the records. `facts` is a context.stores.Facts (or anything with .call)."""

    def __init__(self, facts=None, index=INDEX):
        self.facts = facts or Facts()
        self.index = index
        self._ready = False

    def _ensure_index(self):
        if self._ready:
            return
        try:
            self.facts.call("PUT", self.index, {"mappings": MAPPING})
        except StoreError as error:
            if "resource_already_exists_exception" not in str(error):
                raise
            # An index made before new fields were added gets them now (adding fields is allowed).
            self.facts.call("PUT", f"{self.index}/_mapping", {"properties": MAPPING["properties"]})
        self._ready = True

    def write(self, record):
        if record.get("result") not in RESULTS:
            raise ValueError(f"result must be one of {RESULTS}")
        self._ensure_index()
        doc = {k: v for k, v in record.items() if v is not None}
        doc.setdefault("at", now())
        self.facts.call("POST", f"{self.index}/_doc?refresh=wait_for", doc)
        return doc

    def record(self, request, person, result, action=None, target=None, params=None, commit=None, query=None,
               detail=None):
        """One record for a request handled by the API."""
        return self.write({
            "person": person.username if person else None,
            "name": person.name if person else None,
            "role": person.role if person else None,
            "action": action or action_of(request),
            "target": target if target is not None else target_of(request),
            "params": summarise(params) or None,
            "query": query,
            "result": result,
            "detail": detail,
            "commit": commit,
            "method": request.method,
            "path": request.url.path,
        })

    def refusal(self, request, person, detail):
        return self.record(request, person, "refused", detail=detail)

    def search(self, **terms):
        """Records matching exact terms, newest first (for the tests and the admin view)."""
        self._ensure_index()
        filters = [{"term": {k: v}} for k, v in terms.items()]
        r = self.facts.call("POST", f"{self.index}/_search", {
            "query": {"bool": {"filter": filters}}, "sort": [{"at": "desc"}], "size": 100})
        return [h["_source"] for h in r["hits"]["hits"]]
