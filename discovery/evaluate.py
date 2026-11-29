"""Evaluation against the answer key of the synthetic data: remove and rediscover.

In a copy of the ontology, removes a relationship, the rule that uses it and a
known mapping; reloads the stores with that copy; runs the discovery; compares
with the answer key; and reloads the normal state at the end, even on error.

WARNING: reloads the local databases entirely (twice).
"""
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import yaml

from context.load import load
from discovery.discover import discover
from discovery.workspace import Workspace
from ontology import validate


def remove_relationship(text, name):
    """Takes the "- nome: X" block out of the relationship list, without touching the rest of the file."""
    pattern = re.compile(rf"^  - nome: {re.escape(name)}\n(?:    .*\n)*", re.M)
    new, n = pattern.subn("", text)
    if n != 1:
        raise ValueError(f"relationship {name} not found")
    return new


def prepare_copy(destination, answer_key, ontology_source=None):
    """Creates at destination a workspace with the copied ontology, the answer key's removals and a git repository."""
    source = Path(ontology_source) if ontology_source else Workspace().ontology
    destination = Path(destination)
    shutil.copytree(source, destination / "ontology")
    remove = answer_key["redescoberta"]["remover"]
    path = destination / "ontology" / "ontology.yaml"
    path.write_text(remove_relationship(path.read_text(encoding="utf-8"), remove["relacao"]), encoding="utf-8")
    source_name, rule = remove["regra"]
    path = destination / "ontology" / "adapters" / f"{source_name}.yaml"
    ad = yaml.safe_load(path.read_text(encoding="utf-8"))
    ad["relacoes"] = [r for r in ad["relacoes"] if r["id"] != rule]
    path.write_text(yaml.safe_dump(ad, allow_unicode=True, sort_keys=False), encoding="utf-8")
    source_name, entity = remove["entidade"]
    path = destination / "ontology" / "adapters" / f"{source_name}.yaml"
    ad = yaml.safe_load(path.read_text(encoding="utf-8"))
    del ad["entidades"][entity]
    ad["fato"]["alvo"] = [a for a in validate.as_list(ad["fato"].get("alvo")) if a != entity]
    path.write_text(yaml.safe_dump(ad, allow_unicode=True, sort_keys=False), encoding="utf-8")
    for args in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "cópia para avaliação"]):
        subprocess.run(["git", "-C", str(destination), *args], check=True, capture_output=True,
                       env={"GIT_AUTHOR_NAME": "avaliacao", "GIT_AUTHOR_EMAIL": "avaliacao@localhost",
                            "GIT_COMMITTER_NAME": "avaliacao", "GIT_COMMITTER_EMAIL": "avaliacao@localhost",
                            "PATH": "/usr/bin:/bin:/usr/local/bin", "HOME": str(destination)})
    return Workspace(destination)


def compare(report, generated, answer_key, types):
    """Hits, proposals that were missing, false ones and the result of each trap."""
    expected_maps = answer_key["mapeamentos"] + answer_key["redescoberta"]["mapeamentos"]
    expected_rels = answer_key["relacoes"] + answer_key["redescoberta"]["relacoes"]
    acceptable = answer_key["aceitaveis"]
    hits, false_positives, accepted = [], [], []
    found = set()
    for p in generated:
        if p["especie"] == "mapeamento":
            target = next((i for i, e in enumerate(expected_maps) if (e["fonte"], e["campo"], e["tipo"])
                           == (p["fonte"], p["campo"], p["tipo"])), None)
            if target is not None:
                found.add(("map", target))
                hits.append(p["resumo"])
            elif any((a["campo"], a["tipo"]) == (p["campo"], p["tipo"]) for a in acceptable["mapeamentos"]):
                accepted.append(p["resumo"])
            else:
                false_positives.append(p["resumo"])
            continue
        target = next((i for i, e in enumerate(expected_rels) if e["fonte"] == p["fonte"] and e["especie"] == p["especie"]
                       and validate.same_lineage(types, e["de"], p["de"]["tipo"])
                       and validate.same_lineage(types, e["para"], p["para"]["tipo"])), None)
        if target is not None:
            found.add(("rel", target))
            hits.append(p["resumo"])
        elif any(a["especie"] == p["especie"] and a["rel"] == p["relacao"] for a in acceptable["relacoes"]):
            accepted.append(p["resumo"])
        else:
            false_positives.append(p["resumo"])
    missing = [f"{e['fonte']}.{e['campo']} -> {e['tipo']}" for i, e in enumerate(expected_maps) if ("map", i) not in found]
    missing += [f"{e['fonte']}: {e['de']} -> {e['para']}" for i, e in enumerate(expected_rels) if ("rel", i) not in found]
    traps = []
    for a in answer_key["armadilhas"]:
        field = next((c for c in report["fontes"].get(a["fonte"], {}).get("campos", []) if c["campo"] == a["campo"]), None)
        obtained = field["classe"] if field else "ausente"
        traps.append({**a, "obtained": obtained, "ok": obtained == a["motivo"]})
    return {"hits": hits, "missing": missing, "acceptable": accepted, "false_positives": false_positives,
            "traps": traps}


def evaluate(source_dir="data/synthetic", graph=None, facts=None, keep_copy=None):
    from context.stores import Facts, Graph
    graph, facts = graph or Graph(), facts or Facts()
    answer_key = json.loads(Path(source_dir, "descoberta_gabarito.json").read_text(encoding="utf-8"))
    tmp = tempfile.TemporaryDirectory()
    try:
        workspace = prepare_copy(Path(tmp.name) / "espaco", answer_key)
        copy_load = load(source_dir, graph, facts, workspace.ontology)
        report, generated = discover(workspace, graph, facts)
        onto = validate.load_ontology(workspace.ontology)
        result = compare(report, generated, answer_key, onto["tipos"])
        result["measures"] = report["medidas"]
        result["copy_load_consistent"] = copy_load["consistent"]
        result["removed"] = answer_key["redescoberta"]["remover"]
        if keep_copy:
            shutil.copytree(workspace.root, keep_copy, dirs_exist_ok=True)
        return result
    finally:
        try:
            restored = load(source_dir, graph, facts)
            if not restored["consistent"]:
                raise RuntimeError("the restore load did not match; run python3 -m context.load")
        finally:
            tmp.cleanup()
