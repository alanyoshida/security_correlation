"""Graph and ontology endpoints of the portal (spec graph-visualization; tasks 3.3 to 3.6).

Need the stores with the synthetic data (python3 -m synthetic.generate && python3 -m context.load);
skipped otherwise. The edges under trial and the extra history are made by the test and removed.
"""
import json
import shutil
import subprocess
import tempfile
import unittest
import uuid
from pathlib import Path

import yaml
from fastapi.testclient import TestClient

from context.stores import Facts, Graph, StoreError
from context.verify import read_graph
from cogl.verify import verify
from ontology import validate
from portal.api.app import create_app
from portal.api.graph import screen_query
from tests.portal_support import SETTINGS, Keys, MemoryAudit

ROOT = Path(__file__).resolve().parent.parent
SCENARIO = ROOT / "data" / "synthetic" / "scenario.json"


def stores_ready():
    if not SCENARIO.exists():
        return False
    try:
        return Graph().cypher("MATCH (n:Entity) RETURN count(n) AS n")[0]["n"] > 0 and bool(
            Facts().call("GET", "findings/_count"))
    except StoreError:
        return False


class Screen(unittest.TestCase):
    def test_allowed(self):
        for q in ("MATCH (n:Workload) RETURN n.name LIMIT 5", "CALL db.labels()",
                  "MATCH (n) WHERE n.name = 'SHOW me' RETURN n", "MATCH (n) RETURN n.show, n.`use`",
                  "MATCH (n) CALL { WITH n RETURN n.id AS x } RETURN x"):
            self.assertIsNone(screen_query(q), q)

    def test_refused(self):
        for q in ("CALL dbms.listConfig()", "LOAD CSV FROM 'file:///etc/passwd' AS l RETURN l", "SHOW USERS",
                  "call apoc.create.node(['X'], {})", "USE system MATCH (n) RETURN n",
                  "MATCH (n) // CALL db.labels()\nCALL db.ping() RETURN 1"):
            self.assertIsNotNone(screen_query(q), q)


