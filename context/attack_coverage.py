"""Coverage of the MITRE ATT&CK techniques by the ontology and the loaded data
(openspec/changes/archive/2026-12-01-attack-coverage).

The map is docs/attack-coverage/coverage.yaml; the page docs/cobertura-attack.md is generated from it.

  python -m context.attack_coverage            checks the map and writes the page
  python -m context.attack_coverage --check    checks the map and fails if the page is out of date (CI)
"""
import argparse
import re
import sys
from collections import Counter
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
MAP = ROOT / "docs" / "attack-coverage" / "coverage.yaml"
PAGE = ROOT / "docs" / "cobertura-attack.md"
STATUSES = {"covered": "coberta", "context_only": "só contexto", "needs_data": "precisa de dados"}
MATRICES = ("iaas", "other")
TECHNIQUE_ID = re.compile(r"^T\d{4}(\.\d{3})?$")
TACTICS = ("Initial Access", "Execution", "Persistence", "Privilege Escalation", "Stealth", "Defense Impairment",
           "Credential Access", "Discovery", "Lateral Movement", "Collection", "Exfiltration", "Impact",
           "Command and Control")
COMMAND = "python -m context.attack_coverage"


def read(path=MAP):
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def check(coverage, ontology=None, page=PAGE):
    """Errors of the map against itself, the ontology in force, its patterns and the generated page."""
    from ontology import validate
    errors = []
    model = validate.load_model(ontology)
    patterns_dir = Path(ontology or validate.ROOT) / "patterns"
    patterns = {p.stem for p in patterns_dir.glob("*.yaml")}
    vocabulary = coverage.get("data") or {}
    techniques = coverage.get("techniques") or []
    seen = Counter(t.get("id") for t in techniques)
    errors += [f"{i}: repeated id" for i, n in seen.items() if n > 1]
    for t in techniques:
        where = t.get("id", "?")
        if not TECHNIQUE_ID.match(str(t.get("id", ""))):
            errors.append(f"{where}: id is not an ATT&CK technique id")
        if t.get("status") not in STATUSES:
            errors.append(f"{where}: status {t.get('status')!r} is not one of {', '.join(STATUSES)}")
        if t.get("matrix") not in MATRICES:
            errors.append(f"{where}: matrix {t.get('matrix')!r} is not one of {', '.join(MATRICES)}")
        if not t.get("name") or not t.get("tactics") or not t.get("note"):
            errors.append(f"{where}: name, tactics and note are required")
        for tactic in t.get("tactics") or []:
            if tactic not in TACTICS:
                errors.append(f"{where}: unknown tactic {tactic!r}")
        missing = t.get("missing") or []
        for key in missing:
            if key not in vocabulary:
                errors.append(f"{where}: missing data {key!r} is not in the vocabulary (data:)")
        if t.get("status") == "covered" and missing:
            errors.append(f"{where}: a covered technique lists missing data")
        if t.get("status") in ("context_only", "needs_data") and not missing:
            errors.append(f"{where}: a {t.get('status')} technique must say which data is missing")
        for rel in t.get("uses") or []:
            if rel not in model.relationships:
                errors.append(f"{where}: relationship {rel} does not exist in the ontology")
        for p in t.get("patterns") or []:
            if p not in patterns:
                errors.append(f"{where}: pattern {p} does not exist in {patterns_dir}")
        if t.get("patterns") and t.get("status") == "needs_data":
            errors.append(f"{where}: a technique with a pattern cannot be needs_data")
    # Every technique pattern of the ontology has its entry, which names it.
    by_id = {t.get("id"): t for t in techniques}
    for p in sorted(patterns):
        if TECHNIQUE_ID.match(p) and p not in (by_id.get(p, {}).get("patterns") or []):
            errors.append(f"{p}: the pattern exists in {patterns_dir} but the map has no entry for it naming it")
    iaas = sum(1 for t in techniques if t.get("matrix") == "iaas")
    declared = (coverage.get("source") or {}).get("entries")
    if iaas != declared:
        errors.append(f"source: the matrix has {declared} entries, the map lists {iaas}")
    for key, d in vocabulary.items():
        if not (d or {}).get("description") or not (d or {}).get("roadmap"):
            errors.append(f"data.{key}: description and roadmap are required")
    if page is not None and not errors:
        text = Path(page).read_text(encoding="utf-8") if Path(page).exists() else ""
        if text != render(coverage):
            errors.append(f"{Path(page).name} is out of date: run {COMMAND}")
    return errors


def _cell(text):
    return str(text).replace("|", "\\|").replace("\n", " ")


