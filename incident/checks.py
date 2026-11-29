"""Checks of the incident MCP server against the running services.

  .venv/bin/python -m incident.checks http          lists the tools over HTTP on 127.0.0.1:8020 with the
                                                    token of the tester test user (password read from .env,
                                                    never printed)
  .venv/bin/python -m incident.checks claude-code   the real client: Claude Code (claude -p) investigates the
                                                    IP scenario through this server over stdio, without and
                                                    with the proposal that recreates USES_IDENTITY (task 4.1)

The claude-code check loads the stores from the discovery evaluation copy and restores the
normal load at the end. It uses the Claude account of whoever runs it, and Claude Code sends
the tool results (synthetic data) to its model.
"""
import json
import sys

import anyio


def http(url="http://127.0.0.1:8020/mcp"):
    import httpx2
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    from context.stores import config
    from portal.keycloak.create_users import user_token

    token = user_token("tester", config()["PORTAL_TESTER_PASSWORD"])

    async def main():
        async with httpx2.AsyncClient(headers={"Authorization": f"Bearer {token}"}, timeout=30) as client:
            async with streamable_http_client(url, http_client=client) as (r, w, *_):
                async with ClientSession(r, w) as s:
                    info = await s.initialize()
                    tools = [t.name for t in (await s.list_tools()).tools]
                    res = await s.call_tool("list_patterns", {})
                    patterns = [p["technique"] for p in json.loads(res.content[0].text)["patterns"]]
                    return info.server_info.name, tools, patterns

    name, tools, patterns = anyio.run(main)
    print(f"server {name}; tools {tools}; patterns {patterns}")
    return 0 if tools and patterns else 1


QUESTION = ("Investigue este alerta e proponha um plano de remediação. Alerta: o endereço {ip} se comunicou com um "
            "destino suspeito em {at}, na rede {network}. Use só as ferramentas do servidor context-graph-incident "
            "e cite só o que elas devolverem.")
SERVER = "context-graph-incident"


def run_claude(question, env, workdir):
    """claude -p with only this server's tools; returns (answer, tool calls, result event)."""
    import os
    import subprocess
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    config = Path(workdir) / f"mcp-{env.get('INCIDENT_PROPOSAL') or 'none'}.json"
    config.write_text(json.dumps({"mcpServers": {SERVER: {
        # The client does not start the process in the project folder: PYTHONPATH finds the packages.
        "command": str(root / ".venv" / "bin" / "python"), "args": ["-m", "incident"],
        "env": {"PYTHONPATH": str(root), **env}}}}), encoding="utf-8")
    allowed = ",".join(f"mcp__{SERVER}__{name}" for name in
                       ("list_patterns", "resolve_observable", "traverse", "search_facts"))
    cmd = ["claude", "-p", question, "--mcp-config", str(config), "--strict-mcp-config", "--tools", "",
           "--allowedTools", allowed, "--output-format", "stream-json", "--verbose", "--no-session-persistence"]
    child_env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE_CODE_") and k != "CLAUDECODE"}
    r = subprocess.run(cmd, cwd=workdir, capture_output=True, text=True, timeout=900, env=child_env,
                       stdin=subprocess.DEVNULL)
    calls, result = [], None
    for line in r.stdout.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") == "assistant":
            for block in event.get("message", {}).get("content", []):
                if block.get("type") == "tool_use":
                    calls.append({"name": block["name"].split("__")[-1], "input": block.get("input")})
        elif event.get("type") == "result":
            result = event
    if result is None:
        raise RuntimeError(f"claude -p gave no result (exit {r.returncode}): {r.stderr[-800:]}")
    return result.get("result"), calls, result


def claude_code(out=None):
    import tempfile
    from pathlib import Path

    from context.load import load
    from context.stores import Facts, Graph
    from discovery import trial
    from discovery.discover import discover
    from discovery.evaluate import prepare_copy

    root = Path(__file__).resolve().parents[1]
    source = root / "data" / "synthetic"
    graph, facts = Graph(), Facts()
    answer_key = json.loads((source / "discovery_answer_key.json").read_text(encoding="utf-8"))
    scenario = json.loads((source / "scenario.json").read_text(encoding="utf-8"))
    e = scenario["expected"]
    question = QUESTION.format(ip=scenario["ip"], at=scenario["at"], network=e["network"])
    tmp = tempfile.TemporaryDirectory(prefix="incident-claude-")
    try:
        workspace = prepare_copy(Path(tmp.name) / "workspace", answer_key)
        assert load(source, graph, facts, workspace.ontology)["consistent"]
        _, generated = discover(workspace, graph, facts)
        inv = next(p["id"] for p in generated if p["source"] == "compute_inventory" and p["kind"] == "new_relationship")
        trial.prepare(inv, workspace, graph, facts, relationship_name="USES_IDENTITY")
        print(f"proposal under trial: {inv}")
        runs = {}
        for label, proposal in (("without", None), ("with", inv)):
            env = {"PORTAL_WORKSPACE": str(workspace.root), **({"INCIDENT_PROPOSAL": proposal} if proposal else {})}
            answer, calls, result = run_claude(question, env, tmp.name)
            identity = "api-checkout-role" in (answer or "")
            reach = [r for r in e["reach"] if r.rsplit(":", 1)[-1].rsplit("/", 1)[-1] in (answer or "")]
            runs[label] = {"proposal": proposal, "answer": answer, "tool_calls": calls, "identity": identity,
                           "reach": reach, "turns": result.get("num_turns"), "usage": result.get("usage"),
                           "cost_usd": result.get("total_cost_usd"), "seconds": round(result.get("duration_ms", 0) / 1000)}
            usage = result.get("usage") or {}
            print(f"\n=== {label} the proposal: {result.get('num_turns')} turns, {runs[label]['seconds']} s, "
                  f"tokens in {usage.get('input_tokens')} (+cache {usage.get('cache_read_input_tokens')}) "
                  f"out {usage.get('output_tokens')}, cost {result.get('total_cost_usd')}")
            print("tools:", ", ".join(c["name"] for c in calls))
            print("cites the identity:", identity, "| reach:", reach)
            print(answer)
        if out:
            Path(out).write_text(json.dumps({"question": question, "runs": runs}, ensure_ascii=False, indent=1),
                                 encoding="utf-8")
        ok = not runs["without"]["identity"] and runs["with"]["identity"] and len(runs["with"]["reach"]) >= 2
        print("\nonly the run with the proposal cites the identity and the reach:", ok)
        return 0 if ok else 1
    finally:
        assert load(source, graph, facts)["consistent"]
        tmp.cleanup()


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "http"
    if command == "claude-code":
        sys.exit(claude_code(sys.argv[2] if len(sys.argv) > 2 else None))
    sys.exit(http())
