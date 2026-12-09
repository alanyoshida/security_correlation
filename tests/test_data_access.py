"""Data access logs: facts only in Elasticsearch, found by the resource or by the identity, in a window
(openspec/changes/data-access-logs).

The search tests use a fake Elasticsearch that keeps the queries it received; the loaded scenario is in
tests/test_scenario.py.
"""
import unittest

from context import tools
from context.load import reload_source
from context.stores import Facts, Graph, StoreError
from context.toolbox import Toolbox
from ontology import validate

SOURCES = ("cloudtrail_data", "db_audit")


def stores_up():
    try:
        return Facts().call("GET", "data_access/_count")["count"] > 0
    except (StoreError, KeyError):
        return False

BUCKET = "arn:aws:s3:::comprovantes-pagamentos"
ROLE = "arn:aws:iam::222222222201:role/worker-conciliacao-role"
AT = "2026-11-20T03:12:00Z"


class FakeFacts:
    def __init__(self, total=3, hits=3):
        self.total, self.hits, self.searches = total, hits, []

    def search(self, index, body):
        self.searches.append((index, body))
        return {"hits": {"total": {"value": self.total},
                         "hits": [{"_source": {"context": {"id": f"A{i}"}}} for i in range(self.hits)]}}

    def call(self, method, path, body=None):  # the trial filter asks which facts are under trial
        return {"hits": {"hits": []}, "count": 0}


def group(**extra):
    return {"id": "g", "target": "start", "from": "DataAccess", "relationship": "TOUCHES", "to": "DataStore", **extra}


class Search(unittest.TestCase):
    def setUp(self):
        self.model = validate.load_model()

    def run_group(self, fact, ids, at=None, facts=None, limit=200):
        facts = facts or FakeFacts()
        traversal = {"start": [{"node": {"id": i}} for i in ids]}
        found, totals = tools.search_facts_with_totals(facts, self.model, {"facts": [fact]}, traversal,
                                                       limit=limit, at=at)
        index, body = facts.searches[0]
        return found, totals, index, body["query"]["bool"]["filter"], body

    def test_by_the_resource(self):
        _, _, index, filters, _ = self.run_group(group(), [BUCKET])
        self.assertEqual(index, "data_access")
        self.assertIn({"terms": {"context.target.id": [BUCKET]}}, filters)
        self.assertIn({"terms": {"context.type": ["DataAccess"]}}, filters)

    def test_by_the_actor(self):
        fact = group(relationship="PERFORMED_BY", to="Identity")
        _, _, _, filters, _ = self.run_group(fact, [ROLE])
        self.assertIn({"terms": {"context.actor.id": [ROLE]}}, filters)
        self.assertNotIn({"terms": {"context.target.id": [ROLE]}}, filters)

    def test_window_ends_at_the_investigation_time(self):
        _, _, _, filters, _ = self.run_group(group(within="P1D"), [BUCKET], at=AT)
        self.assertIn({"range": {"@timestamp": {"gte": "2026-11-19T03:12:00Z", "lte": AT}}}, filters)

    def test_no_time_no_window(self):
        _, _, _, filters, _ = self.run_group(group(within="P1D"), [BUCKET])
        self.assertFalse([f for f in filters if "range" in f])

    def test_no_within_no_window(self):
        _, _, _, filters, _ = self.run_group(group(), [BUCKET], at=AT)
        self.assertFalse([f for f in filters if "range" in f])

    def test_total_beyond_the_limit(self):
        found, totals, _, _, body = self.run_group(group(within="P1D"), [BUCKET], at=AT,
                                                   facts=FakeFacts(total=120, hits=2), limit=2)
        self.assertEqual((len(found["g"]), totals["g"]), (2, 120))
        self.assertTrue(body["track_total_hits"])
        self.assertEqual(body["sort"][0], {"@timestamp": "desc"})  # most recent first


@unittest.skipUnless(stores_up(), "stores with the synthetic data are not up")
class OutOfTheGraph(unittest.TestCase):
    """The access logs never reach Neo4j: reloading their sources leaves the graph as it was."""

    def setUp(self):
        self.graph, self.facts = Graph(), Facts()

    def graph_counts(self):
        return self.graph.cypher("MATCH (n:Entity) WITH count(n) AS nodes "
                                 "OPTIONAL MATCH (:Entity)-[r]->(:Entity) RETURN nodes, count(r) AS edges")[0]

    def test_reloading_the_sources_does_not_touch_the_graph(self):
        before = self.graph_counts()
        accesses = self.facts.call("GET", "data_access/_count")["count"]
        for source in SOURCES:
            summary = reload_source(source, self.graph, self.facts)
            self.assertEqual(summary["edges"], 0, source)
        self.assertEqual(self.graph_counts(), before)
        self.assertEqual(self.facts.call("GET", "data_access/_count")["count"], accesses)
        mine = self.graph.cypher("MATCH (:Entity)-[r]->(:Entity) WHERE r.source IN $sources RETURN count(r) AS n",
                                 sources=list(SOURCES))[0]["n"]
        self.assertEqual(mine, 0)

    def test_agent_counts_accesses_by_operation_and_actor(self):
        box = Toolbox(self.graph, self.facts)
        r = box.run("search_facts_query", {"index": "data_access", "size": 0, "query": {"bool": {"filter": [
            {"term": {"context.target.id": BUCKET}},
            {"range": {"@timestamp": {"gte": "2026-11-20T00:00:00Z", "lte": AT}}}],
            # The denied attempts are not accesses (cloudtrail-denied-calls).
            "must_not": [{"term": {"data_access.outcome": "failure"}}]}}, "aggs": {
            "operation": {"terms": {"field": "data_access.operation"}},
            "actor": {"terms": {"field": "context.actor.id"}}}})
        operations = {b["key"]: b["count"] for b in r["aggregations"]["operation"]["buckets"]}
        actors = {b["key"]: b["count"] for b in r["aggregations"]["actor"]["buckets"]}
        # 40 reads of api-checkout-role, one of the unknown role and one of api-antifraude-role (no permission).
        self.assertEqual(operations, {"read": 42, "delete": 60})
        self.assertEqual(actors[ROLE], 60)
        self.assertEqual(actors["arn:aws:iam::222222222201:role/api-checkout-role"], 40)
        self.assertEqual(actors["arn:aws:iam::222222222201:role/api-antifraude-role"], 1)
        self.assertEqual(r["total"], 102)

    def test_denied_attempts_carry_the_outcome(self):
        box = Toolbox(self.graph, self.facts)
        r = box.run("search_facts_query", {"index": "data_access", "size": 0, "query": {"bool": {"filter": [
            {"term": {"context.target.id": BUCKET}}, {"term": {"data_access.outcome": "failure"}}]}}, "aggs": {
            "actor": {"terms": {"field": "context.actor.id"}}, "error": {"terms": {"field": "data_access.error"}}}})
        self.assertEqual(r["total"], 2)
        self.assertEqual({b["key"]: b["count"] for b in r["aggregations"]["actor"]["buckets"]},
                         {"arn:aws:iam::222222222201:role/api-antifraude-role": 2})
        self.assertEqual({b["key"]: b["count"] for b in r["aggregations"]["error"]["buckets"]}, {"AccessDenied": 2})


if __name__ == "__main__":
    unittest.main()
