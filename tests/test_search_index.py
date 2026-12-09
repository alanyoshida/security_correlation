"""Search keys and text indexes of the entity search (openspec/changes/entity-search-index).

The unit tests check the removal of the keys; the others need the stores with the synthetic data.
"""
import unittest

from context import search_index
from context.stores import Graph, StoreError, _request


def stores_ready():
    try:
        return Graph().cypher("MATCH (n:Entity) RETURN count(n) AS n")[0]["n"] > 0
    except (StoreError, KeyError, IndexError):
        return False


class WithoutKeys(unittest.TestCase):
    def test_keys_leave_every_map(self):
        row = [{"id": "a", "name": "A", "search_id": "a", "search_name": "a"},
               [{"id": "b", "search_id": "b"}], "search_id", 3]
        self.assertEqual(search_index.without_keys(row), [{"id": "a", "name": "A"}, [{"id": "b"}], "search_id", 3])


def plan_operators(graph, query, **parameters):
    body = {"statements": [{"statement": f"EXPLAIN {query}", "parameters": parameters}]}
    plan = _request(f"{graph.url}/db/neo4j/tx/commit", graph.user, graph.password, "POST", body)["results"][0]["plan"]

    def walk(p):
        yield p["operatorType"].split("@")[0], str(p.get("arguments", {}).get("Details", ""))
        for child in p.get("children", []):
            yield from walk(child)
    return list(walk(plan["root"]))


@unittest.skipUnless(stores_ready(), "stores with the synthetic data are not up")
class OnTheGraph(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph = Graph()
        cls.graph.cypher("CALL db.awaitIndexes(120)")

    def test_indexes_are_text_and_online(self):
        rows = self.graph.cypher("SHOW INDEXES YIELD name, type, state, labelsOrTypes, properties "
                                 "WHERE name IN $names RETURN name, type, state, labelsOrTypes, properties",
                                 names=list(search_index.INDEXES))
        self.assertEqual({r["name"]: (r["type"], r["state"], r["labelsOrTypes"], r["properties"]) for r in rows}, {
            "entity_search_id": ("TEXT", "ONLINE", ["Entity"], ["search_id"]),
            "entity_search_name": ("TEXT", "ONLINE", ["Entity"], ["search_name"])})

    def test_plan_uses_the_indexes(self):
        ops = plan_operators(self.graph, f"{search_index.MATCHES} WITH n RETURN count(n) AS n", q="checkout")
        names = [o for o, _ in ops]
        self.assertEqual(names.count("NodeIndexContainsScan"), 2, ops)
        self.assertNotIn("NodeByLabelScan", names)
        self.assertNotIn("AllNodesScan", names)

    def test_every_node_has_the_keys(self):
        missing = self.graph.cypher(
            "MATCH (n:Entity) WHERE n.search_id IS NULL OR n.search_name IS NULL "
            "OR n.search_id <> toLower(n.id) RETURN count(n) AS n")[0]["n"]
        self.assertEqual(missing, 0)
        for label in ("CrownJewel", "ExternalEndpoint"):
            n = self.graph.cypher(f"MATCH (n:Entity:{label}) WHERE n.search_id IS NOT NULL RETURN count(n) AS n")
            self.assertGreater(n[0]["n"], 0, label)

    def test_fill_a_graph_without_keys_twice(self):
        ids = [r["id"] for r in self.graph.cypher("MATCH (n:Entity) RETURN n.id AS id ORDER BY n.id LIMIT 5")]
        try:
            self.graph.cypher("MATCH (n:Entity) WHERE n.id IN $ids REMOVE n.search_id, n.search_name", ids=ids)
            self.assertEqual(search_index.fill(self.graph), 5)
            self.assertEqual(search_index.fill(self.graph), 0)
        finally:
            search_index.fill(self.graph)

    def test_keys_do_not_leave_the_client(self):
        node = self.graph.cypher("MATCH (n:Entity) RETURN n LIMIT 1")[0]["n"]
        self.assertFalse(set(node) & set(search_index.SEARCH_PROPS))
        self.assertEqual(self.graph.cypher("MATCH (n:Entity) WHERE n.search_id CONTAINS 'checkout' "
                                           "RETURN count(n) AS n")[0]["n"] > 0, True)


if __name__ == "__main__":
    unittest.main()
