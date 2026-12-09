"""The ontology test agent (design P7; task 5.4), with a fake Anthropic client: no network, no key."""
import json
import unittest
from types import SimpleNamespace

from fastapi.testclient import TestClient

from portal.api import agent
from portal.api.app import create_app
from portal.api.jobs import Jobs, MemoryJobStore
from portal.api.results import MemoryResults
from tests.portal_support import SETTINGS, Keys, MemoryAudit


class Block(SimpleNamespace):
    def to_dict(self):
        return dict(vars(self))


def text(t):
    return Block(type="text", text=t)


def tool(name, id_, **input_):
    return Block(type="tool_use", id=id_, name=name, input=input_)


def response(stop, *content, input_tokens=100, output_tokens=20):
    return SimpleNamespace(stop_reason=stop, content=list(content), model="claude-opus-5-5",
                           usage=SimpleNamespace(to_dict=lambda: {"input_tokens": input_tokens,
                                                                  "output_tokens": output_tokens}))


class FakeClient:
    """Replays scripted responses and records every request."""

    def __init__(self, script):
        self.script = list(script)
        self.requests = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        self.requests.append({**kwargs, "messages": list(kwargs["messages"])})
        return self.script.pop(0) if self.script else response("tool_use", tool("traverse", "again",
                                                                                pattern="T1071", start=["x"], at=None))


class FakeToolbox:
    def __init__(self, proposal=None):
        self.proposal = proposal
        self.calls = []

    def run(self, name, args):
        self.calls.append((name, args, self.proposal))
        if name == "resolve_observable":
            return {"candidates": [{"id": "res-1", "address": "net/10.0.0.1"}]}
        if name == "traverse":
            return {"traversal_id": "tr-1", "hops": []}
        return {"resource_findings": []}


SCRIPT = [
    response("tool_use", text("Vou resolver o IP."),
             tool("resolve_observable", "t1", type="NetworkAddress", value="10.0.0.1", at="2026-11-20T03:12:00Z",
                  network="net", scope=None)),
    response("tool_use", tool("traverse", "t2", pattern="T1071", start=["net/10.0.0.1"], at="2026-11-20T03:12:00Z"),
             tool("drop_table", "t3", table="x")),
    response("tool_use", tool("search_facts", "t4", pattern="T1071", traversal_id="tr-1")),
    response("end_turn", text("Plano: conter res-1.")),
]


