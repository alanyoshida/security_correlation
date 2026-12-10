"""Investigation agent (openspec/changes/investigation-agent, tasks 2.6, 2.7, 3.3 and 4.6).

The model is scripted (FakeClient): no network, no key. The tools are the real ones on the
synthetic data; those tests are skipped when the stores are not up.
"""
import json
import unittest
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from context import facts_query as fq
from context import toolbox
from context.stores import Facts, Graph
from portal.api import investigate as inv
from portal.api.app import create_app
from portal.api.jobs import Jobs, MemoryJobStore
from portal.api.results import MemoryResults
from tests.portal_support import SETTINGS, Keys, MemoryAudit
from tests.test_incident_mcp import tree
from tests.test_portal_agent import FakeClient, response, text, tool
from tests.test_portal_graph import SCENARIO, stores_ready

ROOT = Path(__file__).resolve().parent.parent


class Validator(unittest.TestCase):
    def test_allowed_subset_passes(self):
        fq.check({"bool": {"filter": [{"term": {"context.state": "open"}}, {"terms": {"context.type": ["CodeFinding"]}},
                                      {"range": {"@timestamp": {"gte": "2026-01-01"}}}, {"exists": {"field": "x"}}],
                           "should": [{"match": {"title": "SQL"}}], "minimum_should_match": 1}},
                 {"by": {"terms": {"field": "vulnerability.severity", "size": 50},
                         "aggs": {"n": {"cardinality": {"field": "context.target.id"}}}}}, 50)

    def test_refusals_say_where(self):
        for query, aggs, size, where in [
            ({"bool": {"filter": [{"script": {"script": "x"}}]}}, None, 5, "query.bool.filter[0].script"),
            ({"function_score": {}}, None, 5, "query.function_score"),
            ({"range": {"x": {"gte": 1, "boost": 2}}}, None, 5, "query.range.x.boost"),
            ({"term": {"_index": "portal-audit"}}, None, 5, "query.term"),
            (None, {"a": {"terms": {"field": "x", "size": 60}}}, 5, "aggs.a.terms.size"),
            (None, {"a": {"scripted_metric": {}}}, 5, "aggs.a"),
            (None, None, 500, "size"),
        ]:
            with self.subTest(where=where):
                with self.assertRaises(fq.QueryRefused) as refused:
                    fq.check(query, aggs, size)
                self.assertTrue(str(refused.exception).startswith(where + ":"), str(refused.exception))

    def test_missing_aggregation(self):
        fq.check(None, {"sem_bu": {"missing": {"field": "context.business_unit"}}}, 0)
        self.assertEqual(fq.buckets_view({"sem_bu": {"doc_count": 11}}), {"sem_bu": {"count": 11}})

    def test_buckets_view_keeps_the_other_count(self):
        view = fq.buckets_view({"sev": {"sum_other_doc_count": 7, "buckets": [{"key": "high", "doc_count": 3}]},
                                "n": {"value": 4}})
        self.assertEqual(view, {"sev": {"buckets": [{"key": "high", "count": 3}], "other": 7}, "n": {"value": 4}})


