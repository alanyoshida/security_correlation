"""The investigation tools as an agent sees them: one implementation for every agent.

Used by the test agent of the portal (portal/api/agent.py) and by the incident MCP
server (incident/). Each tool is described as data (name, description, JSON schema
that refuses unknown fields), so both expose exactly the same contract.

  list_patterns       the investigation patterns and what each one walks
  resolve_observable  the value of an alert -> graph entities (context.tools)
  traverse            a pattern from those entities, hop by hop
  search_facts        the findings, risks and incidents of a traversal

Everything is read only. The proposal under trial and the ontology folder are fixed
when the Toolbox is created, never by the caller. Responses are bounded (LIMITS).
"""
import json
import threading
import uuid
from collections import OrderedDict
from pathlib import Path

from context import tools as investigation
from ontology import validate

LIMITS = {"facts_per_group": 50, "nodes_per_hop": 200, "response_bytes": 200_000, "traversals": 500}

TOOL_SPECS = [
    {
        "name": "list_patterns",
        "description": ("Lists the investigation patterns (ATT&CK techniques) this graph supports: the type each one "
                        "starts from and its hops, each with the question it answers. Call it first to choose "
                        "the pattern for traverse."),
        "input_schema": {"type": "object", "additionalProperties": False, "required": [], "properties": {}},
    },
    {
        "name": "resolve_observable",
        "description": ("Turns the observable of an alert into graph entities. For an IP (type NetworkAddress) "
                        "returns the resources that had the address at the given time, with network and scope; "
                        "an IP can exist in more than one network. For other types returns the entity with that ID."),
        "input_schema": {
            "type": "object", "additionalProperties": False,
            "required": ["type", "value", "at", "network", "scope"],
            "properties": {
                "type": {"type": "string", "description": "Ontology type of the observable, e.g. NetworkAddress."},
                "value": {"type": "string", "description": "The value, e.g. 10.20.3.17."},
                "at": {"type": ["string", "null"], "description": "ISO 8601 instant of the alert; required for an IP."},
                "network": {"type": ["string", "null"], "description": "Network name that narrows an IP, or null."},
                "scope": {"type": ["string", "null"], "description": "Account or project that narrows an IP, or null."},
            },
        },
    },
    {
        "name": "traverse",
        "description": ("Runs an investigation pattern (an ATT&CK technique such as T1071) on the graph from the "
                        "given entity IDs and returns the hops in order, each with the entities reached. "
                        "Returns a traversal_id for search_facts."),
        "input_schema": {
            "type": "object", "additionalProperties": False, "required": ["pattern", "start", "at"],
            "properties": {
                "pattern": {"type": "string", "description": "Technique of the pattern, e.g. T1071."},
                "start": {"type": "array", "items": {"type": "string"},
                          "description": "IDs to start from: for an IP, the address id that resolve_observable "
                                         "returned (network/ip); otherwise the entity id."},
                "at": {"type": ["string", "null"], "description": "ISO 8601 instant; only relationships in force count."},
            },
        },
    },
    {
        "name": "search_facts",
        "description": ("Searches the findings, risks and incidents linked to the entities of a traversal, "
                        "grouped as the pattern defines. Open findings only."),
        "input_schema": {
            "type": "object", "additionalProperties": False, "required": ["pattern", "traversal_id"],
            "properties": {
                "pattern": {"type": "string", "description": "The same technique used in traverse."},
                "traversal_id": {"type": "string", "description": "ID returned by traverse."},
            },
        },
    },
]
TOOL_NAMES = [t["name"] for t in TOOL_SPECS]
_TRAVERSALS_LOCK = threading.Lock()


def spec(name):
    return next(t for t in TOOL_SPECS if t["name"] == name)


class ToolError(ValueError):
    """A tool call that cannot be answered; the message is meant for the agent."""


def check_arguments(name, args):
    """Refuses unknown tools, unknown fields and missing required fields (the schemas are closed)."""
    if name not in TOOL_NAMES:
        raise ToolError(f"unknown tool {name}")
    if not isinstance(args, dict):
        raise ToolError("arguments must be an object")
    schema = spec(name)["input_schema"]
    extra = sorted(set(args) - set(schema["properties"]))
    if extra:
        raise ToolError(f"unknown argument(s) for {name}: {', '.join(extra)}")
    missing = [k for k in schema["required"] if k not in args]
    if missing:
        raise ToolError(f"missing argument(s) for {name}: {', '.join(missing)}")