class Loop(unittest.TestCase):
    def run_script(self, script=SCRIPT, proposal="rel-1", **kwargs):
        client, box = FakeClient(script), FakeToolbox(proposal)
        return agent.run_agent("Qual o plano?", box, client, **kwargs), client, box

    def test_only_the_three_read_only_tools_without_proposal_argument(self):
        result, client, _ = self.run_script()
        offered = client.requests[0]["tools"]
        self.assertEqual([t["name"] for t in offered], ["resolve_observable", "traverse", "search_facts"])
        for t in offered:
            self.assertNotIn("proposal", t["input_schema"]["properties"])
            self.assertNotIn("ontology", t["input_schema"]["properties"])
            self.assertTrue(t["strict"])
            self.assertFalse(t["input_schema"]["additionalProperties"])
        self.assertEqual(result["answer"], "Plano: conter res-1.")
        self.assertEqual(result["stop"], "end_turn")

    def test_proposal_is_fixed_by_the_server(self):
        _, _, box = self.run_script(proposal="rel-1")
        self.assertEqual({p for _, _, p in box.calls}, {"rel-1"})

    def test_unknown_tool_is_an_error_result_and_never_runs(self):
        result, client, box = self.run_script()
        self.assertNotIn("drop_table", [name for name, _, _ in box.calls])
        bad = next(c for c in result["tool_calls"] if c["name"] == "drop_table")
        self.assertTrue(bad["is_error"])
        results = client.requests[2]["messages"][-1]["content"]
        self.assertEqual([r["tool_use_id"] for r in results], ["t2", "t3"])
        self.assertTrue(results[1]["is_error"])

    def test_transcript_and_usage(self):
        result, _, _ = self.run_script()
        self.assertEqual(result["rounds"], 3)
        self.assertEqual(result["usage"]["input_tokens"], 400)
        self.assertEqual(result["usage"]["output_tokens"], 80)
        self.assertEqual([t["role"] for t in result["transcript"]].count("assistant"), 4)
        self.assertEqual(json.loads(result["tool_calls"][0]["output"])["candidates"][0]["id"], "res-1")

    def test_round_limit(self):
        result, client, _ = self.run_script(script=[], max_rounds=15)
        self.assertEqual((result["stop"], result["rounds"]), ("round_limit", 15))
        self.assertEqual(len(client.requests), 16)

    def test_time_limit(self):
        ticks = iter(range(0, 1000, 100))
        result, client, _ = self.run_script(script=[], clock=lambda: next(ticks), max_seconds=180)
        self.assertEqual(result["stop"], "time_limit")
        self.assertLessEqual(len(client.requests), 2)
        self.assertLessEqual(client.requests[0]["timeout"], 180)

    def test_request_shape(self):
        _, client, _ = self.run_script(model="claude-opus-5-5")
        r = client.requests[0]
        self.assertEqual((r["model"], r["output_config"], r["fallbacks"], r["betas"]),
                         ("claude-opus-5-5", {"effort": "medium"}, "default", [agent.FALLBACK_BETA]))
        self.assertNotIn("tool_choice", r)
        _, client, _ = self.run_script(model="claude-haiku-5-5")
        self.assertNotIn("fallbacks", client.requests[0])

    def test_refusal(self):
        refused = SimpleNamespace(stop_reason="refusal", content=[], model="m", usage=None,
                                  stop_details=SimpleNamespace(category="cyber"))
        result, _, _ = self.run_script(script=[refused])
        self.assertEqual(result["stop"], "refusal (cyber)")
        self.assertIsNone(result["answer"])


class Delivery(unittest.TestCase):
    """The loop with a delivery tool (triage-and-pattern-assistant 1.1 and 1.2)."""
    FINISH = {"name": "deliver", "description": "d", "strict": True,
              "input_schema": {"type": "object", "additionalProperties": False, "required": ["x"],
                               "properties": {"x": {"type": "string"}}}}

    def run_with(self, script):
        tools = [{**agent.spec("traverse"), "strict": True}, self.FINISH]
        client, box = FakeClient(script), FakeToolbox()
        r = agent.run_agent("q", box, client, system="S", tools=tools, finish="deliver")
        return r, client, box

    def test_delivery_ends_the_run(self):
        r, client, box = self.run_with([
            response("tool_use", tool("traverse", "a", pattern="T1071", start=["x"], at=None)),
            response("tool_use", text("Pronto."), tool("deliver", "b", x="feito")),
            response("end_turn", text("nunca chega"))])
        self.assertEqual((r["stop"], r["delivery"], r["answer"]), ("delivered", {"x": "feito"}, "Pronto."))
        self.assertEqual(len(client.requests), 2)
        self.assertEqual(client.requests[0]["system"], "S")
        self.assertEqual([t["name"] for t in client.requests[0]["tools"]], ["traverse", "deliver"])
        self.assertNotIn("deliver", [name for name, _, _ in box.calls])

    def test_end_turn_without_delivery_is_incomplete(self):
        r, _, _ = self.run_with([response("end_turn", text("Acho que é T1071."))])
        self.assertEqual((r["stop"], r["delivery"], r["answer"]), ("end_turn", None, "Acho que é T1071."))

    def test_tool_outside_the_run_is_refused(self):
        r, _, box = self.run_with([
            response("tool_use", tool("search_facts", "a", pattern="T1071", traversal_id="tr-1")),
            response("tool_use", tool("deliver", "b", x="y"))])
        self.assertTrue(r["tool_calls"][0]["is_error"])
        self.assertEqual(box.calls, [])

    def test_case_agent_has_no_delivery(self):
        result, _, _ = Loop().run_script()
        self.assertIsNone(result["delivery"])