class History(unittest.TestCase):
    def test_new_question_and_continuation(self):
        self.assertEqual(inv.next_messages({"messages": []}, "oi"), [{"role": "user", "content": "oi"}])
        after = {"messages": [{"role": "user", "content": "a"}, {"role": "assistant", "content": [{"type": "tool_use"}]},
                              {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "d", "content": "received"}]}]}
        msgs = inv.next_messages(after, "e agora?")
        self.assertEqual(len(msgs), 3)
        self.assertEqual(msgs[-1]["content"][-1], {"type": "text", "text": "e agora?"})

    def test_reply_and_change_of_subject(self):
        session = {"messages": [{"role": "user", "content": "q"}, {"role": "assistant", "content": []}],
                   "pending": {"tool_use_id": "ask", "input": {}, "results": [{"type": "tool_result", "tool_use_id": "t"}]}}
        reply = inv.next_messages(session, reply="vpc-a")[-1]["content"]
        self.assertEqual([b.get("tool_use_id") for b in reply], ["t", "ask"])
        self.assertEqual(reply[-1]["content"], "vpc-a")
        other = inv.next_messages(session, text="outra coisa")[-1]["content"]
        self.assertEqual((other[1]["content"], other[2]["text"]), (inv.NO_ANSWER, "outra coisa"))

    def test_old_big_results_are_left_out(self):
        big = {"type": "tool_result", "tool_use_id": "x", "content": "x" * (inv.OLD_RESULT_BYTES + 1)}
        msgs = [{"role": "user", "content": [big]}, {"role": "assistant", "content": []}, {"role": "user", "content": [big]}]
        out = inv.trimmed(msgs, keep_from=2)
        self.assertIn("left out", out[0]["content"][0]["content"])
        self.assertEqual(out[2]["content"][0]["content"], big["content"])

    def test_thinking_of_earlier_runs_is_left_out_and_the_run_being_continued_is_kept(self):
        # A thinking block is bound to the exact content before it: once earlier content changes (a big
        # result trimmed), the block must go. The run being continued keeps everything unchanged.
        think = {"type": "thinking", "thinking": "...", "signature": "sig"}
        msgs = [{"role": "user", "content": "q1"},
                {"role": "assistant", "content": [think, {"type": "tool_use", "id": "a", "name": "x", "input": {}}]},
                {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "a", "content": "y" * 30000}]},
                {"role": "assistant", "content": [think, {"type": "tool_use", "id": "b", "name": "ask_user", "input": {}}]}]
        out = inv.trimmed(msgs, keep_from=3)
        self.assertEqual([b["type"] for b in out[1]["content"]], ["tool_use"])
        self.assertIn("left out", out[2]["content"][0]["content"])
        self.assertEqual(out[3], msgs[3])
        self.assertEqual(inv.trimmed(msgs, keep_from=3), out)  # deterministic

    def test_answer_check(self):
        a = inv.checked_answer({"markdown": "m", "cited_ids": ["a", "b", "a"], "unanswered": []}, {"a"})
        self.assertEqual((a["cited_ids"], a["unverified_ids"]), (["a", "b"], ["b"]))

    def test_tools_out_of_the_mcp_server(self):
        names = [t["name"] for t in inv.tools()]
        self.assertEqual(names[-2:], ["ask_user", "answer"])
        for name in ("run_cypher", "search_facts_query", "show_graph"):
            self.assertIn(name, names)
            self.assertNotIn(name, toolbox.TOOL_NAMES)
        self.assertIn("cache_control", inv.tools()[-1])


def plan(id_="p1", types=("Workload", "Identity"), relationships=("USES_IDENTITY",), stores=("graph",),
         approach="cypher"):
    """The plan the agent declares before querying (openspec/changes/ontology-grounded-agents)."""
    return response("tool_use", tool("declare_plan", id_, types=list(types), relationships=list(relationships),
                                     stores=list(stores), approach=approach, reason="r"))


class SessionHarness(unittest.TestCase):
    """An app with an in-memory session store and a scripted model (shared by the main agent and the specialists)."""

    @classmethod
    def setUpClass(cls):
        cls.c = json.loads(SCENARIO.read_text(encoding="utf-8"))
        cls.e = cls.c["expected"]

    def setUp(self):
        self.fake = FakeClient([])
        self.keys, self.audit, self.sessions = Keys(), MemoryAudit(), inv.MemorySessions()
        self.enabled = True
        settings = lambda: ({"enabled": True, "model": "claude-opus-5-5", "reason": None, "key": "k"} if self.enabled
                            else {"enabled": False, "model": "m", "reason": "ANTHROPIC_API_KEY is not set"})
        self.app = create_app(settings=SETTINGS, keys=self.keys, audit=self.audit, results=MemoryResults(),
                              jobs=Jobs(MemoryJobStore()), agent_settings=settings,
                              agent_client=lambda key: self.fake, investigations=self.sessions)
        self.client = TestClient(self.app)

    def tearDown(self):
        self.app.state.neo4j.close()

    def open(self, role="tester"):
        r = self.client.post("/api/investigations", json={"at": self.c["at"]}, headers=self.keys.header(role))
        return r

    def say(self, id_, script, **body):
        self.fake.script = list(script)
        r = self.client.post(f"/api/investigations/{id_}/messages", json=body, headers=self.keys.header("tester"))
        self.assertEqual(r.status_code, 202, r.text)
        job = self.app.state.jobs.wait(r.json()["job_id"], timeout=120)
        self.assertEqual(job["state"], "ok", job.get("error"))
        return job["result"]



