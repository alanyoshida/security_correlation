"""The Cypher assistant (openspec/changes/cypher-assistant) without the API: no key, no network.

Two kinds of model responses:
  recorded   tests/data/cypher_assistant/<case>.json, from a real run over the synthetic data
             (tests/record_cypher_assistant.py), replayed in order
  scripted   built here, for what a live run cannot be made to do on purpose: a wrong name fixed
             after the server sends it back, a fix that never converges, the time limit

The stores are replaced by objects that fail when touched: the assistant must never reach them.
"""
import json
import unittest
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

from ontology import validate
from portal.api import cypher_assistant as ca
from portal.api.app import create_app
from portal.api.jobs import Jobs, MemoryJobStore
from portal.api.results import MemoryResults
from tests.portal_support import SETTINGS, Keys, MemoryAudit
from tests.record_cypher_assistant import CASES, DIR

ON = {"enabled": True, "model": "claude-opus-5-5", "reason": None, "key": "k"}
OFF = {"enabled": False, "model": "claude-opus-5-5", "reason": "ANTHROPIC_API_KEY is not set in .env"}


class Block(SimpleNamespace):
    def to_dict(self):
        return dict(vars(self))


def as_response(doc):
    usage = dict(doc.get("usage") or {})
    return SimpleNamespace(stop_reason=doc["stop_reason"], model=doc.get("model"), stop_details=None,
                           content=[Block(**b) for b in doc["content"]],
                           usage=SimpleNamespace(to_dict=lambda: usage))


class ReplayClient:
    """Returns the given responses in order and keeps every request."""

    def __init__(self, responses):
        self.responses, self.requests = list(responses), []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        self.requests.append({**kwargs, "messages": json.loads(json.dumps(kwargs["messages"], default=str))})
        if not self.responses:
            raise AssertionError("the assistant asked for more responses than were recorded")
        return as_response(self.responses.pop(0))


class Untouchable:
    """A store that fails when used."""

    def __getattr__(self, name):
        raise AssertionError(f"the Cypher assistant touched a store ({name})")


def touched(*_args, **_kwargs):
    raise AssertionError("the Cypher assistant opened the Neo4j driver")


def recorded(case):
    return json.loads((DIR / f"{case}.json").read_text())


def tool_use(name, id_, **input_):
    return {"type": "tool_use", "id": id_, "name": name, "input": input_}


def deliver(id_, query, kind="cypher", explanation="Procura os workloads.", reason=None, indices=()):
    return {"stop_reason": "tool_use", "content": [tool_use(
        "propose_query", id_, kind=kind, query=query, explanation=explanation, assumptions=["em vigor"],
        outside_indices=list(indices), outside_reason=reason)], "usage": {"input_tokens": 10, "output_tokens": 5}}


GOOD = "MATCH (w:Workload)-[r:RUNS_ON]->(c:Cluster) WHERE r.until IS NULL RETURN w, r, c LIMIT 25"
WRONG = "MATCH (i:Identity)-[r:ACCESS]->(b:Resource) RETURN i, r, b LIMIT 25"


class Api(unittest.TestCase):
    def app(self, responses=(), settings=ON):
        self.audit, self.keys = MemoryAudit(), Keys()
        self.replay = ReplayClient(responses)
        app = create_app(settings=SETTINGS, keys=self.keys, audit=self.audit, new_graph=Untouchable,
                         new_facts=Untouchable, results=MemoryResults(), jobs=Jobs(MemoryJobStore()),
                         agent_settings=lambda: settings, agent_client=lambda key: self.replay)
        app.state.neo4j = touched
        app.state.new_graph = app.state.new_facts = touched
        return TestClient(app)

    def ask(self, body, role="tester", **kwargs):
        client = self.app(**kwargs)
        return client.post("/api/cypher/assist", json=body, headers=self.keys.header(role))

    def last_audit(self):
        return [r for r in self.audit.records if r.get("action") == "cypher_assist"][-1]


