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
    """Takes the "- name: X" block out of the relationship list, without touching the rest of the file."""
    pattern = re.compile(rf"^  - name: {re.escape(name)}\n(?:    .*\n)*", re.M)
    new, n = pattern.subn("", text)
    if n != 1:
        raise ValueError(f"relationship {name} not found")
    return new


def prepare_copy(destination, answer_key, ontology_source=None):
    """Creates at destination a workspace with the copied ontology, the answer key's removals and a git repository."""
    source = Path(ontology_source) if ontology_source else Workspace().ontology
    destination = Path(destination)
    shutil.copytree(source, destination / "ontology")
    remove = answer_key["rediscovery"]["remove"]
    path = destination / "ontology" / "ontology.yaml"
    path.write_text(remove_relationship(path.read_text(encoding="utf-8"), remove["relationship"]), encoding="utf-8")
    source_name, rule = remove["rule"]
    path = destination / "ontology" / "adapters" / f"{source_name}.yaml"
    ad = yaml.safe_load(path.read_text(encoding="utf-8"))
    ad["relationships"] = [r for r in ad["relationships"] if r["id"] != rule]
    path.write_text(yaml.safe_dump(ad, allow_unicode=True, sort_keys=False), encoding="utf-8")
    source_name, entity = remove["entity"]
    path = destination / "ontology" / "adapters" / f"{source_name}.yaml"
    ad = yaml.safe_load(path.read_text(encoding="utf-8"))
    del ad["entities"][entity]
    ad["fact"]["target"] = [a for a in validate.as_list(ad["fact"].get("target")) if a != entity]
    path.write_text(yaml.safe_dump(ad, allow_unicode=True, sort_keys=False), encoding="utf-8")
    for args in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "copy for the evaluation"]):
        subprocess.run(["git", "-C", str(destination), *args], check=True, capture_output=True,
                       env={"GIT_AUTHOR_NAME": "evaluation", "GIT_AUTHOR_EMAIL": "evaluation@localhost",
                            "GIT_COMMITTER_NAME": "evaluation", "GIT_COMMITTER_EMAIL": "evaluation@localhost",
                            "PATH": "/usr/bin:/bin:/usr/local/bin", "HOME": str(destination)})
    return Workspace(destination)


def compare(report, generated, answer_key, model):
    """Hits, proposals that were missing, false ones and the result of each trap."""
    expected_maps = answer_key["mappings"] + answer_key["rediscovery"]["mappings"]
    expected_rels = answer_key["relationships"] + answer_key["rediscovery"]["relationships"]
    acceptable = answer_key["acceptable"]
    hits, false_positives, accepted = [], [], []
    found = set()
    for p in generated:
        if p["kind"] == "mapping":
            target = next((i for i, e in enumerate(expected_maps) if (e["source"], e["field"], e["type"])
                           == (p["source"], p["field"], p["type"])), None)
            if target is not None:
                found.add(("map", target))
                hits.append(p["summary"])
            elif any((a["field"], a["type"]) == (p["field"], p["type"]) for a in acceptable["mappings"]):
                accepted.append(p["summary"])
            else:
                false_positives.append(p["summary"])
            continue
        target = next((i for i, e in enumerate(expected_rels) if e["source"] == p["source"] and e["kind"] == p["kind"]
                       and model.same_lineage(e["from"], p["from"]["type"])
                       and model.same_lineage(e["to"], p["to"]["type"])), None)
        if target is not None:
            found.add(("rel", target))
            hits.append(p["summary"])
        elif any(a["kind"] == p["kind"] and a["relationship"] == p["relationship"] for a in acceptable["relationships"]):
            accepted.append(p["summary"])
        else:
            false_positives.append(p["summary"])
    missing = [f"{e['source']}.{e['field']} -> {e['type']}" for i, e in enumerate(expected_maps) if ("map", i) not in found]
    missing += [f"{e['source']}: {e['from']} -> {e['to']}" for i, e in enumerate(expected_rels) if ("rel", i) not in found]
    traps = []
    for a in answer_key["traps"]:
        field = next((c for c in report["sources"].get(a["source"], {}).get("fields", []) if c["field"] == a["field"]), None)
        obtained = field["class"] if field else "absent"
        traps.append({**a, "obtained": obtained, "ok": obtained == a["reason"]})
    return {"hits": hits, "missing": missing, "acceptable": accepted, "false_positives": false_positives,
            "traps": traps}


def evaluate(source_dir="data/synthetic", graph=None, facts=None, keep_copy=None):
    from context.stores import Facts, Graph
    graph, facts = graph or Graph(), facts or Facts()
    answer_key = json.loads(Path(source_dir, "discovery_answer_key.json").read_text(encoding="utf-8"))
    tmp = tempfile.TemporaryDirectory()
    try:
        workspace = prepare_copy(Path(tmp.name) / "workspace", answer_key)
        copy_load = load(source_dir, graph, facts, workspace.ontology)
        report, generated = discover(workspace, graph, facts)
        result = compare(report, generated, answer_key, validate.load_model(workspace.ontology))
        result["measures"] = report["measures"]
        result["copy_load_consistent"] = copy_load["consistent"]
        result["removed"] = answer_key["rediscovery"]["remove"]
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