@unittest.skipUnless(stores_ready(), "stores with the synthetic data are not up")
class Sessions(SessionHarness):
    def identities_query(self):
        return ("MATCH (w:Entity:Workload {name: 'api-checkout', scope_name: 'pagamentos-prod'})"
                "-[u:USES_IDENTITY]->(i) RETURN w, u, i")

    def test_question_with_graph_queries_and_checked_answer(self):
        sid = self.open().json()["id"]
        out = self.say(sid, [
            plan(),
            response("tool_use", tool("run_cypher", "c1", query=self.identities_query())),
            response("tool_use", tool("show_graph", "g1", title="Service accounts do api-checkout",
                                      ids=[self.e["resource"], self.e["identity"], "INVENTADO"])),
            response("tool_use", tool("answer", "a1", markdown="Usa a `api-checkout-role`.",
                                      cited_ids=[self.e["identity"], "INVENTADO"], unanswered=[]))],
            text="quais service accounts o api-checkout de produção usa?")
        self.assertEqual(out["status"], "answered")
        self.assertEqual(out["answer"]["unverified_ids"], ["INVENTADO"])
        graph = out["graphs"][0]
        self.assertEqual(graph["refused"], ["INVENTADO"])
        self.assertEqual([(e["relationship"], e["source"]) for e in graph["edges"]], [("USES_IDENTITY", "compute_inventory")])
        self.assertEqual(out["queries"][0]["total"], 1)
        self.assertIn("RETURN w, u, i", out["queries"][0]["input"]["query"])
        session = self.client.get(f"/api/investigations/{sid}", headers=self.keys.header("reader")).json()
        self.assertEqual((session["state"], len(session["turns"])), ("idle", 1))
        self.assertEqual(session["turns"][0]["text"], "quais service accounts o api-checkout de produção usa?")
        self.assertNotIn("messages", session)
        tools_audited = [r for r in self.audit.records if r["action"] == "investigation_tool"]
        self.assertEqual([r["target"] for r in tools_audited], ["declare_plan", "run_cypher", "show_graph"])
        self.assertIn("USES_IDENTITY", tools_audited[1]["query"])
        self.assertEqual(out["plans"][0]["relationships"], ["USES_IDENTITY"])
        # A follow-up question goes with the history.
        self.say(sid, [response("tool_use", tool("answer", "a2", markdown="ok", cited_ids=[], unanswered=[]))],
                 text="e o que elas alcançam?")
        sent = self.fake.requests[-1]["messages"]
        self.assertEqual(sent[0]["content"], "quais service accounts o api-checkout de produção usa?")
        self.assertEqual(sent[-1]["content"][-1]["text"], "e o que elas alcançam?")
        self.assertNotIn("cache_control", sent[-1]["content"][-1])
        self.assertEqual(self.fake.requests[-1]["system"][0]["cache_control"], {"type": "ephemeral"})
        self.assertIn(self.c["at"], self.fake.requests[-1]["system"][1]["text"])

    def test_facts_graph_and_cut_search(self):
        sid = self.open().json()["id"]
        # Every hit of a filter scores 0 and comes in the index's own order, which changes when a test reloads
        # a source; the `should` scores ACH-SYNT-00001 so that it is always among the 3 returned (and can be
        # shown), without changing the total.
        query = {"bool": {"filter": [{"term": {"context.target.id": self.e["repository"]}},
                                     {"term": {"context.state": "open"}}],
                          "should": [{"term": {"context.id": "ACH-SYNT-00001"}}]}}
        out = self.say(sid, [
            plan(types=["Finding", "Repository"], relationships=["AFFECTS"], stores=["facts"], approach="search"),
            response("tool_use", tool("search_facts_query", "s1", index="findings", query=query, aggs=None, size=3)),
            response("tool_use", tool("show_graph", "g1", title="Achados", ids=[self.e["repository"], "ACH-SYNT-00001"])),
            response("tool_use", tool("answer", "a1", markdown="m", cited_ids=["ACH-SYNT-00001"], unanswered=[]))],
            text="quais vulnerabilidades o repositório tem?")
        q = out["queries"][0]
        self.assertEqual((q["returned"], q["total"], q["omitted"]), (3, len(self.e["facts"]["repository_findings"]),
                                                                    len(self.e["facts"]["repository_findings"]) - 3))
        edges = out["graphs"][0]["edges"]
        self.assertEqual([(e["from"], e["relationship"], e.get("fact")) for e in edges],
                         [("ACH-SYNT-00001", "AFFECTS", True)])
        self.assertEqual(out["answer"]["unverified_ids"], [])

    def test_ask_and_resume(self):
        sid = self.open().json()["id"]
        waiting = self.say(sid, [
            response("tool_use", tool("resolve_observable", "r1", type="NetworkAddress", value=self.c["ip"],
                                      at=self.c["at"], network=None, scope=None)),
            response("tool_use", text("O IP existe em duas redes."),
                     tool("ask_user", "q1", question="Qual rede?", options=["vpc-pagamentos-prod", "vpc-synt-analytics-prod"]))],
            text="o que é o 10.20.3.17?")
        self.assertEqual((waiting["status"], waiting["ask"]["options"][0]), ("waiting", "vpc-pagamentos-prod"))
        session = self.client.get(f"/api/investigations/{sid}", headers=self.keys.header("reader")).json()
        self.assertEqual((session["state"], session["pending"]["question"]), ("waiting", "Qual rede?"))
        done = self.say(sid, [response("tool_use", tool("answer", "a1", markdown="É o api-checkout.",
                                                        cited_ids=[self.e["resource"]], unanswered=[]))],
                        reply="vpc-pagamentos-prod")
        self.assertEqual((done["status"], done["answer"]["unverified_ids"]), ("answered", []))
        last = self.fake.requests[-1]["messages"][-1]["content"]
        self.assertEqual((last[-1]["tool_use_id"], last[-1]["content"]), ("q1", "vpc-pagamentos-prod"))

    def test_thinking_survives_a_second_question_and_a_reply(self):
        from tests.test_portal_agent import Block
        think = lambda s: Block(type="thinking", thinking="...", signature=s)
        sid = self.open().json()["id"]
        big = "MATCH (n:Entity) RETURN n"  # a result well above OLD_RESULT_BYTES
        self.say(sid, [plan(), response("tool_use", think("s1"), tool("run_cypher", "c1", query=big)),
                       response("tool_use", think("s2"), tool("answer", "a1", markdown="m", cited_ids=[], unanswered=[]))],
                 text="primeira")
        self.say(sid, [response("tool_use", think("s3"), tool("ask_user", "q1", question="?", options=["x"]))],
                 text="segunda")
        paused = self.fake.requests[-1]["messages"]
        self.assertFalse(any(b.get("type") == "thinking" for m in paused if isinstance(m["content"], list)
                             for b in m["content"]))  # earlier runs' thinking left out
        self.say(sid, [response("tool_use", tool("answer", "a2", markdown="m", cited_ids=[], unanswered=[]))], reply="x")
        resumed = self.fake.requests[-1]["messages"]
        # The content before the paused run's thinking (s3) is the same as when it was created.
        self.assertEqual(resumed[:len(paused)], paused)
        self.assertEqual(resumed[len(paused)]["content"][0]["signature"], "s3")

    def test_refusals(self):
        sid = self.open().json()["id"]
        self.assertEqual(self.open(role="reader").status_code, 403)
        self.assertEqual(self.client.post(f"/api/investigations/{sid}/messages", json={"text": "x"},
                                          headers=self.keys.header("reader")).status_code, 403)
        self.assertEqual(self.client.post(f"/api/investigations/{sid}/messages", json={"reply": "x"},
                                          headers=self.keys.header("tester")).status_code, 422)
        doc = self.sessions.get(sid)
        doc["state"] = "running"
        self.sessions.put(doc)
        self.assertEqual(self.client.post(f"/api/investigations/{sid}/messages", json={"text": "x"},
                                          headers=self.keys.header("tester")).status_code, 409)
        doc.update(state="idle", usage={"input_tokens": inv.MAX_SESSION_INPUT_TOKENS})
        self.sessions.put(doc)
        r = self.client.post(f"/api/investigations/{sid}/messages", json={"text": "x"}, headers=self.keys.header("tester"))
        self.assertEqual(r.status_code, 422)
        self.assertIn("input tokens", r.json()["detail"])
        self.enabled = False
        self.assertEqual(self.client.post(f"/api/investigations/{sid}/messages", json={"text": "x"},
                                          headers=self.keys.header("tester")).status_code, 503)
        listed = self.client.get("/api/investigations", headers=self.keys.header("reader")).json()
        self.assertEqual(listed["total"], 1)

    def test_cypher_cut_reports_the_total_and_nothing_is_written(self):
        g, f = Graph(), Facts()
        count = lambda: g.cypher("MATCH (n) WITH count(n) AS n MATCH ()-[r]->() RETURN n, count(r) AS r")[0]
        docs = lambda: {i: f.call("GET", f"{i}/_count")["count"] for i in ("findings", "incidents", "risks")}
        state = lambda: (count(), docs(), tree(ROOT / "ontology"), tree(ROOT / "proposals"), tree(ROOT / "cases"))
        before = state()
        sid = self.open().json()["id"]
        with mock.patch.object(toolbox, "CYPHER_ROWS", 5):
            out = self.say(sid, [
                plan(types=["Entity"], relationships=[]),
                response("tool_use", tool("run_cypher", "c1", query="MATCH (n:Entity) RETURN n.id AS id")),
                response("tool_use", tool("run_cypher", "c2", query="MATCH (n) DETACH DELETE n")),
                response("tool_use", tool("answer", "a1", markdown="m", cited_ids=[], unanswered=[]))],
                text="quantas entidades há?")
        q = out["queries"]
        entities = g.cypher("MATCH (n:Entity) RETURN count(n) AS n")[0]["n"]
        self.assertEqual((q[0]["returned"], q[0]["truncated"], q[0]["total"]), (5, True, entities))
        self.assertIn("only read queries", q[1]["error"])
        self.assertEqual(state(), before)

    def test_entity_facts_and_fact_targets(self):
        r = self.client.get("/api/entities/facts", params={"id": self.e["repository"]},
                            headers=self.keys.header("reader")).json()
        self.assertEqual(r["by_type"]["Finding"]["total"], len(self.e["facts"]["repository_findings"]))
        self.assertEqual(r["by_type"]["Finding"]["limit"], inv.FACTS_PER_TYPE)
        t = self.client.get("/api/facts/INC-SYNT-0001", headers=self.keys.header("reader")).json()
        self.assertEqual(t["relationship"], "INVOLVES")
        self.assertIn(self.e["resource"], [n["id"] for n in t["targets"]])
        self.assertEqual(self.client.get("/api/facts/NAO-EXISTE", headers=self.keys.header("reader")).status_code, 404)


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(stores_ready(), "stores with the synthetic data are not up")
class Plans(SessionHarness):
    """The plan checked against the ontology before queries (openspec/changes/ontology-grounded-agents, task 3.4)."""

    def done(self, id_="a1"):
        return response("tool_use", tool("answer", id_, markdown="m", cited_ids=[], unanswered=[]))

    def results(self):
        """The tool results the model saw, by tool_use_id."""
        out = {}
        for m in self.fake.requests[-1]["messages"]:
            if isinstance(m["content"], list):
                for b in m["content"]:
                    if b.get("type") == "tool_result":
                        out[b["tool_use_id"]] = b
        return out

    def test_query_without_a_plan_is_refused(self):
        sid = self.open().json()["id"]
        out = self.say(sid, [response("tool_use", tool("run_cypher", "c1", query="MATCH (n:Entity) RETURN count(n)")),
                             self.done()], text="quantas entidades?")
        r = self.results()["c1"]
        self.assertTrue(r["is_error"])
        self.assertIn("declare_plan first", str(r["content"]))
        self.assertEqual(out["plans"], [])

    def test_plan_with_unknown_relationship_is_refused_with_a_suggestion(self):
        sid = self.open().json()["id"]
        out = self.say(sid, [plan(relationships=["USES_ROLE"]),
                             response("tool_use", tool("run_cypher", "c1", query="MATCH (n:Entity) RETURN count(n)")),
                             self.done()], text="que papéis o api-checkout usa?")
        results = self.results()
        self.assertTrue(results["p1"]["is_error"])
        self.assertIn("did you mean USES_IDENTITY", str(results["p1"]["content"]))
        self.assertIn("declare_plan first", str(results["c1"]["content"]))
        self.assertEqual(out["plans"], [])

    def test_accepted_plan_frees_the_queries_and_is_kept(self):
        sid = self.open().json()["id"]
        out = self.say(sid, [plan(types=["Entity"], relationships=[]),
                             response("tool_use", tool("run_cypher", "c1", query="MATCH (n:Entity) RETURN count(n) AS n")),
                             self.done()], text="quantas entidades?")
        self.assertFalse(self.results()["c1"].get("is_error"))
        self.assertEqual((out["plans"][0]["approach"], out["plans"][0]["types"]), ("cypher", ["Entity"]))
        session = self.client.get(f"/api/investigations/{sid}", headers=self.keys.header("reader")).json()
        self.assertEqual(session["turns"][0]["plans"][0]["types"], ["Entity"])
        # A new message needs a new plan.
        self.say(sid, [response("tool_use", tool("run_cypher", "c2", query="MATCH (n:Entity) RETURN count(n)")),
                       self.done("a2")], text="e agora?")
        self.assertIn("declare_plan first", str(self.results()["c2"]["content"]))

    def test_the_guide_is_in_the_prompts(self):
        sid = self.open().json()["id"]
        self.say(sid, [response("tool_use", tool("delegate_query", "d1", question="quantas entidades?")),
                       response("tool_use", tool("run_cypher", "c1", query="MATCH (n:Entity) RETURN count(n) AS n")),
                       response("end_turn", text("são várias")),
                       self.done()], text="quantas entidades?")
        main, specialist = self.fake.requests[0]["system"], self.fake.requests[1]["system"]
        self.assertIn("# Ontology guide", main[0]["text"])
        self.assertEqual(main[0]["cache_control"], {"type": "ephemeral"})
        self.assertIn("# Ontology guide", specialist[0]["text"])
        self.assertIn("USES_IDENTITY", specialist[0]["text"])


