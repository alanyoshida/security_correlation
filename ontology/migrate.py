"""Convert the data files from the Portuguese format to ontology language 1.0.

Converts ontology/ontology.yaml, ontology/adapters/*.yaml, ontology/patterns/*.yaml,
proposals/*/*.yaml and discovery/thresholds.yaml in place, using
ontology/grammar/name_map.yaml. Free text (descriptions, questions, summaries)
is kept as written. Comment blocks above top-level keys, types and
relationships are carried over; comments at the end of a line are not.

Proposal ids are hashes of their content, so they are recomputed with the
English names, and the files are renamed. No proposal changes state.

A file that is already converted is left alone, so running twice changes nothing.

Usage: python3 -m ontology.migrate [project root]
"""
import hashlib
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
NAME_MAP = Path(__file__).resolve().parent / "grammar" / "name_map.yaml"
LANGUAGE = "1.0"
STATE_FOLDERS = ("pending", "approved", "rejected", "invalid")
MARKER = "# --- Approved by proposal ---"  # discovery adds approved relationships below it


def load_map():
    return yaml.safe_load(NAME_MAP.read_text(encoding="utf-8"))


class _IndentedDumper(yaml.SafeDumper):
    """Indents list items under their key, as the hand-written files do."""

    def increase_indent(self, flow=False, indentless=False):
        return super().increase_indent(flow, False)


def dump(data):
    return yaml.dump(data, Dumper=_IndentedDumper, allow_unicode=True, sort_keys=False, width=110,
                     default_flow_style=False)