class CheckedDelivery(unittest.TestCase):
    """The server checks a delivery and sends it back when it fails (cypher-assistant 1.1)."""

    def run_with(self, script, max_deliveries=3):
        def check(d):
            return [] if d["x"] == "bom" else [f"{d['x']} is wrong"]
        client = FakeClient(script)
        r = agent.run_agent("q", FakeToolbox(), client, system="S", tools=[Delivery.FINISH], finish="deliver",
                            check_delivery=check, max_deliveries=max_deliveries)
        return r, client

    def test_refused_then_fixed(self):
        r, client = self.run_with([response("tool_use", tool("deliver", "a", x="ruim")),
                                   response("tool_use", tool("deliver", "b", x="bom"))])
        self.assertEqual((r["stop"], r["delivery"]), ("delivered", {"x": "bom"}))
        self.assertEqual(r["rejected"], [{"delivery": {"x": "ruim"}, "problems": ["ruim is wrong"]}])
        back = client.requests[1]["messages"][-1]["content"][0]
        self.assertTrue(back["is_error"])
        self.assertIn("ruim is wrong", back["content"])

    def test_delivery_limit(self):
        r, client = self.run_with([response("tool_use", tool("deliver", str(i), x="ruim")) for i in range(5)],
                                  max_deliveries=2)
        self.assertEqual((r["stop"], r["delivery"], len(r["rejected"])), ("delivery_limit", None, 2))
        self.assertEqual(len(client.requests), 2)

    def test_without_check_nothing_changes(self):
        client = FakeClient([response("tool_use", tool("deliver", "a", x="ruim"))])
        r = agent.run_agent("q", FakeToolbox(), client, system="S", tools=[Delivery.FINISH], finish="deliver")
        self.assertEqual((r["stop"], r["delivery"], r["rejected"]), ("delivered", {"x": "ruim"}, []))


class PauseAndResume(unittest.TestCase):
    """The loop stops to ask the person and resumes where it was (investigation-agent 1.1 and 1.2)."""
    ASK = {"name": "ask_user", "description": "a", "strict": True,
           "input_schema": {"type": "object", "additionalProperties": False, "required": ["question"],
                            "properties": {"question": {"type": "string"}}}}

    def tools(self):
        return [{**agent.spec("traverse"), "strict": True}, self.ASK, Delivery.FINISH]

    def test_pause_keeps_the_other_results_and_resume_delivers(self):
        client, box = FakeClient([
            response("tool_use", text("Preciso saber a rede."),
                     tool("traverse", "a", pattern="T1071", start=["x"], at=None),
                     tool("ask_user", "q", question="Qual rede?"))]), FakeToolbox()
        first = agent.run_agent("o que é o IP?", box, client, system="S", tools=self.tools(), finish="deliver",
                                pause="ask_user")
        self.assertEqual((first["stop"], first["answer"]), ("waiting", "Preciso saber a rede."))
        pending = first["pending"]
        self.assertEqual((pending["tool_use_id"], pending["input"]), ("q", {"question": "Qual rede?"}))
        self.assertEqual([r["tool_use_id"] for r in pending["results"]], ["a"])
        self.assertEqual(first["messages"][-1]["role"], "assistant")
        json.dumps(first["messages"])  # plain dicts, ready to be stored

        resumed = first["messages"] + [{"role": "user", "content": pending["results"] + [
            {"type": "tool_result", "tool_use_id": "q", "content": "vpc-pagamentos-prod"}]}]
        client2 = FakeClient([response("tool_use", tool("deliver", "d", x="api-checkout"))])
        second = agent.run_agent(None, box, client2, system="S", tools=self.tools(), finish="deliver",
                                 pause="ask_user", messages=resumed)
        self.assertEqual((second["stop"], second["delivery"]), ("delivered", {"x": "api-checkout"}))
        sent = client2.requests[0]["messages"]
        self.assertEqual(sent[-1]["content"][-1]["content"], "vpc-pagamentos-prod")
        self.assertEqual(len(sent), 3)

    def test_question_and_delivery_in_the_same_round(self):
        client = FakeClient([response("tool_use", tool("ask_user", "q", question="?"), tool("deliver", "d", x="y"))])
        r = agent.run_agent("q", FakeToolbox(), client, system="S", tools=self.tools(), finish="deliver",
                            pause="ask_user")
        self.assertEqual((r["stop"], r["pending"]), ("delivered", None))
        self.assertEqual({c["tool_use_id"] for c in r["messages"][-1]["content"]}, {"q", "d"})


