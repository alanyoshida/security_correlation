"""The investigation tools as an agent sees them: one implementation for every agent.

Used by the test agent of the portal (portal/api/agent.py) and by the incident MCP
server (incident/). Each tool is described as data (name, description, JSON schema
that refuses unknown fields), so both expose exactly the same contract.

  list_patterns       the investigation patterns and what each one walks
  resolve_observable  the value of an alert -> graph entities (context.tools)
  traverse            a pattern from those entities, hop by hop
  search_facts        the findings, risks and incidents of a traversal

The MCP server also lists two tools of the attack paths (openspec/specs/incident-mcp):

  attack_paths             the paths from the internet to the crown jewels, through entities or the top ones
  crown_jewel_suggestions  data stores that look like crown jewels and nobody declared, with the signals

The pattern assistant of the portal (portal/api/assistants.py) also gets two tools that
the MCP server does not list (AUTHOR_SPECS):

  describe_ontology   the types and relationships of the ontology in force
  check_pattern       a draft pattern checked with the COGL checks and dry-run on a sample alert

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
        "description": ("Lists the investigation patterns this graph supports: ATT&CK techniques (such as T1071) "
                        "and triage patterns (such as TRIAGEM-IP) for when the attack type is not known yet. Each "
                        "comes with the type it starts from and its hops, each with the question it answers. Call it "
                        "first to choose the pattern for traverse."),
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
        "description": ("Runs an investigation pattern (an ATT&CK technique such as T1071, or a triage pattern "
                        "such as TRIAGEM-IP) on the graph from the "
                        "given entity IDs and returns the hops in order, each with the entities reached. "
                        "Returns a traversal_id for search_facts."),
        "input_schema": {
            "type": "object", "additionalProperties": False, "required": ["pattern", "start", "at"],
            "properties": {
                "pattern": {"type": "string", "description": "ID of the pattern, e.g. T1071 or TRIAGEM-IP."},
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
# The MCP server exposes these and the two tools of the attack paths below; the pattern assistant's stay out.
MCP_TOOLS = (*TOOL_NAMES, "attack_paths", "crown_jewel_suggestions")

# Tools of the pattern assistant of the portal (still read only).
AUTHOR_SPECS = [
    {
        "name": "describe_ontology",
        "description": ("Describes the ontology in force: each type with its parent, key and attributes, and each "
                        "relationship with the types it goes from and to and where it is stored (graph or facts). "
                        "Use it to write hops and fact groups that the ontology accepts."),
        "input_schema": {"type": "object", "additionalProperties": False, "required": [], "properties": {}},
    },
    {
        "name": "check_pattern",
        "description": ("Checks a draft investigation pattern (the YAML text of one patterns/<ID>.yaml file) with "
                        "the same COGL checks as the ontology folder, without saving anything. Returns the errors, "
                        "warnings, whether the ID is new or changes an existing pattern and, when there are no "
                        "errors, a dry run on the sample alert: how many entities each hop reached and how many "
                        "facts each group found, with up to 5 sample IDs each. Fix every error before submitting."),
        "input_schema": {
            "type": "object", "additionalProperties": False, "required": ["yaml"],
            "properties": {"yaml": {"type": "string", "description": "The full YAML text of the draft pattern."}},
        },
    },
]
# Tools of the attack paths: the triage assistant of the portal and the MCP server (read only). search_events
# serves the triage and the investigation agent, not the MCP server (openspec/changes/secops-events).
TRIAGE_SPECS = [
    {
        "name": "search_events",
        "description": ("Searches the security events (the events store: processes, connections, logins, resource "
                        "accesses), live in the events source, never copied. Give IDs of identities, credentials, "
                        "addresses or resources that the tools already returned in this conversation, and a window "
                        "of at most 7 days; an event comes back when one of them is the principal (who acted) or "
                        "the target. Returns the events in time order, each with id, type, time, principal, target "
                        "and a one-line summary, with 'total' (all matching events), 'returned' and 'omitted', and "
                        "the source (synthetic or secops). The activity section of the pattern says what to look "
                        "for. Cite the events by their IDs. If the source is not configured, the error says so: "
                        "report the events as unavailable data, not as a missing model."),
        "input_schema": {
            "type": "object", "additionalProperties": False,
            "required": ["entity_ids", "start", "end", "event_types", "size"],
            "properties": {
                "entity_ids": {"type": "array", "items": {"type": "string"},
                               "description": ("1 to 10 IDs seen in this conversation (identity, credential, "
                                               "address, resource).")},
                "start": {"type": "string", "description": "Start of the window, ISO 8601, such as 2026-11-20T01:00:00Z."},
                "end": {"type": "string", "description": "End of the window, ISO 8601; at most 7 days after start."},
                "event_types": {"type": ["array", "null"], "items": {"type": "string", "enum": [
                    "PROCESS_LAUNCH", "NETWORK_CONNECTION", "NETWORK_HTTP", "FILE_CREATION", "USER_LOGIN",
                    "USER_LOGOUT", "USER_RESOURCE_ACCESS", "USER_CHANGE_PERMISSIONS", "RESOURCE_CREATION",
                    "RESOURCE_DELETION"]}, "description": "Event types to keep, or null for all."},
                "size": {"type": "integer", "description": "Events to return, 1 to 50."},
            },
        },
    },
    {
        "name": "attack_paths",
        "description": ("Returns the attack paths from the internet to the crown jewels (what the organization most "
                        "needs to protect) that pass through any of the given entity IDs (or, with entity_ids null, "
                        "the top ones), at the given time, ordered by priority, at most 10 with the total. Each path "
                        "lists its steps, the findings that make it exploitable and the factors of its priority. A path marked lateral goes from the exposed resource to another "
                        "internal resource it talked to on the network (a CONNECTS_TO step, with the port) and follows "
                        "that resource's identity. Use it to say whether the alert's resource or identity is on a "
                        "path to a crown jewel."),
        "input_schema": {
            "type": "object", "additionalProperties": False, "required": ["entity_ids", "at"],
            "properties": {
                "entity_ids": {"type": ["array", "null"], "items": {"type": "string"},
                               "description": ("IDs of resources or identities, e.g. from resolve_observable or "
                                               "traverse; null for the top paths.")},
                "at": {"type": ["string", "null"], "description": "ISO 8601 instant; only edges in force count."},
                "crown_jewel": {"type": ["string", "null"],
                                "description": "ID of a crown jewel declaration, e.g. dados-de-cartao, to keep only its paths."},
            },
        },
    },
    {
        "name": "crown_jewel_suggestions",
        "description": ("Returns the databases and buckets that no crown jewel designates and that look like one, at "
                        "the given time, from more signals to fewer, with the total. The signals are counted, not "
                        "weighted, each with its evidence: classification (data_classification restricted, "
                        "confidential or pii), business_risk (an open high or critical risk of the business unit or "
                        "of the store), writers (identities with write access), observed_use (identities that "
                        "accessed it, or denied attempts, in 30 days) and name (words such as pagamento or backup). "
                        "Nothing is declared: a person decides, through an edit proposal in the portal."),
        "input_schema": {
            "type": "object", "additionalProperties": False, "required": ["at", "limit"],
            "properties": {
                "at": {"type": ["string", "null"], "description": "ISO 8601 instant; null for now."},
                "limit": {"type": ["integer", "null"], "description": "Candidates to return, 1 to 20 (10 when null)."},
            },
        },
    },
]
# Tools of the investigation agent of the portal (read only; not in the MCP server).
INVESTIGATION_SPECS = [
    {
        "name": "run_cypher",
        "description": ("Runs a read-only Cypher query on the graph (Neo4j). Entities have the label Entity plus "
                        "their type and its ancestors (e.g. :Entity:Workload:Compute:Resource), the property id "
                        "and name; relationships carry source, since and until. Writes, LOAD CSV, admin "
                        "commands and procedures other than db.labels, db.relationshipTypes and "
                        "db.schema.visualization are refused. At most 200 rows come back; when the result is "
                        "cut, 'total' (or 'total_at_least') says how many there are. Return nodes and "
                        "relationships (not only their properties) so that they can be shown in a graph. Free "
                        "Cypher sees the raw graph, including edges under trial (load_state)."),
        "input_schema": {
            "type": "object", "additionalProperties": False, "required": ["query"],
            "properties": {"query": {"type": "string", "description": "The Cypher query."}},
        },
    },
    {
        "name": "search_facts_query",
        "description": ("Searches the fact indices in Elasticsearch (findings, incidents, risks, flows, data_access, api_calls) with a closed "
                        "subset of the query language: bool, term, terms, range, match, exists, ids, match_all; "
                        "aggregations terms, date_histogram, cardinality, value_count, min, max, missing. Useful fields: "
                        "context.id, context.type, context.state (open, fixed), context.target.id, "
                        "context.target.type, context.business_unit, context.owner, context.public_exploit, "
                        "vulnerability.severity, vulnerability.id, title, @timestamp; in flows also flow.src_ip, "
                        "flow.dst_ip, flow.dst_port, flow.protocol, flow.bytes, flow.start, flow.end, flow.network and "
                        "destination.id (a resource, or external:<ip>); in data_access (reads, writes, deletes and lists in "
                        "buckets and databases) context.target.id is the data store, context.actor.id the identity "
                        "that acted, data_access.operation (read, write, delete, list), data_access.action (the "
                        "source's action, such as DeleteObject), data_access.object, data_access.outcome (success, or "
                        "failure for a denied attempt such as AccessDenied, with data_access.error; a document "
                        "without it is an access that happened), source.ip, user_agent.original; in api_calls (management calls to the "
                        "cloud: assume a role, create a key, change a policy) context.actor.id is the identity that "
                        "called, context.target.id what it acted on (when the log names it), api_call.action (such "
                        "as AssumeRole), api_call.service, api_call.outcome (success or failure), api_call.error, "
                        "api_call.resource, source.ip. At most 50 documents and "
                        "50 buckets; 'total' is the real number of matching documents, and 'other' in a terms "
                        "aggregation counts the documents outside the returned buckets."),
        "input_schema": {
            "type": "object", "additionalProperties": False, "required": ["index", "query", "aggs", "size"],
            "properties": {
                "index": {"type": "string", "enum": ["findings", "incidents", "risks", "flows", "data_access", "api_calls", "config_changes"]},
                "query": {"type": ["object", "null"], "description": "The query, or null for all documents."},
                "aggs": {"type": ["object", "null"], "description": "Named aggregations, or null."},
                "size": {"type": "integer", "description": "Documents to return, 0 to 50."},
            },
        },
    },
    {
        "name": "show_graph",
        "description": ("Shows, with the answer, a graph of the entities and facts (finding, incident, risk IDs) "
                        "that answer the question. Give only IDs that the tools returned in this conversation; "
                        "the portal builds the graph from the databases, adds the edges between those "
                        "entities and links each fact to its targets. At most 150 nodes. Returns how many nodes "
                        "and edges went in and the IDs refused."),
        "input_schema": {
            "type": "object", "additionalProperties": False, "required": ["title", "ids"],
            "properties": {
                "title": {"type": "string", "description": "What the graph shows, in the language of the question."},
                "ids": {"type": "array", "items": {"type": "string"}, "description": "Entity and fact IDs."},
            },
        },
    },
]
CYPHER_ROWS = 200
GRAPH_NODES = 150
ALL_SPECS = TOOL_SPECS + AUTHOR_SPECS + TRIAGE_SPECS + INVESTIGATION_SPECS
ALL_NAMES = [t["name"] for t in ALL_SPECS]
MAX_DRAFT_CHARS = 50_000
MAX_TRIAL_HOPS = 40
MAX_TRIAL_DEPTH = 6
SAMPLE_IDS = 5
_TRAVERSALS_LOCK = threading.Lock()


def spec(name):
    return next(t for t in ALL_SPECS if t["name"] == name)


class ToolError(ValueError):
    """A tool call that cannot be answered; the message is meant for the agent."""


def check_arguments(name, args, allowed=None):
    """Refuses unknown tools, unknown fields and missing required fields (the schemas are closed).

    allowed: the tool names accepted here; by default the four of the MCP server.
    """
    if name not in (allowed if allowed is not None else TOOL_NAMES):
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

    def __init__(self, graph, facts, proposal=None, ontology=None, traversals=None, sample=None,
                 cypher_driver=None, at=None, seen=None):
        """traversals: a store shared by several toolboxes (the MCP server makes one per call).

        sample: the alert check_pattern dry-runs on ({type, value, at, network, scope}), fixed by the server.
        cypher_driver: the neo4j driver run_cypher uses (read sessions). at: the instant of an investigation
        session (show_graph keeps the edges in force then). seen: the values the tools returned in the
        session so far (show_graph refuses the others); graphs: what show_graph built in this run.
        """
        self.graph, self.facts = graph, facts
        self.proposal = proposal
        self.ontology = ontology
        self.model = validate.load_model(ontology)
        self.traversals = traversals if traversals is not None else OrderedDict()
        self.sample = sample
        self.cypher_driver, self.at = cypher_driver, at
        self.seen = seen if seen is not None else set()
        self.graphs = []

    def run(self, name, args):
        check_arguments(name, args, ALL_NAMES)
        out = fit(getattr(self, name)(**args))
        if name != "show_graph":  # show_graph echoes the IDs it refused: they prove nothing
            from context.evidence import returned_values
            self.seen.update(returned_values([{"output": json.dumps(out, default=str), "is_error": False}]))
        return out

    def folder(self):
        return Path(self.ontology) if self.ontology else validate.ROOT

    def attack_paths(self, entity_ids, at=None, crown_jewel=None):
        """The attack paths through the entities (or the top ones), compact for the agent (at most 10, with the total)."""
        from context import attack_paths as paths
        if entity_ids is not None and (not isinstance(entity_ids, list) or not entity_ids or len(entity_ids) > 50):
            raise ToolError("entity_ids must be a list of 1 to 50 IDs, or null for the top paths")
        if crown_jewel is not None and not isinstance(crown_jewel, str):
            raise ToolError("crown_jewel must be the ID of a declaration, or null")
        r = paths.attack_paths(self.graph, self.facts, at, self.proposal, ontology=self.ontology,
                               base_ontology=self.ontology, crown_jewel=crown_jewel, through=entity_ids, limit=10)
        if crown_jewel is not None and crown_jewel not in {j["id"] for j in r["crown_jewels"]}:
            raise ToolError(f"no crown jewel {crown_jewel}; declared: {', '.join(sorted(j['id'] for j in r['crown_jewels']))}")
        return {"total": r["total"], "omitted": r["omitted"], "paths": [compact_path(p) for p in r["paths"]]}

    def crown_jewel_suggestions(self, at=None, limit=None):
        """The crown jewel candidates with their signals (at most 20, with the total), without the draft."""
        from context import crown_jewel_suggestions as suggestions
        limit = 10 if limit is None else limit
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 20:
            raise ToolError("limit must be an integer from 1 to 20, or null")
        try:
            return suggestions.suggest(self.graph, self.facts, at=at, limit=limit, proposal=self.proposal,
                                       ontology=self.ontology)
        except ValueError as error:
            raise ToolError(str(error)) from error

    def run_cypher(self, query):
        """A read-only Cypher query: rows, the graph of the result and, when cut, the total."""
        from neo4j.exceptions import ClientError, Neo4jError
        from context import readonly_cypher as cy
        if not isinstance(query, str) or not query.strip() or len(query) > 5000:
            raise ToolError("the query must be a text of 1 to 5000 characters")
        if self.cypher_driver is None:
            raise ToolError("Cypher is not available here")
        refusal = cy.screen_query(query)
        if refusal:
            raise ToolError(refusal)
        from context.ontology_guide import relationship_names, type_names
        wrong = cy.check_names(query, type_names(self.model), relationship_names(self.model))
        if wrong:  # a wrong name would only return nothing: say so before running
            raise ToolError("; ".join(wrong) + ". Use the names of the ontology guide.")
        try:
            columns, records = cy.run_read_only(self.cypher_driver, query, CYPHER_ROWS)
        except ClientError as error:
            if error.code == "Neo.ClientError.Statement.AccessMode":
                raise ToolError("only read queries are allowed; this query writes to the graph") from error
            if "TransactionTimedOut" in (error.code or ""):
                raise ToolError(f"the query passed the {cy.TIMEOUT_SECONDS} s limit; narrow it") from error
            raise ToolError(error.message or str(error)) from error
        except Neo4jError as error:
            raise ToolError(f"graph database error: {error}") from error
        truncated = len(records) > CYPHER_ROWS
        counted = cy.count_rows(self.cypher_driver, query, CYPHER_ROWS) if truncated else {"total": len(records)}
        graph = {"nodes": {}, "edges": {}}
        rows = [[cy.to_json(record[c], graph) for c in columns] for record in records[:CYPHER_ROWS]]
        return {"columns": columns, "rows": rows, "returned": len(rows), "truncated": truncated, **counted,
                "graph": {"nodes": [{k: n[k] for k in ("id", "type", "name")} for n in graph["nodes"].values()],
                          "edges": [{k: e.get(k) for k in ("relationship", "from", "to", "source", "since", "until",
                                                           "load_state") if e.get(k) is not None}
                                    for e in graph["edges"].values()]}}

    def search_events(self, entity_ids, start, end, event_types=None, size=20):
        """The security events of entities seen in the session, in a window (openspec/changes/secops-events)."""
        from context import events
        if not isinstance(entity_ids, list) or not entity_ids or len(entity_ids) > 10:
            raise ToolError("entity_ids must be a list of 1 to 10 IDs")
        if not isinstance(size, int) or isinstance(size, bool) or not 1 <= size <= events.MAX_SIZE:
            raise ToolError(f"size must be from 1 to {events.MAX_SIZE}")
        unknown = sorted(set(event_types or ()) - set(events.EVENT_TYPES))
        if unknown:
            raise ToolError(f"unknown event type(s): {', '.join(unknown)}")
        wanted = list(dict.fromkeys(entity_ids))
        refused = [i for i in wanted if i not in self.seen]
        if refused:
            raise ToolError(f"IDs not returned by any tool in this conversation: {', '.join(refused)}")
        try:
            events.check_window(start, end)
            selectors = events.selectors(self.graph, self.model, wanted)
            source = events.source()
            r = source.search(selectors, start, end, event_types or None, size)
        except (events.EventsError, events.EventsUnavailable) as error:
            raise ToolError(str(error)) from error
        self.seen.update(e["id"] for e in r["events"])
        return {"source": source.name, "total": r["total"], "returned": len(r["events"]),
                "omitted": max(0, r["total"] - len(r["events"])), "events": r["events"]}

    def search_facts_query(self, index, query=None, aggs=None, size=10):
        """A search in a fact index with the closed subset of context/facts_query.py."""
        from context import facts_query as fq
        from context.load import FACT_ROOTS
        indices = {self.model.index_of(t) for t in FACT_ROOTS}
        if index not in indices:
            raise ToolError(f"index must be one of {', '.join(sorted(indices))}")
        try:
            fq.check(query, aggs, size)
        except fq.QueryRefused as error:
            raise ToolError(f"refused: {error}") from error
        wrong = fq.check_fields(query, aggs, self.index_fields(index))
        if wrong:
            raise ToolError("refused: " + "; ".join(wrong))
        body = {"size": size, "track_total_hits": True, "timeout": "5s", "query": query or {"match_all": {}}}
        if aggs:
            body["aggs"] = aggs
        try:
            r = self.facts.search(index, body)
        except Exception as error:
            raise ToolError(f"Elasticsearch refused the search: {str(error)[:500]}") from error
        hits = r["hits"]["hits"]
        total = r["hits"]["total"]["value"]
        return {"total": total, "returned": len(hits), "omitted": max(0, total - len(hits)),
                "documents": [summary(h["_source"]) for h in hits],
                **({"aggregations": fq.buckets_view(r.get("aggregations"))} if aggs else {})}

    def index_fields(self, index):
        """{field: type} of the fact index mapping, read once per toolbox."""
        from context import facts_query as fq
        cache = self.__dict__.setdefault("_index_fields", {})
        if index not in cache:
            try:
                cache[index] = fq.mapping_fields(self.facts.call("GET", f"{index}/_mapping"))
            except Exception as error:
                raise ToolError(f"cannot read the mapping of {index}: {str(error)[:200]}") from error
        return cache[index]

    def show_graph(self, title, ids):
        """Builds a graph from the databases for the given IDs (only those the session saw)."""
        from context.tools import VALID_AT, visible
        if not isinstance(ids, list) or not ids:
            raise ToolError("ids must be a non-empty list")
        wanted = list(dict.fromkeys(i for i in ids if isinstance(i, str)))
        refused = [i for i in wanted if i not in self.seen]
        accepted = [i for i in wanted if i in self.seen]
        omitted = max(0, len(accepted) - GRAPH_NODES)
        accepted = accepted[:GRAPH_NODES]
        nodes, edges = {}, []
        for r in self.graph.cypher("MATCH (n:Entity) WHERE n.id IN $ids RETURN n", ids=accepted):
            n = r["n"]
            nodes[n["id"]] = {"id": n["id"], "type": n.get("type"), "name": n.get("name")}
        when = f"AND {VALID_AT}" if self.at else ""
        for r in self.graph.cypher(
                f"MATCH (a:Entity)-[r]->(b:Entity) WHERE a.id IN $ids AND b.id IN $ids AND {visible()} {when} "
                "RETURN a.id AS from, type(r) AS relationship, b.id AS to, properties(r) AS edge",
                ids=list(nodes), at=self.at, proposal=self.proposal):
            e = r["edge"] or {}
            edges.append({"from": r["from"], "to": r["to"], "relationship": r["relationship"],
                          **{k: e[k] for k in ("source", "since", "until", "level", "load_state", "opened_by", "port")
                             if e.get(k) is not None}})
        fact_ids = [i for i in accepted if i not in nodes]
        relation = {"Finding": "AFFECTS", "Incident": "INVOLVES", "Risk": "REFERS_TO", "NetworkFlow": "FLOWS_FROM"}
        for root, rel in relation.items():
            if not fact_ids:
                break
            index = self.model.index_of(root)
            hits = self.facts.search(index, {"size": len(fact_ids), "query": {"terms": {"context.id": fact_ids}}})
            for h in hits["hits"]["hits"]:
                d = h["_source"]
                c = d.get("context") or {}
                severity = (d.get("vulnerability") or {}).get("severity") or d.get("severity")
                nodes[c["id"]] = {"id": c["id"], "type": c.get("type") or root, "name": d.get("title") or c["id"],
                                  "fact": True, "severity": severity, "state": c.get("state")}
                targets = c.get("target") or {}
                for target in (targets.get("id") if isinstance(targets.get("id"), list) else [targets.get("id")]):
                    if not target:
                        continue
                    if target not in nodes:
                        found = self.graph.cypher("MATCH (n:Entity {id: $id}) RETURN n", id=target)
                        if found:
                            n = found[0]["n"]
                            nodes[target] = {"id": target, "type": n.get("type"), "name": n.get("name")}
                    if target in nodes:
                        edges.append({"from": c["id"], "to": target, "relationship": rel, "fact": True})
            fact_ids = [i for i in fact_ids if i not in nodes]
        not_found = [i for i in accepted if i not in nodes]
        graph = {"title": title, "nodes": list(nodes.values()), "edges": edges, "refused": refused,
                 "not_found": not_found, "omitted": omitted}
        self.graphs.append(graph)
        return {"title": title, "nodes": len(graph["nodes"]), "edges": len(edges), "refused": refused,
                "not_found": not_found, "omitted": omitted}

    def describe_ontology(self):
        m = self.model
        types = [{k: v for k, v in {
            "name": t.name, "parent": t.parent, "abstract": t.abstract or None, "storage": t.storage, "key": t.key,
            "attributes": sorted(t.attributes) or None,
            "description": (t.description or "").strip().split("\n")[0] or None}.items() if v is not None}
            for t in m.types.values()]
        relationships = [{k: v for k, v in {
            "name": r.name, "from": list(r.sources), "to": list(r.targets), "storage": r.storage,
            "transitive": r.transitive or None,
            "description": (r.description or "").strip().split("\n")[0] or None}.items() if v is not None}
            for r in m.relationships.values()]
        from cogl import checks
        return {"version": m.version, "types": types, "relationships": relationships,
                "pattern_id": {"regex": checks.PATTERN_ID, "max_length": checks.PATTERN_ID_MAX,
                               "file": "patterns/<technique>.yaml"}}

    def check_pattern(self, yaml):
        """Checks a draft pattern and dry-runs it on the sample alert. Writes nothing."""
        from cogl import checks, language
        if not isinstance(yaml, str) or len(yaml) > MAX_DRAFT_CHARS:
            raise ToolError(f"the draft must be a text of at most {MAX_DRAFT_CHARS} characters")
        out = {"technique": None, "status": None, "errors": [], "warnings": [], "trial": None}
        try:
            data = language.load_yaml(yaml)
        except language.LanguageError as error:
            out["errors"] = [str(e) for e in error.errors]
            return out
        if not isinstance(data, dict):
            out["errors"] = ["the draft must be a YAML mapping with technique, start_type, hops and facts"]
            return out
        technique = data.get("technique")
        if not checks.valid_pattern_id(technique):
            out["errors"] = [f"technique {technique!r} is not a valid pattern id: it must match "
                             f"{checks.PATTERN_ID} and have at most {checks.PATTERN_ID_MAX} characters"]
            return out
        out["technique"] = technique
        out["status"] = "changes_existing" if (self.folder() / "patterns" / f"{technique}.yaml").exists() else "new"
        out["errors"] = [str(e) for e in checks.validate_pattern(self.model, data, f"{technique}.yaml")]
        if out["errors"]:
            return out
        out["warnings"] = [f"{technique}.yaml: hop {h['id']} has no question" for h in data["hops"]
                           if not h.get("question")]
        if not data.get("name"):
            out["warnings"].append(f"{technique}.yaml: the pattern has no name")
        out["trial"] = self.trial(data)
        return out

    def trial(self, pattern):
        """Dry run of a valid pattern on the sample alert: counts and sample IDs per hop and per fact group."""
        hops = pattern["hops"]
        deep = [h["id"] for h in hops if (h.get("max_depth") or 1) > MAX_TRIAL_DEPTH]
        if len(hops) > MAX_TRIAL_HOPS:
            return {"skipped": f"the draft has {len(hops)} hops; the dry run takes at most {MAX_TRIAL_HOPS}"}
        if deep:
            return {"skipped": f"max_depth above {MAX_TRIAL_DEPTH} in hop(s) {', '.join(deep)}; lower it to dry run"}
        s = self.sample
        if not s:
            return {"skipped": "no sample alert was given"}
        candidates = self.resolve_observable(s["type"], s["value"], s.get("at"), s.get("network"),
                                             s.get("scope"))["candidates"]
        if not candidates:
            return {"sample": s, "candidates": 0, "skipped": "the sample alert resolves to no entity"}
        by_address = pattern["start_type"] == "NetworkAddress"
        start = sorted({c["address"] if by_address and c.get("address") else c["id"] for c in candidates})
        result = investigation.traverse(self.graph, pattern, start, s.get("at"), proposal=self.proposal)
        found, totals = investigation.search_facts_with_totals(self.facts, self.model, pattern, result,
                                                               limit=SAMPLE_IDS, proposal=self.proposal,
                                                               at=s.get("at"))
        return {"sample": s, "candidates": len(candidates), "start": start,
                "hops": [{"hop": h["id"], "reached": len(result.get(h["id"], [])),
                          "sample_ids": [r["node"]["id"] for r in result.get(h["id"], [])[:SAMPLE_IDS]]}
                         for h in hops],
                "facts": [{"group": g, "total": max(totals.get(g, 0), len(docs)),
                           "sample_ids": [(d.get("context") or {}).get("id") for d in docs[:SAMPLE_IDS]]}
                          for g, docs in found.items()]}

    def list_patterns(self):
        folder = self.folder()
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
            self.traversals[traversal_id] = (technique, result, at)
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
        technique, result, at = found_traversal
        try:
            loaded = validate.load_pattern(pattern or technique, self.ontology)
        except FileNotFoundError as error:
            raise ToolError(f"no pattern {pattern}; call list_patterns") from error
        found, totals = investigation.search_facts_with_totals(self.facts, self.model, loaded, result,
                                                               proposal=self.proposal, at=at)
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


def compact_path(p):
    """An attack path as the agent and the triage report see it."""
    return {"priority": p["priority"], "potential": p["potential"], "lateral": p.get("lateral", False),
            "factors": p["factors"], "crown_jewel": p["crown_jewel"]["name"],
            "steps": [{"id": s["node"]["id"], "name": s["node"].get("name"), "type": s["node"]["type"],
                       **({"via": s["edge"]["relationship"]} if s["edge"] else {}),
                       **({"opened_by": s["edge"]["opened_by"]} if s["edge"] and s["edge"].get("opened_by") else {}),
                       **({"level": s["edge"]["level"]} if s["edge"] and s["edge"].get("level") else {}),
                       **({"port": s["edge"]["port"]} if s["edge"] and s["edge"]["relationship"] == "CONNECTS_TO"
                          and s["edge"].get("port") else {})}
                      for s in p["steps"]],
            "exploitable_by": [{"id": f["id"], "severity": f["severity"], "public_exploit": f["public_exploit"]}
                               for f in p["exploitable_by"]],
            **({"lateral_exploitable_by": [{"id": f["id"], "severity": f["severity"], "public_exploit": f["public_exploit"]}
                                           for f in p["lateral_exploitable_by"]]} if p.get("lateral") else {})}


def summary(d):
    c = d.get("context") or {}
    vulnerability = d.get("vulnerability") or {}
    return {k: v for k, v in {
        "id": c.get("id"), "type": c.get("type"), "title": d.get("title"),
        "severity": vulnerability.get("severity") or d.get("severity"), "cve": vulnerability.get("id"),
        "state": c.get("state"), "public_exploit": c.get("public_exploit"),
        "fixed_in_version": c.get("fixed_in_version"), "target": (c.get("target") or {}).get("id"),
        "business_unit": c.get("business_unit"), "owner": c.get("owner"), "description": d.get("description"),
        "resolution": d.get("resolution"),
        **({"flow": {k: d["flow"].get(k) for k in ("network", "src_ip", "dst_ip", "dst_port", "protocol", "bytes",
                                                    "start", "end")},
            "destination": (d.get("destination") or {}).get("id")} if d.get("flow") else {}),
        # A configuration change: what changed and when (openspec/changes/resource-config).
        **({"at": d.get("@timestamp"), "change": d["change"]} if d.get("change") else {})}.items() if v is not None}
