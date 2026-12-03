"""Runs the real triage assistant for a credential and an image of the scenario (more-triage-patterns, task 3.3).

For each alert: the pattern the server picks, the first traversal of the run, the hypotheses and whether
the report cites only IDs that the tools returned (unverified_count). Nothing is written to the stores;
the runs are kept in memory.

Sends the tool results (synthetic data) to the Anthropic API: needs ANTHROPIC_API_KEY in .env.

Usage:
  .venv/bin/python -m portal.checks.triage_types [--out result.json]
"""
import argparse
import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
ALERTS = {
    "credential": ("Credential", "A chave de acesso foi usada de um endereço que nunca a usou, fora do horário comercial."),
    "image": ("Image", "O scanner do registro marcou a imagem com uma vulnerabilidade crítica com exploit público."),
}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", help="JSON file for the full result (reports, tool calls, usage)")
    args = parser.parse_args(argv)

    from context.stores import Facts, Graph
    from context.toolbox import Toolbox
    from discovery.workspace import Workspace
    from portal.api import agent, assistants
    from portal.api.results import MemoryResults

    s = agent.settings()
    if not s["enabled"]:
        print(f"agent off: {s['reason']}", file=sys.stderr)
        return 2
    client = agent.default_client(s["key"])
    scenario = json.loads((ROOT / "data" / "synthetic" / "scenario.json").read_text(encoding="utf-8"))
    state = SimpleNamespace(results=MemoryResults(), workspace=Workspace())
    out = {}
    for key, (type_, description) in ALERTS.items():
        toolbox = Toolbox(Graph(), Facts(), None, state.workspace.ontology)
        patterns = toolbox.list_patterns()["patterns"]
        technique = assistants.triage_pattern(patterns, type_, toolbox.model)
        alert = {"type": type_, "value": scenario["triages"][key]["start"], "at": scenario["at"],
                 "network": None, "scope": None}
        r = assistants.triage_work(state, toolbox, client, s["model"], alert, description, technique, patterns,
                                   "check", f"check-{key}")
        report = r["report"] or {}
        first = next((c["input"].get("pattern") for c in r["tool_calls"] if c["name"] == "traverse"), None)
        out[key] = {k: v for k, v in r.items() if k != "raw_tool_calls"}
        print(f"\n=== {key}: {technique}, {r['status']} ({r['stop']}), {r['rounds']} rounds, {r['seconds']} s, "
              f"tokens in {r['usage']['input_tokens']} out {r['usage']['output_tokens']}")
        print("first traversal:", first)
        print("tools:", ", ".join(f"{c['round']}.{c['name']}" + ("!" if c.get("is_error") else "")
                                  for c in r["tool_calls"]))
        print("unverified IDs:", report.get("unverified_count"))
        for h in report.get("hypotheses") or []:
            print(f"- {h.get('technique') or h.get('label')} ({h.get('confidence')}): next {h.get('next_pattern')}, "
                  f"unverified {h.get('unverified_ids')}")
        print("gaps:", [(g["kind"], g.get("hop")) for g in report.get("gaps") or []])
        print("attack paths through the alert:", (report.get("attack_paths") or {}).get("total"))
        print(report.get("context", "")[:1200])
    if args.out:
        Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
