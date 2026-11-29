"""Runs the real agent on the IP scenario, without and with the proposal that recreates USES_IDENTITY (task 5.5).

Loads the stores from the discovery evaluation copy (USES_IDENTITY removed), puts the
rediscovered relationship under trial, and asks Claude the case question twice, with the
proposal fixed by the server in the second run. Restores the normal load at the end.

Sends the tool results (synthetic data) to the Anthropic API: needs ANTHROPIC_API_KEY in .env.

Usage:
  .venv/bin/python -m portal.checks.agent_ip_scenario [--out result.json]
"""
import argparse
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
QUESTION = ("Qual o plano de remediação para este alerta?\n\nAlerta: o endereço {ip} se comunicou com um destino "
            "suspeito em {at}, na rede {network}. Padrão de investigação: T1071.")


def mentions(answer, ids):
    return {i: (i in (answer or "") or i.rsplit("/", 1)[-1].rsplit(":", 1)[-1] in (answer or "")) for i in ids}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", help="JSON file for the full result (answers, tool calls, usage)")
    args = parser.parse_args(argv)

    from context.load import load
    from context.stores import Facts, Graph
    from discovery import trial
    from discovery.discover import discover
    from discovery.evaluate import prepare_copy
    from portal.api import agent

    s = agent.settings()
    if not s["enabled"]:
        print(f"agent off: {s['reason']}", file=sys.stderr)
        return 2
    client = agent.default_client(s["key"])
    source = ROOT / "data" / "synthetic"
    graph, facts = Graph(), Facts()
    answer_key = json.loads((source / "discovery_answer_key.json").read_text(encoding="utf-8"))
    scenario = json.loads((source / "scenario.json").read_text(encoding="utf-8"))
    e = scenario["expected"]
    question = QUESTION.format(ip=scenario["ip"], at=scenario["at"], network=e["network"])
    tmp = tempfile.TemporaryDirectory(prefix="agent-ip-")
    try:
        workspace = prepare_copy(Path(tmp.name) / "workspace", answer_key)
        assert load(source, graph, facts, workspace.ontology)["consistent"]
        _, generated = discover(workspace, graph, facts)
        inv = next(p["id"] for p in generated if p["source"] == "compute_inventory" and p["kind"] == "new_relationship")
        trial.prepare(inv, workspace, graph, facts, relationship_name="USES_IDENTITY")
        print(f"model {s['model']}; proposal under trial {inv}")
        runs = {}
        for label, proposal in (("without", None), ("with", inv)):
            box = agent.Toolbox(Graph(), Facts(), proposal)
            r = agent.run_agent(question, box, client, model=s["model"])
            seen = mentions(r["answer"], [e["identity"], *e["reach"]])
            runs[label] = {**r, "proposal": proposal, "mentions": seen}
            print(f"\n=== {label} the proposal: {r['stop']}, {r['rounds']} rounds, {r['seconds']} s, "
                  f"tokens in {r['usage']['input_tokens']} out {r['usage']['output_tokens']}")
            print("tools:", ", ".join(f"{c['round']}.{c['name']}" + ("!" if c["is_error"] else "") for c in r["tool_calls"]))
            print("mentions identity:", seen[e["identity"]], "| reach:", [k for k in e["reach"] if seen[k]])
            print(r["answer"])
        if args.out:
            Path(args.out).write_text(json.dumps({"question": question, "model": s["model"], "runs": runs},
                                                 ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        ok = (not runs["without"]["mentions"][e["identity"]] and runs["with"]["mentions"][e["identity"]]
              and any(runs["with"]["mentions"][k] for k in e["reach"]))
        print("\nonly the run with the proposal cites the identity and the reach:", ok)
        return 0 if ok else 1
    finally:
        assert load(source, graph, facts)["consistent"]
        tmp.cleanup()


if __name__ == "__main__":
    sys.exit(main())
