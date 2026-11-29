#!/usr/bin/env python3
"""Validates the ontology, the investigation patterns and the source adapters.

Checks that the types and relationships are coherent, that every hop of every
pattern in patterns/ matches a declared relationship, starts from an earlier
hop and chains compatible types, and that every adapter in adapters/ only uses
known types, relationships and normalizations.

Every function accepts the ontology directory; the default is this directory.

Usage: python3 ontology/validate.py [directory]
"""
import sys
from pathlib import Path

import yaml

try:
    from ontology import normalizations
except ImportError:  # run as a script: python3 ontology/validate.py
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from ontology import normalizations

ROOT = Path(__file__).resolve().parent


def _dir(directory):
    return Path(directory) if directory else ROOT


def load_ontology(directory=None):
    return yaml.safe_load((_dir(directory) / "ontology.yaml").read_text(encoding="utf-8"))


def load_pattern(technique, directory=None):
    return yaml.safe_load((_dir(directory) / "patterns" / f"{technique}.yaml").read_text(encoding="utf-8"))


def load_adapters(directory=None):
    """{source: adapter} read from adapters/*.yaml."""
    adapters = {}
    for path in sorted((_dir(directory) / "adapters").glob("*.yaml")):
        ad = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        adapters[ad.get("fonte") or path.stem] = ad
    return adapters


def ancestors(types, name):
    """The type and all its parents, from the most specific to the most general."""
    chain = []
    while name:
        if name in chain:
            raise ValueError(f"cycle in the hierarchy of {name}")
        chain.append(name)
        name = (types.get(name) or {}).get("pai")
    return chain


def same_lineage(types, a, b):
    """True if one of the types is the other or an ancestor of the other."""
    return a in ancestors(types, b) or b in ancestors(types, a)


def compatible(types, type_, allowed):
    return any(same_lineage(types, type_, p) for p in allowed)


def as_list(value):
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def sides(hop):
    """(start type, end type) of a hop, according to its direction."""
    if hop.get("sentido", "direto") == "inverso":
        return hop.get("para"), hop.get("de")
    return hop.get("de"), hop.get("para")


def validate_ontology(onto):
    errors = []
    types = onto.get("tipos") or {}
    for name, spec in types.items():
        parent = (spec or {}).get("pai")
        if parent and parent not in types:
            errors.append(f"type {name}: unknown parent {parent}")
    if errors:
        return errors
    for name in types:
        root = ancestors(types, name)[-1]
        definition = types.get(root) or {}
        for field in ("armazenamento", "chave"):
            if field not in definition:
                errors.append(f"type {name}: the root {root} does not define {field}")
        if definition.get("armazenamento") == "fatos" and "indice" not in definition:
            errors.append(f"type {name}: the root {root} is stored as facts and does not define indice")
    names = set()
    for rel in onto.get("relacoes") or []:
        name = rel.get("nome")
        if name in names:
            errors.append(f"duplicate relationship: {name}")
        names.add(name)
        for side in ("de", "para"):
            for type_ in rel.get(side) or []:
                if type_ not in types:
                    errors.append(f"relationship {name}: unknown type {type_} in {side}")
            if not rel.get(side):
                errors.append(f"relationship {name}: {side} is empty")
    return errors


def validate_pattern(onto, pattern, file_name):
    errors = []
    types = onto["tipos"]
    relationships = {r["nome"]: r for r in onto["relacoes"]}
    start = pattern.get("parte_de")
    if start not in types:
        return [f"{file_name}: unknown parte_de {start}"]
    arrival = {"inicio": start}  # hop id -> type the hop arrives at

    def check_relationship(where, hop, section):
        rel = relationships.get(hop.get("relacao"))
        if rel is None:
            errors.append(f"{where}: unknown relationship {hop.get('relacao')}")
            return False
        ok = True
        for side in ("de", "para"):
            type_ = hop.get(side)
            if type_ not in types:
                errors.append(f"{where}: unknown type {type_}")
                ok = False
            elif not compatible(types, type_, rel[side]):
                errors.append(
                    f"{where}: {type_} is not allowed in '{side}' of {rel['nome']} "
                    f"(allowed: {', '.join(rel[side])})"
                )
                ok = False
        if (section == "fatos") != (rel.get("armazenamento") == "fatos"):
            errors.append(f"{where}: {rel['nome']} is in the wrong section ({section})")
            ok = False
        return ok

    for hop in pattern.get("saltos") or []:
        where = f"{file_name}: saltos.{hop.get('id')}"
        if not check_relationship(where, hop, "saltos"):
            continue
        if hop.get("sentido", "direto") not in ("direto", "inverso"):
            errors.append(f"{where}: invalid direction {hop.get('sentido')}")
            continue
        departure, destination = sides(hop)
        origins = as_list(hop.get("a_partir_de"))
        if not origins:
            errors.append(f"{where}: missing a_partir_de")
        for origin in origins:
            if origin not in arrival:
                errors.append(f"{where}: a_partir_de points to a nonexistent or later hop: {origin}")
            elif not same_lineage(types, departure, arrival[origin]):
                errors.append(
                    f"{where}: starts from {departure}, but '{origin}' arrives at {arrival[origin]}"
                )
        if hop.get("id") in arrival:
            errors.append(f"{where}: repeated id")
        arrival[hop.get("id")] = destination

    for fact in pattern.get("fatos") or []:
        where = f"{file_name}: fatos.{fact.get('id')}"
        if not check_relationship(where, fact, "fatos"):
            continue
        target = fact.get("alvo")
        if target not in arrival:
            errors.append(f"{where}: alvo points to a nonexistent hop: {target}")
        elif not same_lineage(types, fact["para"], arrival[target]):
            errors.append(f"{where}: looks for {fact['para']}, but '{target}' arrives at {arrival[target]}")
    return errors


