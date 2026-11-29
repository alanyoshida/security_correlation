"""Ontology discovery from the terminal.

  python3 -m discovery discover
  python3 -m discovery list
  python3 -m discovery show <id>
  python3 -m discovery test <id> [--relationship-name NAME]
  python3 -m discovery discard-test <id>
  python3 -m discovery approve <id> --reviewer "Name <email>" [--relationship-name NAME] [--justification TEXT]
  python3 -m discovery reject <id> --reviewer "Name <email>" --reason TEXT
  python3 -m discovery evaluate          (reloads the local databases twice)
"""
import argparse
import json
import sys

import yaml

from discovery import decision, proposals, trial
from discovery.discover import discover
from discovery.evaluate import evaluate
from discovery.workspace import Workspace


def print_json(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=1))


def main(argv=None):
    p = argparse.ArgumentParser(prog="python3 -m discovery", description=__doc__.splitlines()[0])
    p.add_argument("--workspace", default=None, help="root with ontology/ and proposals/ (default: the project)")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("discover", help="profiles the raw sources and writes the proposals")
    sub.add_parser("list", help="lists the pending and invalid proposals")
    sub.add_parser("show", help="shows a proposal").add_argument("id")
    sub.add_parser("discard-test", help="removes the trial data of a proposal").add_argument("id")
    t = sub.add_parser("test", help="writes the data of a proposal marked as under trial")
    t.add_argument("id")
    t.add_argument("--relationship-name", help="final name of a new relationship")
    a = sub.add_parser("approve", help="approves a pending proposal")
    a.add_argument("id")
    a.add_argument("--reviewer", required=True, help="who approves, as 'Name <email>'")
    a.add_argument("--relationship-name", help="final name of a new relationship")
    a.add_argument("--justification", help="why the proposal is approved")
    r = sub.add_parser("reject", help="rejects a proposal")
    r.add_argument("id")
    r.add_argument("--reviewer", required=True, help="who rejects, as 'Name <email>'")
    r.add_argument("--reason", required=True, help="why the proposal is rejected")
    sub.add_parser("evaluate", help="evaluates the discovery against the answer key (reloads the databases)")
    args = p.parse_args(argv)
    workspace = Workspace(args.workspace)

    try:
        if args.command == "discover":
            report, generated = discover(workspace)
            for source, d in report["fontes"].items():
                print(f"\n{source}{'' if d['adaptador'] else ' (no adapter)'}")
                for c in d["campos"]:
                    extra = f" {c.get('tipo', '')} {c.get('taxa', '')}".rstrip() + (f" {c['tipos']}" if c.get("tipos") else "")
                    print(f"  {c['campo']:<28} {c['classe']}{extra}")
            print(f"\n{len(generated)} proposal(s) in {workspace.proposals}; "
                  f"{report['medidas']['segundos']} s, peak of {report['medidas']['memoria_pico_mb']} MB")
        elif args.command == "list":
            pending = sorted(workspace.all_in("pending"), key=proposals.sort_key)
            for q in pending + workspace.all_in("invalid"):
                under_trial = " [under trial]" if (q.get("teste") or {}).get("ativo") else ""
                print(f"{q['id']}  {q['estado']:<9} {q['resumo']}{under_trial}  impact={q.get('impacto')}")
        elif args.command == "show":
            print(yaml.safe_dump(workspace.read(args.id), allow_unicode=True, sort_keys=False))
        elif args.command == "test":
            print_json(trial.prepare(args.id, workspace, relationship_name=args.relationship_name))
        elif args.command == "discard-test":
            print_json(trial.discard(args.id, workspace))
        elif args.command == "approve":
            print_json(decision.approve(args.id, args.reviewer, workspace, relationship_name=args.relationship_name,
                                        justification=args.justification))
        elif args.command == "reject":
            print_json(decision.reject(args.id, args.reviewer, args.reason, workspace))
        elif args.command == "evaluate":
            print_json(evaluate())
    except (decision.Refusal, ValueError, KeyError) as error:
        print(f"refused: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
