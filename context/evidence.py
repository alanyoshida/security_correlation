"""What the tools returned in a run, so that what the model cites can be checked against it.

Shared by the triage assistant and the investigation agent: an ID the model cites, or asks to
show in a graph, counts only if some tool response of the run (or of the session) contained it.
"""
import json


def returned_values(tool_calls):
    """Every string a tool returned in the calls (the IDs the model may cite)."""
    out = set()

    def walk(node):
        if isinstance(node, str):
            out.add(node)
        elif isinstance(node, list):
            for item in node:
                walk(item)
        elif isinstance(node, dict):
            for value in node.values():
                walk(value)

    for call in tool_calls:
        if call.get("is_error") or call.get("output") in (None, "received", "waiting for the person"):
            continue
        try:
            walk(json.loads(call["output"]))
        except (TypeError, ValueError):
            continue
    return out