def validate_adapter(onto, ad, file_name):
    """Checks the types, relationships, normalizations and local names of an adapter."""
    errors = []
    types = onto["tipos"]
    relationships = {r["nome"]: r for r in onto["relacoes"]}
    for field in ("fonte", "indice"):
        if not ad.get(field):
            errors.append(f"{file_name}: missing {field}")
    entities = ad.get("entidades") or {}
    for local, ent in entities.items():
        where = f"{file_name}: entidades.{local}"
        if not ent.get("campo"):
            errors.append(f"{where}: missing campo")
        type_ = ent.get("tipo")
        if type_ not in types:
            errors.append(f"{where} (field {ent.get('campo')}): unknown type {type_}")
        elif (types[ancestors(types, type_)[-1]] or {}).get("armazenamento") != "grafo":
            errors.append(f"{where} (field {ent.get('campo')}): {type_} is not a graph entity")
        norm = ent.get("normalizacao") or {}
        if norm.get("valor") not in normalizations.VALUE:
            errors.append(f"{where} (field {ent.get('campo')}): unknown value normalization {norm.get('valor')}")
        if norm.get("chave") not in normalizations.KEY:
            errors.append(f"{where} (field {ent.get('campo')}): unknown key normalization {norm.get('chave')}")
    fact = ad.get("fato")
    if fact:
        type_ = fact.get("tipo")
        if type_ not in types:
            errors.append(f"{file_name}: unknown fato.tipo {type_}")
        elif (types[ancestors(types, type_)[-1]] or {}).get("armazenamento") != "fatos":
            errors.append(f"{file_name}: fato.tipo {type_} is not a fact type")
        if not fact.get("id"):
            errors.append(f"{file_name}: missing fato.id")
        for local in as_list(fact.get("alvo")):
            if local not in entities:
                errors.append(f"{file_name}: fato.alvo names a nonexistent entity {local}")
    ids = set()
    for rule in ad.get("relacoes") or []:
        where = f"{file_name}: relacoes.{rule.get('id')}"
        if rule.get("id") in ids:
            errors.append(f"{where}: repeated id")
        ids.add(rule.get("id"))
        rel = relationships.get(rule.get("rel"))
        if rel is None:
            errors.append(f"{where}: unknown relationship {rule.get('rel')}")
            continue
        if rel.get("armazenamento") == "fatos":
            errors.append(f"{where}: {rel['nome']} is a facts relationship and does not become an edge")
        for side in ("de", "para"):
            local = rule.get(side)
            if local not in entities:
                errors.append(f"{where}: {side} names a nonexistent entity {local}")
                continue
            type_ = entities[local].get("tipo")
            if type_ in types and not compatible(types, type_, rel[side]):
                errors.append(f"{where}: {type_} is not allowed in '{side}' of {rel['nome']} "
                              f"(allowed: {', '.join(rel[side])})")
    return errors


def validate_all(directory=None):
    root = _dir(directory)
    onto = load_ontology(root)
    errors = validate_ontology(onto)
    patterns = sorted((root / "patterns").glob("*.yaml"))
    adapters = sorted((root / "adapters").glob("*.yaml"))
    if not errors:
        for path in patterns:
            pattern = yaml.safe_load(path.read_text(encoding="utf-8"))
            errors += validate_pattern(onto, pattern, path.name)
        for path in adapters:
            ad = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            errors += validate_adapter(onto, ad, f"adapters/{path.name}")
    return onto, patterns, errors


def main():
    onto, patterns, errors = validate_all(sys.argv[1] if len(sys.argv) > 1 else None)
    if errors:
        print("\n".join(errors))
        return 1
    n_ad = len(list((_dir(sys.argv[1] if len(sys.argv) > 1 else None) / "adapters").glob("*.yaml")))
    print(
        f"ok: {len(onto['tipos'])} types, {len(onto['relacoes'])} relationships, "
        f"{len(patterns)} pattern(s), {n_ad} adapter(s)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
