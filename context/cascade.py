"""Cascading resolution of inheritable attributes (owner, BU).

Searches from the most specific to the most general: the resource itself, the
scope it is in, the groupings above and the organization. Each attribute is
resolved separately and keeps the level it came from. Pure function, without
database access.
"""

ATTRIBUTES = ("bu", "dono")


def resolve(resources, scopes, spreadsheet, attributes=ATTRIBUTES):
    """Resolves the attributes of each resource.

    resources:   [{"id", "nome", "escopo"}]         "escopo" is the id of the resource's scope
    scopes:      {id: {"nome", "nivel", "pai"}}      "nivel" is "escopo", "agrupador" or "organizacao"
    spreadsheet: [{"tipo_alvo", "escopo", "nome", <attributes>, "atualizado_em"}]
                 "escopo" and "nome" are names, as in the spreadsheet

    Returns (resolved, pending):
      resolved = {resource id: {attribute: {"valor", "nivel_de_origem", "atualizado_em"}}}
      pending  = {"linhas_sem_correspondencia": [...], "sem_<attribute>": [ids]}
    """
    scope_by_name = {e["nome"]: id_ for id_, e in scopes.items()}
    resources_by_key = {(r["escopo"], r["nome"]): r["id"] for r in resources}

    direct, by_scope, unmatched = {}, {}, []
    for row in spreadsheet:
        scope_id = scope_by_name.get(row.get("escopo"))
        if scope_id is None:
            unmatched.append({**row, "motivo": "escopo desconhecido"})
        elif row.get("tipo_alvo") == "recurso":
            resource_id = resources_by_key.get((scope_id, row.get("nome")))
            if resource_id is None:
                unmatched.append({**row, "motivo": "recurso não encontrado no escopo"})
            else:
                direct[resource_id] = row
        else:
            by_scope[scope_id] = row

    def chain(scope_id):
        seen = []
        while scope_id and scope_id not in seen:
            seen.append(scope_id)
            scope_id = scopes[scope_id].get("pai")
        return seen

    resolved = {}
    pending = {"linhas_sem_correspondencia": unmatched}
    pending.update({f"sem_{a}": [] for a in attributes})
    for resource in resources:
        candidates = []
        if resource["id"] in direct:
            candidates.append(("direto", direct[resource["id"]]))
        for scope_id in chain(resource["escopo"]):
            if scope_id in by_scope:
                candidates.append((scopes[scope_id]["nivel"], by_scope[scope_id]))
        result = {}
        for attribute in attributes:
            for level, row in candidates:
                if row.get(attribute):
                    result[attribute] = {
                        "valor": row[attribute],
                        "nivel_de_origem": level,
                        "atualizado_em": row.get("atualizado_em"),
                    }
                    break
            else:
                pending[f"sem_{attribute}"].append(resource["id"])
        resolved[resource["id"]] = result
    return resolved, pending


def derive_from_execution(resolved, runs, built_from, attributes=ATTRIBUTES):
    """Attributes of images and repositories, inherited from the resources that run the code.

    Code has no place in the scope hierarchy, so it inherits from whoever runs
    it (level "execucao"). If resources with different values run the same
    code, every value is kept: a finding in that code affects all those BUs.

    resolved:   output of resolve(), by resource id
    runs:       [(resource id, image id)]
    built_from: [(image id, repository id)]

    Returns (derived, pending):
      derived = {id: {attribute: {"valores", "nivel_de_origem", "origem", "atualizado_em"}}}
      pending = {"codigo_sem_<attribute>": [ids]}
    """
    runners = {}
    for resource, image in runs:
        runners.setdefault(image, set()).add(resource)
    for image, repo in built_from:
        runners.setdefault(image, set())
        runners.setdefault(repo, set()).update(runners[image])

    derived = {}
    pending = {f"codigo_sem_{a}": [] for a in attributes}
    for entity in sorted(runners):
        result = {}
        for attribute in attributes:
            with_value = sorted(r for r in runners[entity] if attribute in resolved.get(r, {}))
            if not with_value:
                pending[f"codigo_sem_{attribute}"].append(entity)
                continue
            sources = [resolved[r][attribute] for r in with_value]
            result[attribute] = {
                "valores": sorted({f["valor"] for f in sources}),
                "nivel_de_origem": "execucao",
                "origem": with_value,
                "atualizado_em": max(f["atualizado_em"] or "" for f in sources) or None,
            }
        derived[entity] = result
    return derived, pending


def values(entry):
    """The values of a resolved attribute, direct or derived, always as a list."""
    return entry.get("valores") or [entry["valor"]]


def summary_by_level(resolved, attribute):
    """How many resources had the attribute resolved at each level."""
    count = {}
    for result in resolved.values():
        level = result.get(attribute, {}).get("nivel_de_origem", "sem_resposta")
        count[level] = count.get(level, 0) + 1
    return count