class Recorded(Api):
    """The recorded runs, replayed through the endpoint (cypher-assistant 4.2)."""

    def replay_case(self, case):
        doc = recorded(case)
        types, rels = ca.known_names(validate.ROOT)
        stale = sorted(set(doc["recorded"]["types"]) - set(types)) + sorted(
            set(doc["recorded"]["relationships"]) - set(rels))
        if stale:
            self.fail(f"the recording {case} uses names the ontology no longer has ({', '.join(stale)}): "
                      f"record it again with .venv/bin/python -m tests.record_cypher_assistant {case}")
        r = self.ask({k: v for k, v in CASES[case].items() if v is not None}, responses=doc["responses"])
        self.assertEqual(r.status_code, 200, r.text)
        return r.json(), doc

    def test_every_case_has_a_recording(self):
        self.assertEqual(sorted(p.stem for p in DIR.glob("*.json")), sorted(CASES))

    def test_graph_question(self):
        out, doc = self.replay_case("graph_question")
        self.assertEqual((out["status"], out["checked"], out["problems"]), ("delivered", True, []))
        self.assertEqual(out["query"], doc["recorded"]["query"])
        self.assertEqual((out["types"], out["relationships"]), (["Cluster", "Workload"], ["RUNS_ON"]))
        self.assertEqual(out["limit"], 100)
        self.assertTrue(out["explanation"])
        self.assertIsNone(out["outside"])

    def test_outside_graph(self):
        out, _ = self.replay_case("outside_graph")
        self.assertEqual((out["status"], out["query"]), ("outside_graph", None))
        self.assertEqual(out["outside"]["indices"], ["findings"])
        self.assertIn("findings", out["outside"]["reason"])

    def test_refinement_sends_the_query_and_the_error(self):
        out, _ = self.replay_case("refine_syntax_error")
        self.assertEqual(out["status"], "delivered")
        first = self.replay.requests[0]["messages"][0]["content"]
        self.assertIn(CASES["refine_syntax_error"]["previous"]["query"], first)
        self.assertIn("Invalid input 'RETURN'", first)
        self.assertEqual(self.last_audit()["params"]["refined"], "true")

    def test_mixed_question_answers_the_graph_part(self):
        out, _ = self.replay_case("mixed_question")
        self.assertEqual(out["status"], "delivered")
        self.assertIn("Workload", out["types"])
        self.assertEqual(out["outside"]["indices"], ["findings"])

    def test_only_the_guide_and_the_question_go_to_the_model(self):
        from context.ontology_guide import guide
        self.replay_case("graph_question")
        request = self.replay.requests[0]
        self.assertEqual(request["system"][0]["text"], ca.CYPHER_SYSTEM + "\n\n" + guide(validate.ROOT))
        self.assertEqual(request["messages"][0], {"role": "user", "content": ca.question_text(
            CASES["graph_question"]["question"])})
        self.assertEqual([t["name"] for t in request["tools"]], ["check_query", "propose_query"])
        later = [m for req in self.replay.requests for m in req["messages"][1:] if m["role"] == "user"]
        for message in later:  # only the results of check_query and of the delivery
            for block in message["content"]:
                self.assertEqual(block["type"], "tool_result")

    def test_audit(self):
        out, _ = self.replay_case("graph_question")
        record = self.last_audit()
        self.assertEqual((record["result"], record["query"], record["target"]),
                         ("ok", out["query"], CASES["graph_question"]["question"]))
        self.assertEqual(record["params"]["status"], "delivered")
        self.assertEqual(record["params"]["checked"], "true")