def render(coverage):
    """The page, in Portuguese like the other documents."""
    src, vocabulary, techniques = coverage["source"], coverage["data"], coverage["techniques"]
    iaas = [t for t in techniques if t["matrix"] == "iaas"]
    other = [t for t in techniques if t["matrix"] != "iaas"]
    count = Counter(t["status"] for t in iaas)
    out = [
        "# Cobertura do ATT&CK pela ontologia",
        "",
        f"<!-- Gerada de docs/attack-coverage/coverage.yaml por `{COMMAND}`. Não edite à mão. -->",
        "",
        f"Quanto da matriz **{src['matrix']}** do MITRE ATT&CK (versão {src['version']}, lida em {src['read_at']} de "
        f"{src['url']}) o grafo e os fatos que carregamos conseguem investigar. Os nomes das técnicas são do ATT&CK; "
        "a classificação e as notas são do projeto.",
        "",
        "- **coberta:** o sinal que caracteriza a técnica está nos nossos dados;",
        "- **só contexto:** o grafo responde quem, onde e o que alcança, mas o sinal está num dado que falta;",
        "- **precisa de dados:** sem o dado que falta, o grafo quase não ajuda.",
        "",
        "\"Coberta\" não quer dizer que já existe padrão de investigação: a coluna **Padrões** diz quais existem.",
        "",
        "## Resumo",
        "",
        "| Classificação | Técnicas da matriz |",
        "|---|---|",
        *[f"| {label} | {count.get(status, 0)} |" for status, label in STATUSES.items()],
        f"| **total** | **{len(iaas)}** |",
        "",
        f"Fora da matriz, com padrão: {', '.join(f'`{t['id']}` ({t['name']})' for t in other) or 'nenhuma'}.",
        "",
        "## Por tática",
        "",
        "Uma técnica que aparece em mais de uma tática conta em cada uma.",
        "",
        "| Tática | Coberta | Só contexto | Precisa de dados | Total |",
        "|---|---|---|---|---|",
    ]
    for tactic in TACTICS:
        rows = [t for t in iaas if tactic in t["tactics"]]
        if rows:
            c = Counter(t["status"] for t in rows)
            out.append(f"| {tactic} | {c.get('covered', 0)} | {c.get('context_only', 0)} | {c.get('needs_data', 0)} | "
                       f"{len(rows)} |")
    out += ["", "## Dados que faltam", "",
            "Quantas técnicas da matriz dependem de cada dado, e quantas ele destravaria sozinho (é o único que falta "
            "a elas). Serve para decidir qual fonte carregar primeiro.", "",
            "| Dado | O que é | Dependem | Destravaria sozinho | Roadmap |", "|---|---|---|---|---|"]
    needs = {k: [t for t in iaas if k in (t.get("missing") or [])] for k in vocabulary}
    alone = {k: [t for t in v if (t.get("missing") or []) == [k]] for k, v in needs.items()}
    for key in sorted(vocabulary, key=lambda k: (-len(needs[k]), -len(alone[k]), k)):
        d = vocabulary[key]
        out.append(f"| `{key}` | {_cell(d['description'])} | {len(needs[key])} | {len(alone[key])} | {d['roadmap']} |")
    gaps = [(t["id"], g) for t in techniques for g in t.get("model_gaps") or []]
    if gaps:
        out += ["", "## Lacunas de modelo", "", "Tipos ou relações que a ontologia não tem e que essas técnicas pediriam.",
                ""]
        by_gap = {}
        for tid, g in gaps:
            by_gap.setdefault(g, []).append(tid)
        out += [f"- {g}: {', '.join(f'`{i}`' for i in ids)}" for g, ids in sorted(by_gap.items())]
    out += ["", "## Técnicas por tática", ""]
    for tactic in TACTICS:
        rows = [t for t in techniques if tactic in t["tactics"]]
        if not rows:
            continue
        out += [f"### {tactic}", "", "| ID | Técnica | Classificação | Padrões | Relações | Falta | Nota |",
                "|---|---|---|---|---|---|---|"]
        for t in rows:
            out.append("| " + " | ".join([
                f"`{t['id']}`", _cell(t["name"]) + (" (fora da matriz)" if t["matrix"] != "iaas" else ""),
                STATUSES[t["status"]], ", ".join(f"`{p}`" for p in t.get("patterns") or []) or "—",
                ", ".join(t.get("uses") or []) or "—", ", ".join(f"`{m}`" for m in t.get("missing") or []) or "—",
                _cell(t["note"])]) + " |")
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def main(argv=None):
    p = argparse.ArgumentParser(prog=COMMAND, description=__doc__.splitlines()[0])
    p.add_argument("--check", action="store_true", help="fail if the map has errors or the page is out of date")
    args = p.parse_args(argv)
    coverage = read()
    errors = check(coverage, page=PAGE if args.check else None)
    if errors:
        print("\n".join(f"error: {e}" for e in errors), file=sys.stderr)
        return 1
    if not args.check:
        PAGE.write_text(render(coverage), encoding="utf-8")
        print(f"wrote {PAGE.relative_to(ROOT)}")
    else:
        print("ok: the coverage map and the page are consistent")
    return 0


if __name__ == "__main__":
    sys.exit(main())