class Switch(unittest.TestCase):
    def client(self, enabled):
        keys = Keys()
        settings = (lambda: {"enabled": True, "model": "claude-opus-5-5", "reason": None, "key": "k"}) if enabled \
            else (lambda: {"enabled": False, "model": "claude-opus-5-5", "reason": "ANTHROPIC_API_KEY is not set"})
        audit = MemoryAudit()
        app = create_app(settings=SETTINGS, keys=keys, audit=audit, results=MemoryResults(),
                         jobs=Jobs(MemoryJobStore()), agent_settings=settings,
                         agent_client=lambda key: self.fail("no client without a key"))
        return TestClient(app), keys, audit

    def test_without_key_the_agent_is_off(self):
        client, keys, audit = self.client(enabled=False)
        status = client.get("/api/agent/status", headers=keys.header("reader")).json()
        self.assertFalse(status["enabled"])
        self.assertIn("ANTHROPIC_API_KEY", status["reason"])
        self.assertNotIn("key", status)
        r = client.post("/api/agent/run", json={"case": "case-0123456789"}, headers=keys.header("tester"))
        self.assertEqual(r.status_code, 503)
        self.assertEqual(audit.records[-1]["result"], "refused")

    def test_reader_cannot_run(self):
        client, keys, _ = self.client(enabled=True)
        self.assertEqual(client.post("/api/agent/run", json={"case": "x"}, headers=keys.header("reader")).status_code,
                         403)

    def test_settings_read_the_environment(self):
        import os
        saved = {k: os.environ.pop(k, None) for k in ("ANTHROPIC_API_KEY", "ANTHROPIC_MODEL")}
        try:
            os.environ["ANTHROPIC_MODEL"] = "claude-sonnet-5-5"
            s = agent.settings()
            self.assertEqual(s["model"], "claude-sonnet-5-5")
            os.environ["ANTHROPIC_API_KEY"] = "test-key"
            self.assertTrue(agent.settings()["enabled"])
        finally:
            for k, v in saved.items():
                os.environ.pop(k, None)
                if v is not None:
                    os.environ[k] = v


class RealTools(unittest.TestCase):
    """The Toolbox against the loaded stores, as the agent would call it (no model involved)."""

    def test_ip_scenario_through_the_tools(self):
        from tests.test_portal_graph import SCENARIO, stores_ready
        from context.stores import Facts, Graph
        if not stores_ready():
            self.skipTest("stores with the synthetic data are not up")
        c = json.loads(SCENARIO.read_text(encoding="utf-8"))
        e = c["expected"]
        box = agent.Toolbox(Graph(), Facts())
        found = box.run("resolve_observable", {"type": "NetworkAddress", "value": c["ip"], "at": c["at"],
                                               "network": e["network"], "scope": None})["candidates"]
        self.assertEqual([x["id"] for x in found], [e["resource"]])
        t = box.run("traverse", {"pattern": "T1071", "start": [found[0]["address"]], "at": c["at"]})
        hops = {h["hop"]: [n["id"] for n in h["reached"]] for h in t["hops"]}
        self.assertEqual(hops["identity"], [e["identity"]])
        facts = box.run("search_facts", {"pattern": "T1071", "traversal_id": t["traversal_id"]})
        self.assertEqual(sorted(f["id"] for f in facts["previous_incidents"]), e["facts"]["previous_incidents"])
        self.assertLess(len(json.dumps(facts)), 60000)
        with self.assertRaises(ValueError):
            box.run("search_facts", {"pattern": "T1071", "traversal_id": "tr-unknown"})


if __name__ == "__main__":
    unittest.main()
