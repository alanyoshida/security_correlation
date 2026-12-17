"""What the two configuration history collectors share (openspec/changes/identity-provider-config, D2).

context/config_history.py (resources, AWS Config) and context/idp_history.py (identity providers) both read the
captured states of objects, compare each state with the previous one of the same object and write derived
sources, which their adapters load as any other source.
"""
import json


def get(item, path):
    """The value at a dotted path of a document; None when a part is missing."""
    value = item
    for part in path.split("."):
        if not isinstance(value, dict):
            return None
        value = value.get(part)
    return value


def text(value):
    """A setting as text: strings as they are, the rest as sorted JSON; nothing is the empty text."""
    if value in (None, "", [], {}):
        return ""
    return value if isinstance(value, str) else json.dumps(value, sort_keys=True, ensure_ascii=False)


def rederive_sources(graph, facts, raw_source, derive):
    """Derives the sources again from the raw index of the collector's source and reprocesses each one.

    derive(items, graph) -> {derived source: documents}. Used for data from outside, after a new capture."""
    from context.load import read_index, reload_source, reset_raw_index, write_raw

    items = read_index(facts, f"raw-{raw_source}")
    summary = {}
    for source, docs in derive(items, graph).items():
        index = reset_raw_index(facts, source)
        write_raw(facts, index, docs, 0)
        facts.call("POST", f"{index}/_refresh")
        summary[source] = {"documents": len(docs), **reload_source(source, graph, facts)}
    return {"items": len(items), "sources": summary}
