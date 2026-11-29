"""Cascading resolution of inheritable attributes (owner, BU).

Searches from the most specific to the most general: the resource itself, the
scope it is in, the groupings above and the organization. Each attribute is
resolved separately and keeps the level it came from. Pure function, without
database access.
"""

ATTRIBUTES = ("business_unit", "owner")


def resolve(resources, scopes, spreadsheet, attributes=ATTRIBUTES):
    """Resolves the attributes of each resource.

    resources:   [{"id", "name", "scope"}]          "scope" is the id of the resource's scope
    scopes:      {id: {"name", "level", "parent"}}  "level" is "scope", "group" or "organization"
    spreadsheet: [{"target_type", "scope", "name", <attributes>, "updated_at"}]
                 "scope" and "name" are names, as in the spreadsheet

    Returns (resolved, pending):
      resolved = {resource id: {attribute: {"value", "origin_level", "updated_at"}}}
      pending  = {"unmatched_rows": [...], "without_<attribute>": [ids]}
    """
    scope_by_name = {e["name"]: id_ for id_, e in scopes.items()}
    resources_by_key = {(r["scope"], r["name"]): r["id"] for r in resources}

    direct, by_scope, unmatched = {}, {}, []
    for row in spreadsheet:
        scope_id = scope_by_name.get(row.get("scope"))
        if scope_id is None:
            unmatched.append({**row, "reason": "unknown scope"})
        elif row.get("target_type") == "resource":
            resource_id = resources_by_key.get((scope_id, row.get("name")))
            if resource_id is None:
                unmatched.append({**row, "reason": "resource not found in the scope"})
            else:
                direct[resource_id] = row
        else:
            by_scope[scope_id] = row

    def chain(scope_id):
        seen = []
        while scope_id and scope_id not in seen:
            seen.append(scope_id)
            scope_id = scopes[scope_id].get("parent")
        return seen

    resolved = {}
    pending = {"unmatched_rows": unmatched}
    pending.update({f"without_{a}": [] for a in attributes})
    for resource in resources:
        candidates = []
        if resource["id"] in direct:
            candidates.append(("direct", direct[resource["id"]]))
        for scope_id in chain(resource["scope"]):
            if scope_id in by_scope:
                candidates.append((scopes[scope_id]["level"], by_scope[scope_id]))
        result = {}
        for attribute in attributes:
            for level, row in candidates:
                if row.get(attribute):
                    result[attribute] = {
                        "value": row[attribute],
                        "origin_level": level,
                        "updated_at": row.get("updated_at"),
                    }
                    break
            else:
                pending[f"without_{attribute}"].append(resource["id"])
        resolved[resource["id"]] = result
    return resolved, pending


def derive_from_execution(resolved, runs, built_from, attributes=ATTRIBUTES):
    """Attributes of images and repositories, inherited from the resources that run the code.

    Code has no place in the scope hierarchy, so it inherits from whoever runs
    it (level "execution"). If resources with different values run the same
    code, every value is kept: a finding in that code affects all those BUs.

    resolved:   output of resolve(), by resource id
    runs:       [(resource id, image id)]
    built_from: [(image id, repository id)]

    Returns (derived, pending):
      derived = {id: {attribute: {"values", "origin_level", "origin", "updated_at"}}}
      pending = {"code_without_<attribute>": [ids]}
    """
    runners = {}
    for resource, image in runs:
        runners.setdefault(image, set()).add(resource)
    for image, repo in built_from:
        runners.setdefault(image, set())
        runners.setdefault(repo, set()).update(runners[image])

    derived = {}
    pending = {f"code_without_{a}": [] for a in attributes}
    for entity in sorted(runners):
        result = {}
        for attribute in attributes:
            with_value = sorted(r for r in runners[entity] if attribute in resolved.get(r, {}))
            if not with_value:
                pending[f"code_without_{attribute}"].append(entity)
                continue
            sources = [resolved[r][attribute] for r in with_value]
            result[attribute] = {
                "values": sorted({f["value"] for f in sources}),
                "origin_level": "execution",
                "origin": with_value,
                "updated_at": max(f["updated_at"] or "" for f in sources) or None,
            }
        derived[entity] = result
    return derived, pending


def values(entry):
    """The values of a resolved attribute, direct or derived, always as a list."""
    return entry.get("values") or [entry["value"]]


def summary_by_level(resolved, attribute):
    """How many resources had the attribute resolved at each level."""
    count = {}
    for result in resolved.values():
        level = result.get(attribute, {}).get("origin_level", "no_answer")
        count[level] = count.get(level, 0) + 1
    return count