@unittest.skipUnless(stores_ready(), "stores with the synthetic data are not up")
class Endpoints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = json.loads(SCENARIO.read_text(encoding="utf-8"))
        cls.e = cls.c["expected"]
        cls.keys, cls.audit = Keys(), MemoryAudit()
        cls.app = create_app(settings=SETTINGS, keys=cls.keys, audit=cls.audit)
        cls.client = TestClient(cls.app)
        cls.graph = Graph()
        cls.proposal = f"test-{uuid.uuid4().hex[:8]}"
        # An edge under trial from the workload to the repository, as discovery.trial would write it.
        cls.graph.cypher(
            "MATCH (a:Entity {id: $a}), (b:Entity {id: $b}) "
            "CREATE (a)-[:BUILT_FROM {source: 'test', since: '2026-01-01T00:00:00Z', load_state: 'in_trial', "
            "proposal: $p}]->(b)", a=cls.e["resource"], b=cls.e["repository"], p=cls.proposal)

    @classmethod
    def tearDownClass(cls):
        cls.graph.cypher("MATCH ()-[r {proposal: $p}]->() DELETE r", p=cls.proposal)
        cls.app.state.neo4j.close()

    def get(self, path, role="reader", **params):
        return self.client.get(path, params=params, headers=self.keys.header(role))

    def post(self, path, body, role="reader"):
        return self.client.post(path, json=body, headers=self.keys.header(role))

    # 3.3
    def test_search(self):
        found = self.get("/api/entities", q="api-checkout").json()["entities"]
        self.assertIn(self.e["resource"], [n["id"] for n in found])
        self.assertEqual(self.get("/api/entities", q="api-checkout", type="Not A Type").status_code, 422)

    def test_search_by_index(self):
        """A piece anywhere, any case, exact first, type and total, keys hidden (entity-search-index)."""
        found = self.get("/api/entities", q="CHECKOUT").json()
        ids = [n["id"] for n in found["entities"]]
        self.assertIn("arn:aws:iam::222222222201:role/api-checkout-role", ids)
        self.assertIn(self.e["resource"], ids)
        self.assertEqual(found["total"], 9)
        for n in found["entities"]:
            self.assertFalse(set(n["props"]) & {"search_id", "search_name"}, n)
        exact = self.get("/api/entities", q="api-checkout").json()["entities"]
        self.assertEqual(exact[0]["name"], "api-checkout")
        middle = self.get("/api/entities", q="heckout-rol").json()
        self.assertEqual(middle["total"], 2)
        buckets = self.get("/api/entities", q="PAGAMENTOS", type="Bucket", limit=1).json()
        self.assertEqual((len(buckets["entities"]), buckets["total"]), (1, 1))
        self.assertEqual(buckets["entities"][0]["id"], "arn:aws:s3:::comprovantes-pagamentos")
        some = self.get("/api/entities", q="S-", type="Bucket", limit=2).json()  # datasets-, comprovantes-, etiquetas-, logs-
        self.assertEqual((len(some["entities"]), some["total"]), (2, 4))

    def test_expand_the_workload(self):
        r = self.get("/api/entities/neighbors", id=self.e["resource"]).json()
        ids = {n["id"] for n in r["nodes"]}
        for key in ("cluster", "image", "scope", "address"):
            self.assertIn(self.e[key], ids, key)
        for edge in r["edges"]:
            self.assertIn("source", edge)
            self.assertIn("since", edge)
        address = next(x for x in r["edges"] if x["to"] == self.e["address"])
        self.assertEqual(address["relationship"], "HAS_ADDRESS")
        self.assertIn("until", address)

    def test_limit_and_filter(self):
        r = self.get("/api/entities/neighbors", id=self.e["resource"], limit=3).json()
        self.assertEqual(r["shown"], 3)
        self.assertGreater(r["total"], 3)
        self.assertEqual(sum(r["by_relationship"].values()), r["total"])
        only = self.get("/api/entities/neighbors", id=self.e["resource"], relationship="HAS_ADDRESS").json()
        self.assertEqual({x["relationship"] for x in only["edges"]}, {"HAS_ADDRESS"})
        self.assertEqual(only["total"], r["by_relationship"]["HAS_ADDRESS"])
        self.assertEqual(self.get("/api/entities/neighbors", id="no such id").status_code, 404)

    def test_trial_edges_only_with_their_proposal(self):
        def built_from(**params):
            r = self.get("/api/entities/neighbors", id=self.e["resource"], relationship="BUILT_FROM", **params)
            return r.json()["edges"]
        self.assertEqual(built_from(), [])
        self.assertEqual(built_from(proposal="other-proposal"), [])
        edges = built_from(proposal=self.proposal)
        self.assertEqual(len(edges), 1)
        self.assertTrue(edges[0]["in_trial"])
        self.assertEqual(edges[0]["proposal"], self.proposal)

    # 3.4
    def traversal(self, **body):
        return self.post("/api/traversal", {"value": self.c["ip"], "at": self.c["at"], **body}).json()

    def test_ip_scenario_hops(self):
        r = self.traversal(network=self.e["network"])
        self.assertFalse(r["ambiguous"])
        hops = {h["id"]: h for h in r["hops"]}
        self.assertEqual([h["id"] for h in r["hops"]][:3], ["resource", "scope", "hierarchy"])
        single = {"resource": "resource", "scope": "scope", "cluster": "cluster", "image": "image",
                  "repository": "repository", "identity": "identity"}
        for hop, key in single.items():
            self.assertEqual([n["id"] for n in hops[hop]["nodes"]], [self.e[key]], hop)
        self.assertEqual(sorted(n["id"] for n in hops["reach"]["nodes"]), sorted(self.e["reach"]))
        self.assertEqual(hops["identity"]["relationship"], "USES_IDENTITY")
        self.assertEqual(sum(h["queries"] for h in r["hops"]) + 1, r["queries"]["graph"])
        self.assertEqual(sorted(f["id"] for f in r["facts"]["previous_incidents"]),
                         self.e["facts"]["previous_incidents"])

    def test_ambiguous_ip(self):
        r = self.traversal()
        self.assertTrue(r["ambiguous"])
        self.assertEqual(sorted(c["id"] for c in r["candidates"]), sorted(self.c["traps"]["without_scope_hint"]))
        self.assertEqual(r["hops"], [])

    def test_unknown_pattern(self):
        self.assertEqual(self.post("/api/traversal", {"value": "x", "technique": "T9999"}).status_code, 404)

    # 3.5
    def counts(self):
        return self.graph.cypher("MATCH (n) WITH count(n) AS n MATCH ()-[r]->() RETURN n, count(r) AS r")[0]

    def test_cypher_read(self):
        r = self.post("/api/cypher", {"query": "MATCH (n:Workload) RETURN n.name AS name LIMIT 5"}, "tester")
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual(body["columns"], ["name"])
        self.assertEqual(body["row_count"], 5)
        self.assertIn("elapsed_ms", body)
        graph = self.post("/api/cypher", {"query": "MATCH (a:Workload)-[r:RUNS_ON]->(b) RETURN a, r, b"},
                          "tester").json()["graph"]
        self.assertTrue(graph["nodes"])
        self.assertEqual({e["relationship"] for e in graph["edges"]}, {"RUNS_ON"})

    def test_cypher_needs_tester(self):
        self.assertEqual(self.post("/api/cypher", {"query": "RETURN 1"}, "reader").status_code, 403)

    def test_cypher_writes_are_refused_and_recorded(self):
        before = self.counts()
        for q in ("CREATE (n:PortalTest) RETURN n", "MATCH (n:Entity) WITH n LIMIT 1 SET n.portal_test = 1",
                  "MATCH (n:Entity) WITH n LIMIT 1 DETACH DELETE n", "MERGE (n:PortalTest {k: 1})",
                  "MATCH (n:Entity) WITH n LIMIT 1 REMOVE n.name", "CALL db.createLabel('PortalTest')"):
            r = self.post("/api/cypher", {"query": q}, "tester")
            self.assertEqual(r.status_code, 403, q)
            last = self.audit.records[-1]
            self.assertEqual((last["action"], last["result"], last["query"], last["person"]),
                             ("cypher", "refused", q, "tester"))
        self.assertEqual(self.counts(), before)

    def test_cypher_row_limit(self):
        r = self.post("/api/cypher", {"query": "UNWIND range(1, 5000) AS x RETURN x"}, "tester").json()
        self.assertEqual(r["row_count"], 1000)
        self.assertTrue(r["truncated"])

    def test_cypher_accepted_is_recorded(self):
        self.post("/api/cypher", {"query": "RETURN 42 AS answer"}, "tester")
        last = self.audit.records[-1]
        self.assertEqual((last["result"], last["query"]), ("ok", "RETURN 42 AS answer"))

    # 3.6
    def test_ontology(self):
        r = self.get("/api/ontology").json()
        types = {t["name"]: t for t in r["types"]}
        self.assertEqual(types["Workload"]["lineage"], ["Workload", "Compute", "Resource"])
        self.assertIn("Workload", types["Compute"]["children"])
        rels = {x["name"]: x for x in r["relationships"]}
        self.assertIn("Workload", rels["USES_IDENTITY"]["from_types"])
        self.assertIn("T1071", [p["technique"] for p in r["patterns"]])

    def test_defects_match_context_verify(self):
        # The defects come from the background computation (background-computations); in memory here, so the
        # test does not read nor write the results of the real portal.
        from context import computations
        from discovery.workspace import Workspace
        from portal.api.computations import Watcher
        from portal.api.jobs import Jobs, MemoryJobStore
        jobs = Jobs(MemoryJobStore())
        self.app.state.computations = Watcher(jobs, Workspace(), Graph, Facts, computations.MemoryResults(),
                                              computations.MemoryMarks(), interval=0)
        pending = self.get("/api/ontology/defects").json()
        self.assertTrue(pending["computed"]["pending"])
        jobs.wait(pending["computed"]["running"], 60)
        r = self.get("/api/ontology/defects").json()
        expected = verify(validate.load_model(), *read_graph(Graph().cypher))
        self.assertEqual(len(r["defects"]), len(expected))
        self.assertEqual(r["nodes"], self.counts()["n"])


