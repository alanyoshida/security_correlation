"""The project's command that checks the graph in Neo4j (context/verify.py): exit
codes, JSON output and how the Neo4j rows become nodes and edges.
"""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from context import verify

COGL_TESTS = Path(__file__).resolve().parent.parent / "cogl" / "tests"
DATA = COGL_TESTS / "data"
sys.path.insert(0, str(COGL_TESTS))
from test_verify import graph  # noqa: E402  the small valid graph of the verifier tests


class CommandLine(unittest.TestCase):
    def run_main(self, nodes, edges, *args):
        rows = {verify.NODES_QUERY: [{"id": n["id"], "type": n["type"], "props": {**n["props"], "id": n["id"], "type": n["type"]}}
                                     for n in nodes],
                verify.EDGES_QUERY: edges}
        out = io.StringIO()
        with redirect_stdout(out):
            code = verify.main(["--ontology", self.folder.name, *args], run=lambda q: rows[q])
        return code, out.getvalue()

    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        (Path(cls.folder.name) / "ontology.yaml").write_text((DATA / "full_ontology.yaml").read_text(encoding="utf-8"),
                                                            encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_clean_graph_exits_zero(self):
        nodes, edges = graph()
        code, out = self.run_main(nodes, edges)
        self.assertEqual((code, out.strip()), (0, "no defects"))

    def test_defect_exits_non_zero_with_the_summary(self):
        nodes, edges = graph()
        del nodes[4]["props"]["region"]
        code, out = self.run_main(nodes, edges, "--json")
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(out)["summary"], {"D11": 1})


class ReadGraph(unittest.TestCase):
    def test_id_and_type_are_not_repeated_in_the_properties(self):
        rows = {verify.NODES_QUERY: [{"id": "x", "type": "Zone", "props": {"id": "x", "type": "Zone", "name": "z"}}],
                verify.EDGES_QUERY: [{"from": "x", "relationship": "ADJACENT_TO", "to": "x", "props": None}]}
        nodes, edges = verify.read_graph(lambda q: rows[q])
        self.assertEqual(nodes, [{"id": "x", "type": "Zone", "props": {"name": "z"}}])
        self.assertEqual(edges[0]["props"], {})


if __name__ == "__main__":
    unittest.main()