@unittest.skipUnless(stores_ready(), "stores with the synthetic data are not up")
class Delegation(SessionHarness):
    """Delegation to specialists (openspec/changes/investigation-delegation, task 2.3)."""

    def answer(self, id_, cited):
        return response("tool_use", tool("answer", id_, markdown="m", cited_ids=cited, unanswered=[]))

    def test_triage_delegated_and_what_counts_as_evidence(self):
        sid = self.open().json()["id"]
        report = {"context": "Ver também FND-SO-NO-TEXTO.", "gaps": [], "hypotheses": [
            {"technique": "T1071", "label": "C2", "confidence": "medium", "evidence_ids": [self.e["resource"]],
             "next_pattern": "T1071", "reasoning": "saída"}]}
        out = self.say(sid, [
            response("tool_use", tool("delegate_triage", "d1", type="NetworkAddress", value=self.c["ip"],
                                      network=self.e["network"], scope=None, description="saída estranha")),
            # the triage specialist
            response("tool_use", tool("traverse", "t1", pattern="TRIAGEM-IP", start=[self.e["address"]], at=self.c["at"])),
            response("tool_use", tool("attack_paths", "t2", entity_ids=[self.e["resource"]], at=self.c["at"])),
            response("tool_use", tool("report_triage", "t3", **report)),
            # back to the investigation agent
            self.answer("a1", ["ACH-SYNT-00001", "FND-SO-NO-TEXTO"])],
            text="esse IP é um problema?")
        d = out["delegations"][0]
        self.assertEqual((d["specialist"], d["status"], d["pattern"]), ("triage", "complete", "TRIAGEM-IP"))
        self.assertEqual([p["priority"] for p in d["report"]["attack_paths"]["paths"]], [80, 60, 24])
        self.assertEqual(out["answer"]["unverified_ids"], ["FND-SO-NO-TEXTO"])
        self.assertEqual(out["usage"]["input_tokens"], 100 * 5)  # the agent's 2 calls and the specialist's 3
        self.assertTrue(self.app.state.results.find(kind="triage", run=d["run"]))

    def test_pattern_delegated_is_stored_for_the_editor(self):
        from tests.test_portal_assistants import COPY
        sid = self.open().json()["id"]
        out = self.say(sid, [
            response("tool_use", tool("delegate_pattern", "d1", request="cópia da triagem", sample_type="NetworkAddress",
                                      sample_value=self.c["ip"], sample_network=self.e["network"], sample_scope=None)),
            response("tool_use", tool("submit_pattern", "s1", technique="TRIAGEM-COPIA", yaml=COPY, rationale="r",
                                      gaps=[])),
            self.answer("a1", [])],
            text="crie um padrão")
        d = out["delegations"][0]
        self.assertEqual((d["specialist"], d["status"], d["ready_for_editor"]), ("pattern", "complete", True))
        self.assertEqual(d["server_check"]["errors"], [])
        self.assertTrue(self.app.state.results.find(kind="pattern_draft", run=d["run"]))

    def test_query_delegated_with_totals_and_round_limit(self):
        sid = self.open().json()["id"]
        query = {"bool": {"filter": [{"term": {"context.state": "open"}}]}}
        aggs = {"bu": {"terms": {"field": "context.business_unit", "size": 2}}}
        out = self.say(sid, [
            response("tool_use", tool("delegate_query", "d1", question="achados abertos por unidade de negócio")),
            response("tool_use", tool("search_facts_query", "q1", index="findings", query=query, aggs=aggs, size=0)),
            response("tool_use", tool("query_result", "q2", summary="Pagamentos lidera.",
                                      queries=[{"tool": "search_facts_query", "query": "{}"}], notes="")),
            self.answer("a1", [])],
            text="quantos achados abertos por BU?")
        d = out["delegations"][0]
        self.assertEqual((d["specialist"], d["status"], d["summary"]), ("query", "complete", "Pagamentos lidera."))
        self.assertGreater(d["queries"][0]["total"], 0)
        with mock.patch.object(inv, "DELEGATION_ROUNDS", 1):
            out = self.say(sid, [
                response("tool_use", tool("delegate_query", "d2", question="outra")),
                response("tool_use", tool("describe_ontology", "q1")),
                response("tool_use", tool("describe_ontology", "q2")),
                self.answer("a2", [])],
                text="e outra?")
        self.assertEqual((out["delegations"][0]["status"], out["delegations"][0]["stop"]), ("incomplete", "round_limit"))
        self.assertEqual(out["status"], "answered")

    def test_no_time_left_and_one_level_only(self):
        from portal.api import assistants
        for tools in (assistants.TRIAGE_TOOLS, assistants.PATTERN_TOOLS, inv.QUERY_TOOLS):
            self.assertFalse([t["name"] for t in tools if t["name"].startswith("delegate_")])
        sid = self.open().json()["id"]
        with mock.patch.object(inv, "MESSAGE_SECONDS", 10):
            out = self.say(sid, [response("tool_use", tool("delegate_query", "d1", question="x")), self.answer("a1", [])],
                           text="x")
        self.assertEqual(out["delegations"], [])
        self.assertTrue(next(c for c in out["tool_calls"] if c["name"] == "delegate_query")["is_error"])