class History(unittest.TestCase):
    """The history endpoint on a copy of the ontology in its own git repository."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        shutil.copytree(ROOT / "ontology", self.tmp / "ontology", ignore=shutil.ignore_patterns("__pycache__"))
        run = lambda *a: subprocess.run(["git", "-C", str(self.tmp), *a], check=True, capture_output=True)
        run("init", "-q")
        run("-c", "user.name=t", "-c", "user.email=t@t.test", "add", ".")
        run("-c", "user.name=t", "-c", "user.email=t@t.test", "commit", "-qm", "base")
        entry = {"version": "0.3.0", "proposal": "rel-0123456789", "kind": "new_relationship", "source": "source_x",
                 "summary": "x", "approved_by": "Test Approver <approver@portal.test>",
                 "at": "2026-11-29T12:00:00Z", "relationship": "USES_IDENTITY"}
        (self.tmp / "ontology" / "history.yaml").write_text(yaml.safe_dump([entry]), encoding="utf-8")
        run("add", ".")
        run("-c", "user.name=Test Approver", "-c", "user.email=approver@portal.test", "commit", "-qm",
            "ontology: approve rel-0123456789 (new_relationship)\n\nx")
        self.commit = subprocess.run(["git", "-C", str(self.tmp), "rev-parse", "HEAD"], capture_output=True,
                                     text=True).stdout.strip()
        self.keys = Keys()
        app = create_app(settings=SETTINGS, keys=self.keys, audit=MemoryAudit())
        app.state.ontology_dir = self.tmp / "ontology"
        app.state.repository = self.tmp
        self.client = TestClient(app)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_approved_version_appears(self):
        r = self.client.get("/api/ontology/history", headers=self.keys.header("reader")).json()
        self.assertEqual(len(r["versions"]), 1)
        v = r["versions"][0]
        self.assertEqual((v["proposal"], v["approved_by"], v["commit"]),
                         ("rel-0123456789", "Test Approver <approver@portal.test>", self.commit))


if __name__ == "__main__":
    unittest.main()
