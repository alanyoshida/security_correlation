"""The split between the stores: the graph keeps structure, the facts store keeps events
(openspec/changes/storage-split-check, openspec/changes/storage-check-hubs).

The unit tests give evaluate() measured numbers; the integration test runs the check on the loaded synthetic
scenario and confirms that it wrote nothing.
"""
import io
import unittest
from contextlib import redirect_stdout

from context import storage_check
from context.stores import Facts, Graph, StoreError
from ontology import validate

SYNTHETIC_NODES = {"NetworkAddress": 53, "WorkloadIdentity": 15, "Scope": 13, "ExternalEndpoint": 2, "Bucket": 6}
SYNTHETIC_DEGREES = [
    {"relationship": "HAS_ADDRESS", "sources": 13, "targets": 53, "edges": 55, "max": 10},
    {"relationship": "ACCESSES", "sources": 16, "targets": 10, "edges": 23, "max": 2},
    {"relationship": "CONNECTS_TO", "sources": 2, "targets": 3, "edges": 3, "max": 2},
]


def stores_up():
    try:
        return Graph().cypher("MATCH (n:Entity) RETURN count(n) AS n")[0]["n"] > 0
    except (StoreError, KeyError, IndexError):
        return False


class Evaluate(unittest.TestCase):
    def test_synthetic_shape_has_no_warning(self):
        result = storage_check.evaluate(SYNTHETIC_NODES, SYNTHETIC_DEGREES, {"flows": 6, "data_access": 117})
        self.assertEqual(result["warnings"], [])
        first = result["graph"]["relationships"][0]
        self.assertEqual((first["relationship"], first["targets"], first["ratio"], first["average"], first["max"]),
                         ("HAS_ADDRESS", 53, 1.04, 4.23, 10))
        self.assertEqual(result["graph"]["nodes"], 89)
        self.assertEqual(result["graph"]["edges"], 81)
        self.assertEqual(result["facts"], {"data_access": 117, "flows": 6})

    def test_one_edge_per_event(self):
        degrees = SYNTHETIC_DEGREES + [{"relationship": "ACCESSED", "sources": 10, "targets": 20, "edges": 2000,
                                        "max": 450}]
        result = storage_check.evaluate(SYNTHETIC_NODES, degrees, {})
        self.assertEqual(len(result["warnings"]), 1)
        w = result["warnings"][0]
        self.assertEqual((w["kind"], w["relationship"], w["ratio"], w["sources"], w["targets"], w["limit"]),
                         ("edges_per_node", "ACCESSED", 100.0, 10, 20, 20))
        self.assertIn("grows with events", w["message"])

    def test_structure_hub_does_not_warn(self):
        # The x1000 volume: 4,000 EXPOSES edges from the single Internet node to 4,000 distinct resources.
        degrees = SYNTHETIC_DEGREES + [{"relationship": "EXPOSES", "sources": 1, "targets": 4000, "edges": 4000,
                                        "max": 4000}]
        result = storage_check.evaluate(SYNTHETIC_NODES, degrees, {})
        self.assertEqual(result["warnings"], [])
        hub = result["graph"]["relationships"][0]
        self.assertEqual((hub["relationship"], hub["ratio"], hub["average"], hub["max"]),
                         ("EXPOSES", 1.0, 4000.0, 4000))

    def test_limit_can_change(self):
        result = storage_check.evaluate(SYNTHETIC_NODES, SYNTHETIC_DEGREES, {}, max_average=1.1)
        self.assertEqual([w["relationship"] for w in result["warnings"]], ["ACCESSES"])

    def test_too_many_external_endpoints(self):
        nodes = {**SYNTHETIC_NODES, "ExternalEndpoint": 400}
        result = storage_check.evaluate(nodes, SYNTHETIC_DEGREES, {})
        w = result["warnings"][0]
        self.assertEqual((w["kind"], w["nodes"], w["total"]), ("external_endpoints", 400, 487))
        self.assertGreater(w["fraction"], 0.25)
        self.assertEqual(result["external_endpoints"]["nodes"], 400)

    def test_empty_graph(self):
        result = storage_check.evaluate({}, [], {})
        self.assertEqual((result["graph"]["nodes"], result["warnings"]), (0, []))

    def test_fact_indices_come_from_the_ontology(self):
        indices = storage_check.fact_indices(validate.load_model())
        self.assertEqual(indices, ["api_calls", "config_changes", "data_access", "findings", "flows", "incidents", "risks"])


class ReadOnlyGraph:
    """Counts the queries; refuses anything that is not a read."""

    def __init__(self, graph):
        self.graph, self.queries = graph, []

    def cypher(self, query, **parameters):
        self.queries.append(query)
        assert all(w not in query.upper() for w in ("CREATE", "MERGE", "SET ", "DELETE")), query
        return self.graph.cypher(query, **parameters)


class ReadOnlyFacts:
    def __init__(self, facts):
        self.facts, self.calls = facts, []

    def call(self, method, path, body=None):
        self.calls.append((method, path))
        assert method == "GET", (method, path)
        return self.facts.call(method, path, body)


@unittest.skipUnless(stores_up(), "Neo4j or Elasticsearch unavailable or empty")
class LoadedScenario(unittest.TestCase):
    def test_synthetic_load_has_no_warning_and_writes_nothing(self):
        graph, facts = ReadOnlyGraph(Graph()), ReadOnlyFacts(Facts())
        before = Graph().cypher("MATCH (n:Entity) OPTIONAL MATCH (n)-[r]->() RETURN count(DISTINCT n) AS n, "
                                "count(r) AS r")[0]
        out = io.StringIO()
        with redirect_stdout(out):
            code = storage_check.main([], graph=graph, facts=facts)
        self.assertEqual(code, 0, out.getvalue())
        self.assertIn("No warnings", out.getvalue())
        self.assertEqual(Graph().cypher("MATCH (n:Entity) OPTIONAL MATCH (n)-[r]->() RETURN count(DISTINCT n) AS n, "
                                        "count(r) AS r")[0], before)
        self.assertTrue(graph.queries and facts.calls)

    def test_warning_exits_with_one(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = storage_check.main(["--max-average", "1.1", "--json"], graph=Graph(), facts=Facts())
        self.assertEqual(code, 1)
        self.assertIn('"edges_per_node"', out.getvalue())


if __name__ == "__main__":
    unittest.main()