def short_hash(*parts):
    """Same function discovery uses to name proposals."""
    return hashlib.sha1(json.dumps(parts, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:10]


class Names:
    """Lookup helpers over the name map."""

    def __init__(self, m):
        self.m = m
        self.types = m["types"]
        self.rels = m["relationships"]
        self.values = {k: v for group in m["values"].values() for k, v in group.items()}
        self.local = m["local_names"]
        self.sources = m["sources"]
        self.upper_types = {k.upper(): v.upper() for k, v in self.types.items()}

    def type(self, name):
        return self.types.get(name, name)

    def rel(self, name):
        if name in self.rels:
            return self.rels[name]
        parts = name.split("_")
        if parts[0] == "LIGA":  # provisional name LIGA_<FROM>_<TO>, built from type names
            rest = "_".join(parts[1:])
            for a, a_en in self.upper_types.items():
                for b, b_en in self.upper_types.items():
                    if rest == f"{a}_{b}":
                        return f"{self.rels['LIGA']}_{a_en}_{b_en}"
        return name

    def value(self, group, value):
        return self.m["values"][group].get(value, value) if isinstance(value, str) else value

    def local_name(self, name):
        return self.local.get(name, name)

    def source(self, name):
        return self.sources.get(name, name)

    def field(self, name):
        return self.m["fact_fields"].get(name, name)

    def index(self, name):
        if name in self.m["indices"]:
            return self.m["indices"][name]
        for old, new in self.m["indices"].items():
            if old.endswith("-") and name.startswith(old):
                return new + self.source(name[len(old):])
        return name


def rename_keys(d, keymap):
    return {keymap.get(k, k): v for k, v in d.items()}


# --- comments ---------------------------------------------------------------------
def comment_blocks(text):
    """{anchor: [comment lines]} for comment blocks right above a top-level key,
    a type (2-space key under 'tipos') or a relationship ('  - nome: X')."""
    blocks, pending, section, head = {}, [], None, True
    for line in text.split("\n"):
        if line.strip().startswith("#") or (not line.strip() and pending):
            pending.append(line)
            continue
        m_top = re.match(r"^([a-z_]+):", line)
        m_type = re.match(r"^  ([A-Za-z][A-Za-z0-9]*):", line)
        m_rel = re.match(r"^  - nome: (\S+)", line)
        anchor = None
        if m_top:
            section = m_top.group(1)
            anchor = ("top", section)
        elif m_type and section == "tipos":
            anchor = ("type", m_type.group(1))
        elif m_rel and section == "relacoes":
            anchor = ("rel", m_rel.group(1))
        if anchor and pending and not head:
            while pending and not pending[-1].strip():
                pending.pop()
            blocks[anchor] = pending
        if line.strip():
            head = False
        if line.strip():
            pending = []
    return blocks


def put_comments(text, blocks, names, keymap):
    """Insert the comment blocks above the converted anchors."""
    out, section = [], None
    for line in text.split("\n"):
        m_top = re.match(r"^([a-z_]+):", line)
        m_type = re.match(r"^  ([A-Za-z][A-Za-z0-9]*):", line)
        m_rel = re.match(r"^- name: (\S+)|^  - name: (\S+)", line)
        found = None
        if m_top:
            section = m_top.group(1)
            old = next((k for k, v in keymap.items() if v == section), section)
            found = blocks.get(("top", old))
            if out and out[-1].strip():
                out.append("")
        elif m_type and section == "types":
            old = next((k for k, v in names.types.items() if v == m_type.group(1)), m_type.group(1))
            found = blocks.get(("type", old))
            if found:
                out.append("")
        elif m_rel and section == "relationships":
            new = m_rel.group(1) or m_rel.group(2)
            old = next((k for k, v in names.rels.items() if v == new), new)
            found = blocks.get(("rel", old))
            if found:
                out.append("")
        if found:
            out += [c.rstrip() for c in found]
        out.append(line)
    return "\n".join(out)


# --- ontology -----------------------------------------------------------------------
def convert_ontology(text, names):
    old = yaml.safe_load(text)
    if "language" in old:
        return None
    k = names.m["keys"]["ontology"]
    values = names.m["values"]
    new = {"language": LANGUAGE, "version": old["versao"]}
    new["stores"] = {values["storage"][s]: d for s, d in old["armazenamentos"].items()}
    edge = {names.m["edge_properties"][p]: {"description": d} for p, d in old["propriedades_de_aresta"].items()}
    new["edge_properties"] = {"attributes": edge}
    new["correlation_ladder"] = [values["correlation_ladder"].get(s, s) for s in old["escada_de_correlacao"]]
    types = {}
    for name, spec in old["tipos"].items():
        spec = rename_keys(spec or {}, k)
        if "is_a" in spec:
            spec["is_a"] = names.type(spec["is_a"])
        if "storage" in spec:
            spec["storage"] = values["storage"][spec["storage"]]
        if "key" in spec:
            spec["key"] = names.m["key_names"].get(spec["key"], spec["key"])
        if "index" in spec:
            spec["index"] = names.index(spec["index"])
        types[names.type(name)] = spec
    new["types"] = types
    rels = []
    for rel in old["relacoes"]:
        r = rename_keys(rel, k)
        r["name"] = names.rel(r["name"])
        r["from"] = [names.type(t) for t in r["from"]]
        r["to"] = [names.type(t) for t in r["to"]]
        if "attributes" in r:
            r["attributes"] = {names.m["edge_properties"].get(a, a): {} for a in r["attributes"]}
        if "storage" in r:
            r["storage"] = values["storage"][r["storage"]]
        rels.append(r)
    new["relationships"] = rels
    h = old["atributos_herdaveis"]
    new["inheritable_attributes"] = {
        "origin_levels": [values["origin_level"].get(v, v) for v in h["niveis_de_origem"]],
        "attributes": [values["inheritable_attribute"].get(v, v) for v in h["atributos"]],
        "notes": list(h["regras"])}
    new["definitions"] = {values["definitions"].get(a, a): values["definitions"].get(b, b)
                          for a, b in old["definicoes"].items()}
    body = put_comments(dump(new), comment_blocks(text), names, k)
    body = body.replace("# --- Aprovadas por proposta ---", MARKER)
    head = []
    for line in text.split("\n"):
        if not line.startswith("#") and line.strip():
            break
        head.append(line)
    return "\n".join(head).rstrip() + "\n\n" + body if head else body


# --- adapters -----------------------------------------------------------------------
def convert_adapter(text, names):
    old = yaml.safe_load(text) or {}
    if "fonte" not in old:
        return None
    k = names.m["keys"]["adapter"]
    norm = names.m["normalizations"]
    new = {"source": names.source(old["fonte"]), "index": names.index(old["indice"])}
    if "descricao" in old:
        new["description"] = old["descricao"]
    entities = {}
    for local, ent in (old.get("entidades") or {}).items():
        e = rename_keys(ent, k)
        e["type"] = names.type(e["type"])
        e["normalization"] = {"value": norm["value"].get(ent["normalizacao"]["valor"], ent["normalizacao"]["valor"]),
                              "key": norm["key"].get(ent["normalizacao"]["chave"], ent["normalizacao"]["chave"])}
        entities[names.local_name(local)] = e
    new["entities"] = entities
    if old.get("fato"):
        f = old["fato"]
        fields = {}
        for target, source in (f.get("campos") or {}).items():
            if isinstance(source, dict):
                source = {"field": source["campo"],
                          "values": {raw: names.m["values"]["fact_state"].get(v, v) for raw, v in source["valores"].items()}}
            fields[names.field(target)] = source
        fact = {"type": names.type(f["tipo"]), "id": f["id"],
                "target": [names.local_name(t) for t in (f["alvo"] if isinstance(f["alvo"], list) else [f["alvo"]])]}
        fact["fields"] = fields
        if f.get("fixos"):
            fact["fixed"] = {names.field(a): b for a, b in f["fixos"].items()}
        new["fact"] = fact
    new["relationships"] = [convert_rule(r, names) for r in old.get("relacoes") or []]
    return dump(new)


def convert_rule(rule, names):
    r = rename_keys(rule, names.m["keys"]["adapter"])
    old_rel = rule["rel"]
    r["relationship"] = names.rel(old_rel)
    r["from"] = names.local_name(r["from"])
    r["to"] = names.local_name(r["to"])
    r["id"] = f"{r['from']}_{r['relationship'].lower()}_{r['to']}"
    return r


# --- patterns -----------------------------------------------------------------------
def convert_pattern(text, names):
    old = yaml.safe_load(text)
    if "tecnica" not in old:
        return None
    k = names.m["keys"]["pattern"]
    values = names.m["values"]

    def side(entry):
        e = rename_keys(entry, k)
        e["id"] = names.local_name(e["id"])
        e["from"] = names.type(e["from"])
        e["to"] = names.type(e["to"])
        e["relationship"] = names.rel(e["relationship"])
        if "starts_from" in e:
            sf = e["starts_from"]
            conv = lambda x: values["hop_start"].get(x, names.local_name(x))
            e["starts_from"] = [conv(x) for x in sf] if isinstance(sf, list) else conv(sf)
        if "direction" in e:
            e["direction"] = values["direction"][e["direction"]]
        if "target" in e:
            e["target"] = names.local_name(e["target"])
        return e

    new = rename_keys(old, k)
    new["start_type"] = names.type(new["start_type"])
    new["accepted_observables"] = [values["observables"].get(o, o) for o in new["accepted_observables"]]
    new["hops"] = [side(h) for h in new.get("hops") or []]
    new["facts"] = [side(f) for f in new.get("facts") or []]
    head = []
    for line in text.split("\n"):
        if not line.startswith("#") and line.strip():
            break
        head.append(line)
    return ("\n".join(head).rstrip() + "\n\n" if head else "") + dump(new)


# --- proposals ----------------------------------------------------------------------
def convert_proposal(old, names):
    """(new proposal, old id). The id is recomputed as discovery computes it."""
    if "especie" not in old:
        return None, None
    k = names.m["keys"]["proposal"]
    values = names.m["values"]
    norm = names.m["normalizations"]

    def deep(obj, parent=None):
        if isinstance(obj, dict):
            out = {}
            for key, val in obj.items():
                new_key = k.get(key, key)
                if parent in ("other_rates",):
                    new_key = names.type(key)
                out[new_key] = deep(val, new_key)
            return out
        if isinstance(obj, list):
            return [deep(x, parent) for x in obj]
        return obj

    p = deep(old)
    p["kind"] = values["proposal_kind"][p["kind"]]
    p["state"] = values["proposal_state"][p["state"]]
    p["source"] = names.source(p["source"])
    if "type" in p:
        p["type"] = names.type(p["type"])
    if "value" in p:
        p["value"] = norm["value"].get(p["value"], p["value"])
    if "key" in p:
        p["key"] = norm["key"].get(p["key"], p["key"])
    if "relationship" in p:
        p["relationship"] = names.rel(p["relationship"])
    for end in ("from", "to"):
        if isinstance(p.get(end), dict):
            p[end]["type"] = names.type(p[end]["type"])
    ev = p.get("evidence") or {}
    if "normalization" in ev:
        a, _, b = ev["normalization"].partition(" -> ")
        ev["normalization"] = f"{norm['value'].get(a, a)} -> {norm['key'].get(b, b)}"
    if "shape" in ev:
        ev["shape"] = values["field_shape"].get(ev["shape"], ev["shape"])
    if "observed_types" in ev:
        ev["observed_types"] = {side: [names.type(t) for t in ts] for side, ts in ev["observed_types"].items()}
    if "cardinality" in ev and "label" in ev["cardinality"]:
        ev["cardinality"]["label"] = values["cardinality_label"].get(ev["cardinality"]["label"], ev["cardinality"]["label"])
    if "overlap" in ev:
        # Values of the edge property source: source names or edge source values.
        ev["overlap"]["sources"] = [values["edge_source"].get(s, names.source(s)) for s in ev["overlap"].get("sources") or []]
    adapter = (p.get("diff") or {}).get("adapter") or {}
    if "entities" in adapter:
        ents = {}
        for local, ent in old["diff"]["adaptador"]["entidades"].items():
            e = rename_keys(ent, names.m["keys"]["adapter"])
            e["type"] = names.type(e["type"])
            e["normalization"] = {"value": norm["value"].get(ent["normalizacao"]["valor"], ent["normalizacao"]["valor"]),
                                  "key": norm["key"].get(ent["normalizacao"]["chave"], ent["normalizacao"]["chave"])}
            ents[names.local_name(local)] = e
        adapter["entities"] = ents
    if "relationships" in adapter:
        adapter["relationships"] = [convert_rule(r_old, names) for r_old in old["diff"]["adaptador"]["relacoes"]]
    onto = (p.get("diff") or {}).get("ontology")
    if onto:
        r = rename_keys(old["diff"]["ontologia"]["relacao"], names.m["keys"]["ontology"])
        r["name"] = names.rel(r["name"])
        r["from"] = [names.type(t) for t in r["from"]]
        r["to"] = [names.type(t) for t in r["to"]]
        p["diff"]["ontology"] = {"relationship": r}

    old_id = p["id"]
    if p["kind"] == "mapping":
        new_id = "map-" + short_hash(p["source"], p["field"], p["type"], p["value"], p["key"])
    elif p["kind"] == "new_relationship":
        new_id = "rel-" + short_hash(p["source"], p["from"]["field"], p["to"]["field"], p["from"]["type"], p["to"]["type"])
    else:
        new_id = "reg-" + short_hash(p["source"], p["from"]["field"], p["to"]["field"], p["relationship"])
    p["id"] = new_id
    return p, old_id


def finish_proposal(p, id_map):
    """Second pass: references to other proposals and the signature."""
    p["depends_on"] = [id_map.get(i, i) for i in p.get("depends_on") or []]
    for ent in ((p.get("diff") or {}).get("adapter") or {}).get("entities", {}).values():
        if ent.get("proposal"):
            ent["proposal"] = id_map.get(ent["proposal"], ent["proposal"])
    for rule in ((p.get("diff") or {}).get("adapter") or {}).get("relationships", []):
        if rule.get("proposal"):
            rule["proposal"] = id_map.get(rule["proposal"], rule["proposal"])
    ev = p.get("evidence") or {}
    base = {k: (round(ev[k], 2) if isinstance(ev.get(k), float) else ev.get(k))
            for k in ("rate", "unique_rate", "distinct", "support")}
    p["signature"] = short_hash(p["id"], base)
    return p


def convert_thresholds(text, names):
    old = yaml.safe_load(text)
    if "min_distintos" not in old:
        return None
    keys = names.m["keys"]["thresholds"]
    out = []
    for line in text.split("\n"):
        m = re.match(r"^([a-z_]+):(.*)$", line)
        out.append(f"{keys.get(m.group(1), m.group(1))}:{m.group(2)}" if m else line)
    return "\n".join(out)


# --- driver ---------------------------------------------------------------------------
def migrate(root=ROOT):
    """Convert every data file under root. Returns the list of changed paths."""
    root = Path(root)
    names = Names(load_map())
    changed = []

    def write(path, text):
        if text is not None:
            path.write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
            changed.append(str(path.relative_to(root)))

    onto = root / "ontology" / "ontology.yaml"
    write(onto, convert_ontology(onto.read_text(encoding="utf-8"), names))
    for path in sorted((root / "ontology" / "adapters").glob("*.yaml")):
        new_text = convert_adapter(path.read_text(encoding="utf-8"), names)
        if new_text is not None:
            new_path = path.with_name(f"{names.source(path.stem)}.yaml")
            if new_path != path:
                path.unlink()
            write(new_path, new_text)
    for path in sorted((root / "ontology" / "patterns").glob("*.yaml")):
        write(path, convert_pattern(path.read_text(encoding="utf-8"), names))
    thresholds = root / "discovery" / "thresholds.yaml"
    if thresholds.exists():
        write(thresholds, convert_thresholds(thresholds.read_text(encoding="utf-8"), names))

    converted, id_map = [], {}
    for folder in STATE_FOLDERS:
        for path in sorted((root / "proposals" / folder).glob("*.yaml")):
            p, old_id = convert_proposal(yaml.safe_load(path.read_text(encoding="utf-8")), names)
            if p is not None:
                converted.append((path, p))
                id_map[old_id] = p["id"]
    for path, p in converted:
        finish_proposal(p, id_map)
        path.unlink()
        write(path.with_name(f"{p['id']}.yaml"), dump(p))
    report = root / "proposals" / "report.yaml"
    if report.exists() and converted:
        report.unlink()  # derived output of the last discovery run; the next run writes it again
        changed.append(str(report.relative_to(root)) + " (removed)")
    return changed


def main():
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT
    changed = migrate(root)
    if changed:
        print("converted:\n  " + "\n  ".join(changed))
    else:
        print("nothing to convert")


if __name__ == "__main__":
    main()
