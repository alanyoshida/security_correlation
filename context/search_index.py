"""Search keys of the entities: the id and the name in lower case, with a text index on each
(openspec/changes/entity-search-index).

The entity search finds a piece of the id or of the name anywhere, ignoring case. Neo4j does not index an
expression such as toLower(n.id), so each Entity node keeps the lower case values in search_id and search_name,
and a TEXT index on each serves CONTAINS. Every write of nodes sets the keys with SEARCH_SET; the clients of
Neo4j (context.stores.Graph and the Cypher screen) remove SEARCH_PROPS from the nodes they return.

Usage: python3 -m context.search_index   (creates the indexes and fills the keys of a graph loaded before)
"""
import sys

SEARCH_PROPS = ("search_id", "search_name")

# Appended to every "MERGE (n:Entity ...) SET n += ..." of the load, after the properties are set.
SEARCH_SET = "SET n.search_id = toLower(n.id), n.search_name = toLower(coalesce(n.name, ''))"

INDEXES = {
    "entity_search_id": "CREATE TEXT INDEX entity_search_id IF NOT EXISTS FOR (n:Entity) ON (n.search_id)",
    "entity_search_name": "CREATE TEXT INDEX entity_search_name IF NOT EXISTS FOR (n:Entity) ON (n.search_name)",
}

# The search: a union of the two indexed lookups ($q already in lower case). An OR between two properties
# would make the planner read every node.
MATCHES = ("CALL { MATCH (n:Entity) WHERE n.search_id CONTAINS $q RETURN n "
           "UNION MATCH (n:Entity) WHERE n.search_name CONTAINS $q RETURN n }")


def without_keys(value):
    """value with SEARCH_PROPS removed from every map in it (a node comes from Neo4j as its property map)."""
    if isinstance(value, dict):
        return {k: without_keys(v) for k, v in value.items() if k not in SEARCH_PROPS}
    if isinstance(value, list):
        return [without_keys(v) for v in value]
    return value


def ensure(graph):
    """Creates the text indexes, if missing."""
    for statement in INDEXES.values():
        graph.cypher(statement)


def fill(graph):
    """Sets the keys of the nodes that lack them or have them out of date. Returns how many changed."""
    ensure(graph)
    changed = graph.cypher(
        "MATCH (n:Entity) WHERE n.search_id IS NULL OR n.search_id <> toLower(n.id) "
        "OR n.search_name IS NULL OR n.search_name <> toLower(coalesce(n.name, '')) "
        f"{SEARCH_SET} RETURN count(n) AS n")[0]["n"]
    graph.cypher("CALL db.awaitIndexes(300)")  # the search uses the indexes only once they are online
    return changed


def main():
    from context.stores import Graph
    changed = fill(Graph())
    print(f"text indexes {', '.join(INDEXES)} in place; search keys set on {changed} node(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