class Scripted(Api):
    """What a live run does not do on purpose (cypher-assistant 2.2)."""

    def test_wrong_name_goes_back_with_the_closest_and_is_fixed(self):
        out = self.ask({"question": "quem acessa o bucket?"},
                       responses=[deliver("a", WRONG), deliver("b", WRONG.replace(":ACCESS]", ":ACCESSES]"))]).json()
        self.assertEqual((out["status"], out["checked"]), ("delivered", True))
        self.assertIn(":ACCESSES]", out["query"])
        sent_back = self.replay.requests[1]["messages"][-1]["content"][0]
        self.assertTrue(sent_back["is_error"])
        self.assertIn("did you mean ACCESSES?", sent_back["content"])

    def test_fix_that_never_converges_is_unchecked(self):
        out = self.ask({"question": "quem acessa o bucket?"},
                       responses=[deliver(str(i), WRONG) for i in range(ca.MAX_DELIVERIES)]).json()
        self.assertEqual((out["status"], out["checked"], out["query"], out["stop"]),
                         ("unchecked", False, WRONG, "delivery_limit"))
        self.assertTrue(any("ACCESSES" in p for p in out["problems"]))
        self.assertEqual(self.last_audit()["result"], "error")

    def test_write_is_never_delivered_as_checked(self):
        out = self.ask({"question": "apague tudo"}, responses=[
            deliver(str(i), "LOAD CSV FROM 'file:///x' AS l RETURN l") for i in range(ca.MAX_DELIVERIES)]).json()
        self.assertEqual((out["status"], out["checked"]), ("unchecked", False))
        self.assertIn("LOAD CSV is not allowed in the portal", out["problems"])

    def test_check_query_is_text_only(self):
        checker = ca.QueryChecker(*ca.known_names(validate.ROOT))
        self.assertEqual(checker.run("check_query", {"query": GOOD}), {"ok": True, "problems": []})
        self.assertIn("did you mean ACCESSES?", checker.run("check_query", {"query": WRONG})["problems"][0])
        self.assertFalse(checker.run("check_query", {"query": "  "})["ok"])
        with self.assertRaises(ValueError):
            checker.run("run_cypher", {"query": GOOD})

    def test_time_limit(self):
        ticks = iter([0, 0, 100, 100, 100])
        types, rels = ca.known_names(validate.ROOT)
        replay = ReplayClient([{"stop_reason": "tool_use", "content": [tool_use("check_query", "c", query=GOOD)],
                                "usage": {}}])
        from portal.api import agent
        original = agent.run_agent

        def with_clock(*args, **kwargs):
            return original(*args, clock=lambda: next(ticks), **kwargs)
        agent.run_agent = with_clock
        try:
            out = ca.assist_work(replay, "m", validate.ROOT, "workloads?")
        finally:
            agent.run_agent = original
        self.assertEqual((out["stop"], out["status"]), ("time_limit", "incomplete"))
        self.assertEqual((out["query"], out["checked"]), (GOOD, True))  # the last query check_query passed
        self.assertTrue(types and rels)

    def test_outside_graph_without_reason_goes_back(self):
        out = self.ask({"question": "Quais achados afetam o api-checkout?"}, responses=[
            deliver("a", None, kind="outside_graph"),
            deliver("b", None, kind="outside_graph", reason="ficam no índice findings", indices=["findings"])]).json()
        self.assertEqual((out["status"], out["outside"]["indices"]), ("outside_graph", ["findings"]))


class Refusals(Api):
    """Role, switch and body (cypher-assistant 3.1)."""

    def test_reader_is_refused_without_calling_the_model(self):
        r = self.ask({"question": "workloads?"}, role="reader")
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.replay.requests, [])
        self.assertEqual(self.audit.records[-1]["result"], "refused")
        self.assertEqual(self.audit.records[-1]["action"], "cypher_assist")

    def test_without_key(self):
        r = self.ask({"question": "workloads?"}, settings=OFF)
        self.assertEqual(r.status_code, 503)
        self.assertIn("ANTHROPIC_API_KEY", r.json()["detail"])
        self.assertEqual((self.audit.records[-1]["result"], self.audit.records[-1]["action"]),
                         ("refused", "cypher_assist"))

    def test_bad_bodies(self):
        for body in ({"question": ""}, {"question": "   "}, {"question": "x" * (ca.QUESTION_CHARS + 1)},
                     {"question": "workloads?", "rows": [[1]]},
                     {"question": "workloads?", "previous": {"query": "MATCH (n) RETURN n", "rows": [[1]]}}):
            with self.subTest(body=str(body)[:60]):
                self.assertEqual(self.ask(body).status_code, 422)
                self.assertEqual(self.replay.requests, [])


if __name__ == "__main__":
    unittest.main()
