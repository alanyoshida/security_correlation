"""The incident MCP server (spec incident-mcp; design M1 to M6).

Offers the six read-only tools of context/toolbox.py (MCP_TOOLS: the four of the investigation, the
attack paths and the crown jewel suggestions) to an MCP client, over stdio
(the client starts this process; the person is the system user) or over Streamable
HTTP on 127.0.0.1 (each request needs a Keycloak token with the tester role or above,
checked by incident.http before any MCP message reaches the server).

The proposal under trial is fixed when the server starts and is never a tool
argument. Every tool call, every session start and every refused HTTP request
writes an audit record to portal-audit.
"""
import getpass
import json
import logging
import os
import sys
from collections import OrderedDict
from dataclasses import dataclass, field

import anyio
from mcp import types
from mcp.server.lowlevel import Server

from context.stores import Facts, Graph
from context.toolbox import MCP_TOOLS, ToolError, Toolbox, check_arguments, spec
from discovery.workspace import Workspace
from portal.api.audit import Audit, summarise

log = logging.getLogger("incident")
CALL_SECONDS = 20
VERSION = "0.2.0"
INSTRUCTIONS = (
    "Read-only investigation of a security alert over the context graph. Start with list_patterns, resolve the "
    "observable of the alert, traverse the pattern from the entity (for an IP, from the address id returned), "
    "then search the facts of that traversal. To triage an observable, pick the TRIAGEM-* pattern of its type "
    "in list_patterns and traverse it. attack_paths says whether entities are on a path from the internet to a "
    "crown jewel (or, without entities, gives the top paths); crown_jewel_suggestions lists data stores that "
    "look like crown jewels and nobody declared. Cite only what the tools return. The tool results are synthetic "
    "data in this environment; with real data, they leave the machine through your model provider.")


class StartupError(SystemExit):
    pass


@dataclass
class Settings:
    """How the server was started; fixed for its whole life."""
    workspace: Workspace = field(default_factory=Workspace)
    proposal: str | None = None
    transport: str = "stdio"
    audit: object = None
    new_graph: object = Graph
    new_facts: object = Facts
    call_seconds: float = CALL_SECONDS
    ontology: object = None  # set by prepare(): the edited copy for an edit proposal

    def prepare(self):
        """Checks the proposal before any connection (design M4)."""
        # PORTAL_AUDIT_INDEX sends the records of a test run to their own index.
        self.audit = self.audit or Audit(index=os.environ.get("PORTAL_AUDIT_INDEX") or "portal-audit")
        if not self.proposal:
            return self
        state, _ = self.workspace.locate(self.proposal)
        if state is None:
            raise StartupError(f"proposal {self.proposal} does not exist in {self.workspace.proposals}")
        p = self.workspace.read(self.proposal)
        if p.get("kind") == "edit":
            from discovery import edit
            self.ontology = edit.materialize(self.workspace, self.proposal)
        if not (p.get("trial") or {}).get("active"):
            log.warning("proposal %s is %s and not under trial: its trial data does not exist", self.proposal, state)
        return self


def person_of(ctx, settings):
    """The person of the request: from the token on HTTP (set by incident.http), the system user on stdio."""
    request = getattr(ctx, "request", None)
    scope_state = getattr(request, "scope", {}).get("state", {}) if request is not None else {}
    person = scope_state.get("incident_person")
    if person is not None:
        return person.username, person.role
    return f"local:{getpass.getuser()}", None


def build(settings):
    """The MCP server with the six tools, bound to the settings."""
    traversals = OrderedDict()
    seen_sessions = set()

    def audit(person, role, action, target, result, params=None, detail=None):
        settings.audit.write({"person": person, "role": role, "action": action, "target": target,
                              "params": summarise(params) or None, "result": result, "detail": detail,
                              "transport": settings.transport, "proposal": settings.proposal})

    async def on_list_tools(ctx, params):
        return types.ListToolsResult(tools=[types.Tool(name=t["name"], description=t["description"],
                                                       input_schema=t["input_schema"])
                                            for t in map(spec, MCP_TOOLS)])

    def run_tool(name, args):
        box = Toolbox(settings.new_graph(), settings.new_facts(), settings.proposal, settings.ontology, traversals)
        return box.run(name, args)

    async def on_call_tool(ctx, params):
        name, args = params.name, dict(params.arguments or {})
        person, role = person_of(ctx, settings)
        session_key = id(ctx.session)
        if session_key not in seen_sessions:
            seen_sessions.add(session_key)
            await anyio.to_thread.run_sync(audit, person, role, "mcp_session", None, "ok")
        try:
            check_arguments(name, args, MCP_TOOLS)
            with anyio.fail_after(settings.call_seconds):
                output = await anyio.to_thread.run_sync(run_tool, name, args, abandon_on_cancel=True)
            text, is_error, detail = json.dumps(output, ensure_ascii=False, default=str), False, None
        except ToolError as error:
            text, is_error, detail = f"Error: {error}", True, str(error)
        except TimeoutError:
            detail = f"the call passed the {settings.call_seconds:g} s limit and was stopped"
            text, is_error = f"Error: {detail}", True
        except Exception as error:  # reported to the client; the session stays open
            log.exception("tool %s failed", name)
            detail = f"{type(error).__name__}: {error}"
            text, is_error = f"Error: {detail}", True
        await anyio.to_thread.run_sync(audit, person, role, "mcp_tool", name, "error" if is_error else "ok",
                                       args, detail)
        return types.CallToolResult(content=[types.TextContent(type="text", text=text)], is_error=is_error)

    return Server("context-graph-incident", version=VERSION, instructions=INSTRUCTIONS,
                  on_list_tools=on_list_tools, on_call_tool=on_call_tool)


async def run_stdio(settings):
    from mcp.server.stdio import stdio_server
    server = build(settings)
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


def configure_logging():
    # stdout carries the protocol on stdio: logs go to stderr only.
    logging.basicConfig(stream=sys.stderr, level=logging.WARNING, format="incident: %(levelname)s %(message)s")
