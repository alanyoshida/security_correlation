"""Exporting the Neo4j graph to the JSON file `cogl verify` reads.

Needs the local Neo4j loaded with the synthetic data; skipped otherwise.
"""
import tempfile
import unittest
from pathlib import Path

from cogl import cli, verify
from context import export_graph
from context.stores import Graph, StoreError
from ontology import validate


class ExportGraph(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.graph = Graph()
            count = cls.graph.cypher("MATCH (n:Entity) RETURN count(n) AS n")[0]["n"]
        except (StoreError, OSError) as error:
            raise unittest.SkipTest(f"Neo4j not available: {error}")
        if not count:
            raise unittest.SkipTest("empty graph; run python3 -m context.load")

    def test_export_has_the_loaded_graph_and_no_defects(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "graph.json"
            n_nodes, n_edges = export_graph.export(self.graph.cypher, path)
            # 132 nodes and 236 edges of the inventory, plus, from attack-paths: the internet node and two entry
            # points (EXPOSES, ROUTES_TO, LOCATED_IN and the owner and business unit cascade: 12 edges) and the
            # crown jewel declaration (1 node, 2 DESIGNATES); and, from network-flows, two external endpoints and
            # three CONNECTS_TO edges summarising the flows.
            self.assertEqual((n_nodes, n_edges), (138, 253))
            nodes, edges = cli.read_graph_file(path)
            self.assertEqual(verify.verify(validate.load_model(), nodes, edges), [])


if __name__ == "__main__":
    unittest.main()
