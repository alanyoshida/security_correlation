"""Crown jewels: what the organization most needs to protect (openspec/changes/attack-paths).

They are declared by people in ontology/crown_jewels.yaml, which changes only through an
edit proposal, like the patterns. Each declaration designates resources by ID or by name
inside a scope. This module reads and checks the file and resolves the targets to graph IDs:

  read(ontology_dir)        the declarations (empty when there is no file); raises on grammar errors
  errors(ontology_dir)      grammar errors of the file, for the validator and the edit proposals
  resolve(graph, decls)     {declaration id: [resource ids]} and the targets not found
  node_id(declaration)      the CrownJewel node ID, crown-jewel:<id>
"""
from pathlib import Path

from cogl import language

FILE = "crown_jewels.yaml"
language.register_grammar("crown_jewels", Path(__file__).resolve().parent / "grammar" / "crown_jewels.schema.yaml")


def path_of(ontology_dir=None):
    from ontology import validate
    return Path(ontology_dir or validate.ROOT) / FILE


def errors(ontology_dir=None, text=None):
    """Grammar errors of the declarations (of the file, or of the given text); [] when there is no file."""
    if text is None:
        path = path_of(ontology_dir)
        if not path.exists():
            return []
        text = path.read_text(encoding="utf-8")
    _, found = language.check_text(text, "crown_jewels")
    out = [f"{FILE}: {e}" for e in found]
    if not out:
        ids = [d["id"] for d in language.load_yaml(text)["crown_jewels"]]
        out = [f"{FILE}: crown_jewels: id {i} is declared twice" for i in sorted({i for i in ids if ids.count(i) > 1})]
    return out


def read(ontology_dir=None):
    """The declarations of the ontology folder; [] when it has no crown_jewels.yaml."""
    path = path_of(ontology_dir)
    if not path.exists():
        return []
    found = errors(ontology_dir)
    if found:
        raise language.LanguageError(found)
    return language.load_yaml(path.read_text(encoding="utf-8"))["crown_jewels"]


def node_id(declaration):
    return f"crown-jewel:{declaration['id']}"


def resolve(graph, declarations):
    """({declaration id: sorted resource ids}, [missing targets]) against the loaded graph.

    A target by ID must be a Resource; by name, the resources with that name located in the scope
    (by scope name or ID). A target that matches nothing is reported, never guessed.
    """
    resolved, missing = {}, []
    for d in declarations:
        ids = set()
        for target in d["designates"]:
            if "id" in target:
                rows = graph.cypher("MATCH (r:Entity:Resource {id: $id}) RETURN r.id AS id", id=target["id"])
            else:
                rows = graph.cypher(
                    "MATCH (r:Entity:Resource {name: $name})-[:LOCATED_IN]->(s:Entity:Scope) "
                    "WHERE s.name = $scope OR s.id = $scope RETURN DISTINCT r.id AS id",
                    name=target["name"], scope=target["scope"])
            if rows:
                ids.update(r["id"] for r in rows)
            else:
                missing.append({"crown_jewel": d["id"], "target": target})
        resolved[d["id"]] = sorted(ids)
    return resolved, missing
