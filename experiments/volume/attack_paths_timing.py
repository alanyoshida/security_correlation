"""Volume test of the attack paths with the lateral step (openspec/changes/archive/2026-12-01-lateral-movement, task 4.3).

Loads the scaled data set and times context.attack_paths with the pattern in force (with the
lateral hop) and with a copy of the ontology whose CAMINHO-ATAQUE has no lateral hop (before).
The normal load of data/synthetic is restored at the end, even after a failure.

Usage, from the project root:
  .venv/bin/python experiments/volume/attack_paths_timing.py --copies 10 [--out FILE]
"""
import argparse
import json
import shutil
import statistics
import sys
import tempfile
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from context import attack_paths as ap  # noqa: E402
from context.load import load  # noqa: E402
from context.stores import Facts, Graph  # noqa: E402
from scale import scale  # noqa: E402

SOURCE = ROOT / "data" / "synthetic"
DATA = Path(__file__).resolve().parent / "data"
REPEAT = 5


def without_lateral(folder):
    """A copy of the ontology folder whose CAMINHO-ATAQUE is the one before the lateral step."""
    shutil.copytree(ROOT / "ontology", folder, ignore=shutil.ignore_patterns("__pycache__", "*.py"))
    path = folder / "patterns" / "CAMINHO-ATAQUE.yaml"
    pattern = yaml.safe_load(path.read_text(encoding="utf-8"))
    pattern["hops"] = [h for h in pattern["hops"] if h["id"] != "lateral"]
    for h in pattern["hops"]:
        if isinstance(h["starts_from"], list):
            h["starts_from"] = [s for s in h["starts_from"] if s != "lateral"]
    pattern["facts"] = [f for f in pattern["facts"] if f["target"] != "lateral"]
    path.write_text(yaml.safe_dump(pattern, allow_unicode=True, sort_keys=False), encoding="utf-8")


def measure(graph, facts, at, ontology=None):
    seconds, result = [], None
    for _ in range(REPEAT):
        start = time.perf_counter()
        result = ap.attack_paths(graph, facts, at, ontology=ontology)
        seconds.append(time.perf_counter() - start)
    return {"median_seconds": round(statistics.median(seconds), 3), "max_seconds": round(max(seconds), 3),
            "total": result["total"], "lateral": sum(1 for p in result["paths"] if p.get("lateral"))}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--copies", type=int, default=10)
    parser.add_argument("--out", default=str(DATA / "results-lateral.json"))
    args = parser.parse_args()
    at = json.loads((SOURCE / "scenario.json").read_text(encoding="utf-8"))["at"]
    dest = DATA / f"x{args.copies}f1"
    tmp = Path(tempfile.mkdtemp())
    try:
        scale(args.copies, dest)
        assert load(dest)["consistent"]
        graph, facts = Graph(), Facts()
        without_lateral(tmp / "ontology")
        out = {"copies": args.copies, "at": at, "repeat": REPEAT,
               "before": measure(graph, facts, at, ontology=tmp / "ontology"),
               "after": measure(graph, facts, at)}
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
        print(json.dumps(out, indent=1))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        shutil.rmtree(dest, ignore_errors=True)
        assert load(SOURCE)["consistent"]


if __name__ == "__main__":
    main()
