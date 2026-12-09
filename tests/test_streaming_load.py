"""The load reads the raw sources in a stream and writes them in batches, with the same result as reading them
whole (openspec/changes/archive/2026-12-09-streaming-load).

The reader tests use files written here; the load tests reload the synthetic scenario into the project stores
and leave it loaded as before.
"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from context import load as context_load
from context.load import batches_of, iter_json_array
from context.stores import Facts, Graph, StoreError

SOURCE_DIR = Path(__file__).resolve().parent.parent / "data" / "synthetic"


def stores_up():
    try:
        return Facts().call("GET", "api_calls/_count")["count"] > 0 and (SOURCE_DIR / "graph.json").exists()
    except (StoreError, KeyError):
        return False


class Reader(unittest.TestCase):
    def read(self, text, chunk):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d, "raw.json")
            path.write_text(text, encoding="utf-8")
            return list(iter_json_array(path, chunk))

    def test_same_documents_and_order_as_the_whole_file(self):
        docs = [{"id": i, "text": "x" * (i % 7) * 40, "values": [1, 2.5, None, True], "ç": "ação"}
                for i in range(300)]
        for text in (json.dumps(docs), json.dumps(docs, indent=1, ensure_ascii=False)):
            for chunk in (5, 64, 4096):  # documents cross the border of the block
                self.assertEqual(self.read(text, chunk), docs, chunk)

    def test_empty_and_scalars(self):
        self.assertEqual(self.read("", 4), [])
        self.assertEqual(self.read(" [ ] ", 2), [])
        self.assertEqual(self.read("[12345, \"y\", 6]", 2), [12345, "y", 6])  # a number split by the block

    def test_not_an_array_or_not_closed(self):
        with self.assertRaises(ValueError):
            self.read("{\"a\": 1}", 4)
        with self.assertRaises(ValueError):
            self.read("[{\"a\": 1}", 4)

    def test_batches_never_pass_the_size(self):
        sizes = [len(b) for b in batches_of(iter(range(23)), 5)]
        self.assertEqual(sizes, [5, 5, 5, 5, 3])
        self.assertEqual(list(batches_of([], 5)), [])


@unittest.skipUnless(stores_up(), "stores with the synthetic data are not up")
class SyntheticLoad(unittest.TestCase):
    """A batch smaller than the sources gives the same load as the default batch."""

    @staticmethod
    def essence(summary):
        return {k: summary[k] for k in ("neo4j", "elasticsearch", "pending", "defects", "consistent",
                                        "adapter_edges", "fact_files", "raw")}

    def test_small_batch_gives_the_same_load(self):
        batches, apply = [], context_load.apply

        def spy(ad, docs, *args, **kwargs):
            batches.append(len(docs))
            return apply(ad, docs, *args, **kwargs)

        with mock.patch.object(context_load, "apply", spy):
            small = context_load.load(SOURCE_DIR, batch_size=7)
        pending_small = (SOURCE_DIR / "pending.json").read_text(encoding="utf-8")
        default = context_load.load(SOURCE_DIR)  # leaves the scenario loaded as usual
        self.assertEqual(self.essence(small), self.essence(default))
        self.assertEqual(pending_small, (SOURCE_DIR / "pending.json").read_text(encoding="utf-8"))
        self.assertTrue(default["consistent"])
        self.assertLessEqual(max(batches), 7)
        self.assertGreater(len(batches), len(list((SOURCE_DIR / "raw").glob("*.json"))))  # more than one per source

    def test_reload_one_source_page_by_page(self):
        graph, facts = Graph(), Facts()
        count = lambda: graph.cypher("MATCH (n:Entity) WITH count(n) AS n "
                                     "OPTIONAL MATCH (:Entity)-[r]->(:Entity) RETURN n, count(r) AS r")[0]
        before = count()
        with mock.patch.object(context_load, "RAW_BATCH", 2):
            summary = context_load.reload_source("cloudtrail_management", graph, facts)
        self.assertEqual((summary["facts"], summary["edges"]), (5, 0))
        self.assertEqual(count(), before)
        self.assertEqual(facts.call("GET", "api_calls/_count")["count"], 5)


if __name__ == "__main__":
    unittest.main()
