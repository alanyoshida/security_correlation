"""Where the ontology, the adapters and the proposals live.

The default workspace is the project root. Tests and the evaluation use a copy.
"""
from pathlib import Path

import yaml

PROJECT_ROOT = Path(__file__).resolve().parent.parent
STATES = ("pending", "approved", "rejected", "invalid")


class Workspace:
    def __init__(self, root=None):
        self.root = Path(root) if root else PROJECT_ROOT
        self.ontology = self.root / "ontology"
        self.adapters = self.ontology / "adapters"
        self.proposals = self.root / "proposals"
        self.history = self.ontology / "history.yaml"

    def folder(self, state):
        path = self.proposals / state
        path.mkdir(parents=True, exist_ok=True)
        return path

    def locate(self, id_):
        for state in STATES:
            path = self.proposals / state / f"{id_}.yaml"
            if path.exists():
                return state, path
        return None, None

    def read(self, id_):
        state, path = self.locate(id_)
        if not path:
            raise KeyError(f"proposal {id_} does not exist")
        return yaml.safe_load(path.read_text(encoding="utf-8"))

    def all_in(self, state):
        folder = self.proposals / state
        return [yaml.safe_load(c.read_text(encoding="utf-8")) for c in sorted(folder.glob("*.yaml"))]


def thresholds():
    return yaml.safe_load((Path(__file__).resolve().parent / "thresholds.yaml").read_text(encoding="utf-8"))


def write_yaml(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(content, allow_unicode=True, sort_keys=False, width=110), encoding="utf-8")
