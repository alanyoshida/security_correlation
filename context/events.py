"""Security events, read only, from the source the configuration chooses (openspec/changes/secops-events).

The ontology keeps a third store, events: Google SecOps, queried live and never copied. Each search goes to the
source; nothing is written to Elasticsearch or to the graph.

  EVENTS_SOURCE=synthetic  the events of the synthetic scenario, in the UDM format of SecOps
                           (data/synthetic/events.json, or EVENTS_FILE); the default when the file exists
  EVENTS_SOURCE=secops     the real SecOps: not configured in this phase, so every search is refused

The model never writes the query of the source: it picks entities, a window and event types, and selectors() turns
each entity into fields of the event by its base type in the ontology.
"""
import json
import os
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FILE = ROOT / "data" / "synthetic" / "events.json"
EVENT_TYPES = ("PROCESS_LAUNCH", "NETWORK_CONNECTION", "NETWORK_HTTP", "FILE_CREATION", "USER_LOGIN", "USER_LOGOUT",
               "USER_RESOURCE_ACCESS", "USER_CHANGE_PERMISSIONS", "RESOURCE_CREATION", "RESOURCE_DELETION")
MAX_WINDOW = timedelta(days=7)
MAX_SIZE = 50
SIDES = ("principal", "target")


class EventsUnavailable(Exception):
    """The source of events cannot be queried; the message says why."""


class EventsError(ValueError):
    """A search refused before reaching the source."""


def parse_time(value, name):
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        raise EventsError(f"{name} must be an ISO 8601 instant, such as 2026-11-20T03:12:00Z") from None


def check_window(start, end):
    a, b = parse_time(start, "start"), parse_time(end, "end")
    if b <= a:
        raise EventsError("end must be after start")
    if b - a > MAX_WINDOW:
        raise EventsError("the window can have at most 7 days")
    return a, b


# Fields of a side of the event (principal or target) that carry each kind of value.
USER_FIELDS = ("user.userid", "user.product_object_id")
RESOURCE_FIELDS = ("asset_id", "resource.product_object_id", "resource.name")


def selectors(graph, model, ids):
    """[(field, value)] for the entities, by base type: an identity by its ID as the user, a credential by the
    identities it authenticates as, an address by its IP, a resource by its ID. Refuses a type without fields."""
    rows = graph.cypher("MATCH (n:Entity) WHERE n.id IN $ids RETURN n.id AS id, n.type AS type, n.value AS value",
                        ids=list(ids))
    found = {r["id"]: r for r in rows}
    missing = [i for i in ids if i not in found]
    if missing:
        raise EventsError(f"not in the graph: {', '.join(missing)}")
    owners = {}
    for r in graph.cypher("MATCH (c:Entity)-[a:AUTHENTICATES_AS]->(i:Entity) WHERE c.id IN $ids "
                          "AND a.load_state IS NULL RETURN c.id AS credential, i.id AS identity", ids=list(ids)):
        owners.setdefault(r["credential"], []).append(r["identity"])
    out = []
    for i in ids:
        r = found[i]
        lineage = set(model.ancestors(r["type"])) if r["type"] in model.types else {r["type"]}
        if "Identity" in lineage:
            out += [(f, i) for f in USER_FIELDS]
        elif "Credential" in lineage:
            out += [(f, owner) for owner in owners.get(i, []) for f in USER_FIELDS]
        elif "NetworkAddress" in lineage:
            out.append(("ip", r["value"] or i.rsplit("/", 1)[-1]))
        elif "Resource" in lineage:
            out += [(f, i) for f in RESOURCE_FIELDS]
        else:
            raise EventsError(f"{r['type']} has no event fields (identities, credentials, addresses and "
                              "resources do)")
    return out


def get_path(side, path):
    current = side
    for part in path.split("."):
        if not isinstance(current, dict):
            return None
        current = current.get(part)
    return current


def matches(event, selector):
    field, value = selector
    for side in SIDES:
        found = get_path(event.get(side) or {}, field)
        if found == value or (isinstance(found, list) and value in found):
            return True
    return False


def summary(event):
    """One line about what happened: the process, the connection, or the result."""
    process = (event.get("process") or {}).get("command_line")
    if process:
        return process
    target = event.get("target") or {}
    if event.get("network") or target.get("port"):
        ips = ", ".join(target.get("ip") or [])
        return f"conexão para {ips}{':' + str(target['port']) if target.get('port') else ''}".strip()
    results = event.get("security_result") or []
    return "; ".join(filter(None, (", ".join(r.get("action") or []) + (f" ({r['summary']})" if r.get("summary") else "")
                                   for r in results))) or None


def brief(side):
    """The parts of a side the model needs, without the whole UDM record."""
    side = side or {}
    out = {k: side[k] for k in ("hostname", "asset_id", "ip", "port", "application") if side.get(k)}
    user = side.get("user") or {}
    if user.get("userid"):
        out["user"] = user["userid"]
    resource = side.get("resource") or {}
    if resource.get("product_object_id") or resource.get("name"):
        out["resource"] = resource.get("product_object_id") or resource.get("name")
    return out


def shape(event):
    m = event["metadata"]
    return {"id": m["id"], "type": m["event_type"], "time": m["event_timestamp"], "product": m.get("product_name"),
            "principal": brief(event.get("principal")), "target": brief(event.get("target")),
            "summary": summary(event), **({"synthetic": True} if m.get("synthetic") else {})}


class SyntheticEvents:
    name = "synthetic"

    def __init__(self, path):
        self.events = json.loads(Path(path).read_text(encoding="utf-8"))

    def search(self, selectors_, start, end, types=None, size=MAX_SIZE):
        a, b = check_window(start, end)
        hits = [e for e in self.events
                if a <= parse_time(e["metadata"]["event_timestamp"], "event_timestamp") <= b
                and (not types or e["metadata"]["event_type"] in types)
                and any(matches(e, s) for s in selectors_)]
        hits.sort(key=lambda e: (e["metadata"]["event_timestamp"], e["metadata"]["id"]))
        return {"events": [shape(e) for e in hits[:size]], "total": len(hits)}


class SecOpsEvents:
    name = "secops"

    def search(self, *args, **kwargs):
        raise EventsUnavailable("the events source is not configured: the SecOps query comes in phase 2, after the "
                                "security team approves the access")


def source():
    """The source of events chosen by EVENTS_SOURCE (synthetic by default when the file exists)."""
    mode = os.environ.get("EVENTS_SOURCE", "").strip() or None
    path = Path(os.environ.get("EVENTS_FILE") or DEFAULT_FILE)
    if mode == "secops":
        return SecOpsEvents()
    if mode not in (None, "synthetic"):
        raise EventsUnavailable(f"unknown EVENTS_SOURCE {mode!r} (synthetic or secops)")
    if not path.exists():
        raise EventsUnavailable(f"the events source is not configured: {path} does not exist "
                                "(generate the synthetic scenario or set EVENTS_SOURCE)")
    return SyntheticEvents(path)
