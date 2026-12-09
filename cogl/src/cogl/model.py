"""The ontology, read once and resolved.

The rest of the code asks the model instead of reading the YAML: which store a
type lives in, whether a relationship accepts a type, which properties a node
of a type has. Inheritance and mixins are resolved here and nowhere else.
"""
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from cogl import language



@dataclass(frozen=True)
class Type:
    name: str
    parent: str | None
    abstract: bool
    mixin: bool
    lineage: tuple          # the type and its ancestors, most specific first
    accepted_as: frozenset  # lineage plus every mixin applied along it
    storage: str | None
    key: str | None
    index: str | None
    attributes: dict        # own, inherited and from mixins
    unique_keys: dict
    rules: tuple
    description: str | None


@dataclass(frozen=True)
class Relationship:
    name: str
    sources: tuple          # types or mixins as written in 'from'
    targets: tuple          # as written in 'to'
    storage: str            # graph or facts
    transitive: bool
    attributes: dict        # own attributes (edge_properties not included)
    required_from: tuple
    single_source: bool
    rules: tuple
    proposal: str | None
    description: str | None
    field: str = "context.target.id"  # facts relationships: document field with the ID of the 'to' side


@dataclass
class Model:
    data: dict
    types: dict = field(default_factory=dict)
    relationships: dict = field(default_factory=dict)

    # --- types ---
    @property
    def version(self):
        return self.data["version"]

    @property
    def enums(self):
        return {name: list((spec.get("permissible_values") or {}).keys())
                for name, spec in (self.data.get("enums") or {}).items()}

    @property
    def edge_attributes(self):
        return ((self.data.get("edge_properties") or {}).get("attributes")) or {}

    @property
    def edge_rules(self):
        return tuple(((self.data.get("edge_properties") or {}).get("rules")) or ())

    def ancestors(self, name):
        """The type and its ancestors, from the most specific to the root."""
        return list(self.types[name].lineage)

    def root(self, name):
        return self.types[name].lineage[-1]

    def same_lineage(self, a, b):
        return a in self.types[b].lineage or b in self.types[a].lineage

    def descendants(self, name):
        """Concrete and abstract types accepted where `name` is accepted (mixins excluded)."""
        return sorted(t.name for t in self.types.values() if not t.mixin and name in t.accepted_as)

    def concrete(self, name):
        return [t for t in self.descendants(name) if not self.types[t].abstract]

    def is_graph_entity(self, name):
        return name in self.types and self.types[name].storage == "graph"

    def is_fact(self, name):
        return name in self.types and self.types[name].storage == "facts"

    def index_of(self, name):
        return self.types[name].index

    # --- relationships ---
    def accepts(self, side, type_name):
        """True if a node of type_name is accepted by a list of types or mixins."""
        return type_name in self.types and bool(self.types[type_name].accepted_as & set(side))

    def compatible(self, type_name, side):
        """True if type_name is accepted by the side, or is more general than something it accepts.

        Used for declarations (pattern hops, adapter rules) that may name a parent type."""
        return type_name in self.types and (
            self.accepts(side, type_name)
            or any(p in self.types and type_name in self.types[p].accepted_as for p in side))

    def accepted_types(self, side):
        """Every non-mixin type accepted by a list of types or mixins."""
        return sorted({t for name in side for t in self.descendants(name)})

    def graph_relationships(self):
        return [r for r in self.relationships.values() if r.storage == "graph"]


def build(data):
    """Model from an already checked ontology dictionary."""
    raw_types = data.get("types") or {}
    model = Model(data=data)

    def lineage(name):
        chain = []
        while name is not None:
            chain.append(name)
            name = (raw_types[name] or {}).get("is_a")
        return tuple(chain)

    def mixins_along(chain):
        found = []
        for t in chain:
            for m in (raw_types[t] or {}).get("mixins") or []:
                found += [x for x in lineage(m) if x not in found]
        return found

    for name, spec in raw_types.items():
        spec = spec or {}
        chain = lineage(name)
        mixins = mixins_along(chain)
        root = raw_types[chain[-1]] or {}
        attributes = {}
        for t in list(reversed(chain)) + mixins:  # specific types override general ones
            attributes.update({k: (v or {}) for k, v in ((raw_types[t] or {}).get("attributes") or {}).items()})
        unique_keys, rules = {}, []
        for t in chain:
            unique_keys.update((raw_types[t] or {}).get("unique_keys") or {})
            rules += (raw_types[t] or {}).get("rules") or []
        model.types[name] = Type(
            name=name, parent=spec.get("is_a"), abstract=bool(spec.get("abstract")), mixin=bool(spec.get("mixin")),
            lineage=chain, accepted_as=frozenset(chain) | frozenset(mixins),
            storage=None if spec.get("mixin") else root.get("storage"), key=root.get("key"), index=root.get("index"),
            attributes=attributes, unique_keys=unique_keys, rules=tuple(rules), description=spec.get("description"))

    for rel in data.get("relationships") or []:
        model.relationships[rel["name"]] = Relationship(
            name=rel["name"], sources=tuple(rel["from"]), targets=tuple(rel["to"]),
            storage=rel.get("storage", "graph"), transitive=bool(rel.get("transitive")),
            attributes={k: (v or {}) for k, v in (rel.get("attributes") or {}).items()},
            required_from=tuple(rel.get("required_from") or ()), single_source=bool(rel.get("single_source")),
            rules=tuple(rel.get("rules") or ()), proposal=rel.get("proposal"), description=rel.get("description"),
            field=rel.get("field") or "context.target.id")
    return model


def load(directory):
    """Read, check and resolve <directory>/ontology.yaml. Raises language.LanguageError."""
    path = Path(directory) / "ontology.yaml"
    return build(language.read(path, "ontology"))


@lru_cache(maxsize=4)
def cached(directory):
    """Model for read-only use; reload with load() after the file changes."""
    return load(directory)