def fit(output, limit=None):
    """Halves the longest lists until the JSON fits the byte limit, and says so."""
    limit = limit or LIMITS["response_bytes"]
    if len(json.dumps(output, ensure_ascii=False, default=str).encode()) <= limit:
        return output

    def lists(node, path=()):
        if isinstance(node, list):
            yield path, node
            for i, item in enumerate(node):
                yield from lists(item, (*path, i))
        elif isinstance(node, dict):
            for k, v in node.items():
                yield from lists(v, (*path, k))

    while len(json.dumps(output, ensure_ascii=False, default=str).encode()) > limit:
        path, longest = max(lists(output), key=lambda pl: len(pl[1]), default=((), []))
        if len(longest) <= 1:
            break
        del longest[len(longest) // 2:]
        output.setdefault("cut_for_size", []).append("/".join(map(str, path)))
    return output


class Toolbox:
    """The read-only tools, with the proposal and the ontology fixed at creation."""

    def __init__(self, graph, facts, proposal=None, ontology=None, traversals=None):
        """traversals: a store shared by several toolboxes (the MCP server makes one per call)."""
        self.graph, self.facts = graph, facts
        self.proposal = proposal
        self.ontology = ontology
        self.model = validate.load_model(ontology)
        self.traversals = traversals if traversals is not None else OrderedDict()

    def run(self, name, args):
        check_arguments(name, args)
        return fit(getattr(self, name)(**args))

    def list_patterns(self):
        folder = Path(self.ontology) if self.ontology else validate.ROOT
        out = []
        for path in sorted((folder / "patterns").glob("*.yaml")):
            p = validate.load_pattern(path.stem, self.ontology)
            out.append({"technique": p["technique"], "name": p.get("name"), "scenario": p.get("scenario"),
                        "start_type": p.get("start_type"),
                        "hops": [{"hop": h["id"], "relationship": h["relationship"], "from": h["from"], "to": h["to"],
                                  "question": h.get("question")} for h in p["hops"]],
                        "fact_groups": [f["id"] for f in p.get("facts") or []]})
        return {"patterns": out}

    def resolve_observable(self, type, value, at=None, network=None, scope=None):
        rows = investigation.resolve_observable(self.graph, type, value, at, scope, network, self.proposal)
        return {"candidates": [{k: r.get(k) for k in ("id", "type", "name", "scope", "network", "address", "cloud")
                                if r.get(k) is not None} for r in rows]}

    def traverse(self, pattern, start, at=None):
        technique = pattern
        try:
            pattern = validate.load_pattern(technique, self.ontology)
        except FileNotFoundError as error:
            raise ToolError(f"no pattern {technique}; call list_patterns") from error
        result = investigation.traverse(self.graph, pattern, start, at, proposal=self.proposal)
        traversal_id = f"tr-{uuid.uuid4().hex[:12]}"
        with _TRAVERSALS_LOCK:
            self.traversals[traversal_id] = (technique, result)
            while len(self.traversals) > LIMITS["traversals"]:
                self.traversals.popitem(last=False)
        hops = []
        for hop in pattern["hops"]:
            rows = result.get(hop["id"], [])
            reached = [{"id": r["node"]["id"], "type": r["node"].get("type"), "name": r["node"].get("name"),
                        "from": r["from"], "source": (r["edge"] or {}).get("source")}
                       for r in rows[:LIMITS["nodes_per_hop"]]]
            entry = {"hop": hop["id"], "question": hop.get("question"), "relationship": hop["relationship"],
                     "reached": reached}
            if len(rows) > len(reached):
                entry.update(total=len(rows), omitted=len(rows) - len(reached))
            hops.append(entry)
        return {"traversal_id": traversal_id, "hops": hops}

    def search_facts(self, pattern, traversal_id):
        with _TRAVERSALS_LOCK:
            found_traversal = self.traversals.get(traversal_id)
        if found_traversal is None:
            raise ToolError(f"unknown traversal_id {traversal_id}; call traverse first")
        technique, result = found_traversal
        try:
            loaded = validate.load_pattern(pattern or technique, self.ontology)
        except FileNotFoundError as error:
            raise ToolError(f"no pattern {pattern}; call list_patterns") from error
        found, totals = investigation.search_facts_with_totals(self.facts, self.model, loaded, result,
                                                               proposal=self.proposal)
        out, truncated = {}, {}
        cap = LIMITS["facts_per_group"]
        for group, docs in found.items():
            out[group] = [summary(d) for d in docs[:cap]]
            total = max(totals.get(group, 0), len(docs))
            if total > len(out[group]):
                truncated[group] = {"total": total, "omitted": total - len(out[group])}
        if truncated:
            out["truncated"] = truncated
        return out


def summary(d):
    c = d.get("context") or {}
    vulnerability = d.get("vulnerability") or {}
    return {k: v for k, v in {
        "id": c.get("id"), "type": c.get("type"), "title": d.get("title"),
        "severity": vulnerability.get("severity") or d.get("severity"), "cve": vulnerability.get("id"),
        "state": c.get("state"), "public_exploit": c.get("public_exploit"),
        "fixed_in_version": c.get("fixed_in_version"), "target": (c.get("target") or {}).get("id"),
        "business_unit": c.get("business_unit"), "owner": c.get("owner"), "description": d.get("description"),
        "resolution": d.get("resolution")}.items() if v is not None}
