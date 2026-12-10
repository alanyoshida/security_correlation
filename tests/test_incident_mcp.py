"""The incident MCP server over stdio, with the SDK client (spec incident-mcp; tasks 2.2 to 2.4 and 3.1).

The server runs as a real process (python -m incident). Its audit records go to a test
index, removed at the end. The rediscovery case loads the stores from the discovery
evaluation copy and restores the normal load.
"""
import hashlib
import json
import os
import shutil
import tempfile
import unittest
import uuid
from pathlib import Path

import anyio
import yaml
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from context.stores import Facts, Graph
from portal.api.audit import Audit
from tests.test_discovery_integration import SOURCE_DIR, connect_stores
from tests.test_portal_graph import SCENARIO, stores_ready
from tests.test_portal_proposals import git

ROOT = Path(__file__).resolve().parent.parent
PYTHON = str(ROOT / ".venv" / "bin" / "python")


def call(env=None, *steps):
    """Starts the server, runs steps (each one gets the session), returns their results."""
    async def main():
        params = StdioServerParameters(command=PYTHON, args=["-m", "incident"], cwd=str(ROOT),
                                       env={**os.environ, **(env or {})})
        out = []
        async with stdio_client(params) as (r, w):
            async with ClientSession(r, w) as s:
                await s.initialize()
                for step in steps:
                    out.append(await step(s))
        return out
    return anyio.run(main)


def tool(name, args):
    async def step(s):
        res = await s.call_tool(name, args)
        text = res.content[0].text
        return {"error": text} if res.is_error else json.loads(text)
    return step


def tree(root):
    h = hashlib.sha1()
    for p in sorted(Path(root).rglob("*")):
        if p.is_file() and ".git" not in p.parts and "__pycache__" not in p.parts:
            h.update(str(p).encode())
            h.update(p.read_bytes())
    return h.hexdigest()


@unittest.skipUnless(stores_ready(), "stores with the synthetic data are not up")
class Stdio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = json.loads(SCENARIO.read_text(encoding="utf-8"))
        cls.e = cls.c["expected"]
        cls.index = f"portal-audit-test-{uuid.uuid4().hex[:8]}"
        cls.env = {"PORTAL_AUDIT_INDEX": cls.index}

    @classmethod
    def tearDownClass(cls):
        Facts().call("DELETE", f"{cls.index}?ignore_unavailable=true")

    def investigate(self, env=None, network=True):
        return call({**self.env, **(env or {})},
                    tool("resolve_observable", {"type": "NetworkAddress", "value": self.c["ip"], "at": self.c["at"],
                                                "network": self.e["network"] if network else None, "scope": None}),
                    tool("traverse", {"pattern": "T1071", "start": [self.e["address"]], "at": self.c["at"]}))

    # 2.2
    def test_six_tools_and_no_proposal_argument(self):
        async def names(s):
            return [(t.name, t.input_schema.get("additionalProperties")) for t in (await s.list_tools()).tools]
        listed, refused = call(self.env, names, tool("traverse", {"pattern": "T1071", "start": ["x"], "at": None,
                                                                  "proposal": "rel-1"}))
        self.assertEqual(listed, [("list_patterns", False), ("resolve_observable", False), ("traverse", False),
                                  ("search_facts", False), ("attack_paths", False),
                                  ("crown_jewel_suggestions", False)])
        self.assertIn("unknown argument(s) for traverse: proposal", refused["error"])

    # 2.3
    def test_ip_scenario_end_to_end(self):
        async def chain(s):
            res = await s.call_tool("traverse", {"pattern": "T1071", "start": [self.e["address"]], "at": self.c["at"]})
            t = json.loads(res.content[0].text)
            res = await s.call_tool("search_facts", {"pattern": "T1071", "traversal_id": t["traversal_id"]})
            return t, json.loads(res.content[0].text)
        resolved, (traversal, facts) = call(self.env, tool("resolve_observable", {
            "type": "NetworkAddress", "value": self.c["ip"], "at": self.c["at"], "network": self.e["network"],
            "scope": None}), chain)
        self.assertEqual([c["id"] for c in resolved["candidates"]], [self.e["resource"]])
        self.assertEqual(resolved["candidates"][0]["address"], self.e["address"])
        hops = {h["hop"]: sorted(n["id"] for n in h["reached"]) for h in traversal["hops"]}
        for key in ("resource", "scope", "cluster", "image", "repository", "identity"):
            self.assertEqual(hops[key], [self.e[key]], key)
        self.assertEqual(hops["reach"], sorted(self.e["reach"]))
        for group, ids in self.e["facts"].items():
            self.assertEqual(sorted(f["id"] for f in facts[group]), sorted(ids), group)

    # mcp-triage-and-paths 3.2 and 3.3: the attack paths, the suggestions and the triage of an identity.
    def test_attack_paths_suggestions_and_triage(self):
        async def instructions(s):
            return (await s.initialize()).instructions
        triage = self.c["triages"]["identity"]
        text, through, top, suggestions, patterns, traversal = call(
            self.env, instructions,
            tool("attack_paths", {"entity_ids": [self.e["resource"]], "at": self.c["at"]}),
            tool("attack_paths", {"entity_ids": None, "at": self.c["at"]}),
            tool("crown_jewel_suggestions", {"at": self.c["at"], "limit": 2}),
            tool("list_patterns", {}),
            tool("traverse", {"pattern": "TRIAGEM-IDENTIDADE", "start": [triage["start"]], "at": self.c["at"]}))
        self.assertIn("TRIAGEM-*", text)
        expected = sorted((p["score"] for p in self.c["attack_paths"] if self.e["resource"] in json.dumps(p)),
                          reverse=True)
        self.assertEqual([p["priority"] for p in through["paths"]], expected)
        self.assertTrue(all(p["steps"] and "factors" in p for p in through["paths"]))
        self.assertEqual((top["total"], [p["priority"] for p in top["paths"]]),
                         (6, sorted((p["score"] for p in self.c["attack_paths"]), reverse=True)))
        self.assertEqual((suggestions["total"], [c["name"] for c in suggestions["candidates"]]),
                         (5, ["db-pagamentos-dev", "db-rotas"]))
        self.assertIn("TRIAGEM-IDENTIDADE", [p["technique"] for p in patterns["patterns"]])
        hops = {h["hop"]: sorted(n["id"] for n in h["reached"]) for h in traversal["hops"]}
        for hop, ids in triage["hops"].items():
            self.assertEqual(hops[hop], sorted(ids), hop)

    def test_ambiguous_ip(self):
        resolved = self.investigate(network=False)[0]
        self.assertEqual(sorted(c["id"] for c in resolved["candidates"]), sorted(self.c["traps"]["without_scope_hint"]))
        self.assertTrue(all(c.get("network") and c.get("scope") for c in resolved["candidates"]))

    def test_nothing_is_written(self):
        g = Graph()
        count = lambda: g.cypher("MATCH (n) WITH count(n) AS n MATCH ()-[r]->() RETURN n, count(r) AS r")[0]
        docs = lambda: {i: Facts().call("GET", f"{i}/_count")["count"] for i in ("findings", "incidents", "risks")}
        state = lambda: (count(), docs(), tree(ROOT / "ontology"), tree(ROOT / "proposals"), tree(ROOT / "cases"))
        before = state()
        self.investigate()
        call(self.env, tool("list_patterns", {}),
             tool("search_facts", {"pattern": "T1071", "traversal_id": "tr-missing"}),
             tool("attack_paths", {"entity_ids": None, "at": self.c["at"]}),
             tool("crown_jewel_suggestions", {"at": self.c["at"], "limit": None}))
        self.assertEqual(state(), before)

    def test_errors_keep_the_session(self):
        missing, patterns = call(self.env, tool("search_facts", {"pattern": "T1071", "traversal_id": "tr-missing"}),
                                 tool("list_patterns", {}))
        self.assertIn("call traverse first", missing["error"])
        self.assertIn("T1071", [p["technique"] for p in patterns["patterns"]])

    # 3.1
    def test_calls_are_audited(self):
        self.investigate()
        records = Audit(Facts(), index=self.index).search(action="mcp_tool", target="traverse")
        self.assertTrue(records)
        r = records[0]
        self.assertTrue(r["person"].startswith("local:"))
        self.assertEqual((r["transport"], r["result"], r["params"]["pattern"]), ("stdio", "ok", "T1071"))
        self.assertTrue(Audit(Facts(), index=self.index).search(action="mcp_session"))

    # 2.4 (edit proposal; no store reload)
    def test_edit_proposal_changes_the_pattern(self):
        from discovery import edit
        from discovery.workspace import Workspace
        tmp = Path(tempfile.mkdtemp())
        try:
            shutil.copytree(ROOT / "ontology", tmp / "ontology", ignore=shutil.ignore_patterns("__pycache__"))
            shutil.copytree(ROOT / "proposals", tmp / "proposals")
            git(tmp, "init", "-q"); git(tmp, "add", "-A"); git(tmp, "commit", "-qm", "copy")
            ws = Workspace(tmp)
            p = yaml.safe_load((tmp / "ontology" / "patterns" / "T1071.yaml").read_text(encoding="utf-8"))
            p["hops"] = [h for h in p["hops"] if h["id"] != "reach"]
            p["facts"] = [f for f in p["facts"] if f["target"] != "reach"]
            proposal = edit.create_edit(ws, {"patterns/T1071.yaml": yaml.safe_dump(p, allow_unicode=True,
                                                                                   sort_keys=False)},
                                        "T1071 sem alcance", "Test Tester <tester@portal.test>")["id"]
            env = {"PORTAL_WORKSPACE": str(tmp), "INCIDENT_PROPOSAL": proposal}
            patterns, traversal = call({**self.env, **env}, tool("list_patterns", {}),
                                       tool("traverse", {"pattern": "T1071", "start": [self.e["address"]],
                                                         "at": self.c["at"]}))
            t1071 = next(x for x in patterns["patterns"] if x["technique"] == "T1071")
            self.assertNotIn("reach", [h["hop"] for h in t1071["hops"]])
            self.assertNotIn("reach", [h["hop"] for h in traversal["hops"]])
            self.assertIn("identity", [h["hop"] for h in traversal["hops"]])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    # mcp-triage-and-paths 3.3: a crown jewel declared by an edit proposal leaves the suggestions.
    def test_edit_proposal_declares_a_suggested_store(self):
        from discovery import edit
        from discovery.workspace import Workspace
        tmp = Path(tempfile.mkdtemp())
        try:
            shutil.copytree(ROOT / "ontology", tmp / "ontology", ignore=shutil.ignore_patterns("__pycache__"))
            shutil.copytree(ROOT / "proposals", tmp / "proposals")
            git(tmp, "init", "-q"); git(tmp, "add", "-A"); git(tmp, "commit", "-qm", "copy")
            ws = Workspace(tmp)
            jewels = (tmp / "ontology" / "crown_jewels.yaml").read_text(encoding="utf-8").rstrip("\n") + (
                "\n  - id: etiquetas\n    name: Etiquetas\n    reason: Endereços de clientes.\n"
                "    owner: time-logistica@exemplo.test\n"
                "    impact: {confidentiality: high, integrity: medium, availability: low}\n"
                "    designates:\n      - {id: \"arn:aws:s3:::etiquetas-logistica\"}\n")
            proposal = edit.create_edit(ws, {"crown_jewels.yaml": jewels}, "pote etiquetas",
                                        "Test Tester <tester@portal.test>")["id"]
            env = {"PORTAL_WORKSPACE": str(tmp), "INCIDENT_PROPOSAL": proposal}
            without, with_ = call(self.env, tool("crown_jewel_suggestions", {"at": self.c["at"], "limit": None})), \
                call({**self.env, **env}, tool("crown_jewel_suggestions", {"at": self.c["at"], "limit": None}))
            self.assertIn("etiquetas-logistica", [c["name"] for c in without[0]["candidates"]])
            self.assertNotIn("etiquetas-logistica", [c["name"] for c in with_[0]["candidates"]])
            self.assertEqual(with_[0]["total"], 4)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_unknown_proposal_stops_the_server(self):
        import subprocess
        r = subprocess.run([PYTHON, "-m", "incident", "--proposal", "rel-0000000000"], cwd=ROOT,
                           capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
        self.assertEqual(r.returncode, 2)
        self.assertIn("does not exist", r.stderr)


class Rediscovery(unittest.TestCase):
    """2.4: the proposal that recreates USES_IDENTITY, fixed by the server (reloads the stores)."""

    @classmethod
    def setUpClass(cls):
        from context.load import load
        from discovery import trial
        from discovery.discover import discover
        from discovery.evaluate import prepare_copy
        cls.graph, cls.facts = connect_stores()
        cls.load = load
        cls.c = json.loads((SOURCE_DIR / "scenario.json").read_text(encoding="utf-8"))
        answer_key = json.loads((SOURCE_DIR / "discovery_answer_key.json").read_text(encoding="utf-8"))
        cls.tmp = tempfile.TemporaryDirectory()
        cls.ws = prepare_copy(Path(cls.tmp.name) / "workspace", answer_key)
        assert load(SOURCE_DIR, cls.graph, cls.facts, cls.ws.ontology)["consistent"]
        _, generated = discover(cls.ws, cls.graph, cls.facts)
        cls.inv = next(p["id"] for p in generated if p["source"] == "compute_inventory" and p["kind"] == "new_relationship")
        trial.prepare(cls.inv, cls.ws, cls.graph, cls.facts, relationship_name="USES_IDENTITY")
        cls.index = f"portal-audit-test-{uuid.uuid4().hex[:8]}"

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()
        Facts().call("DELETE", f"{cls.index}?ignore_unavailable=true")
        assert cls.load(SOURCE_DIR, cls.graph, cls.facts)["consistent"]

    def hops(self, proposal=None):
        e = self.c["expected"]
        env = {"PORTAL_AUDIT_INDEX": self.index, "PORTAL_WORKSPACE": str(self.ws.root),
               **({"INCIDENT_PROPOSAL": proposal} if proposal else {})}
        t = call(env, tool("traverse", {"pattern": "T1071", "start": [e["address"]], "at": self.c["at"]}))[0]
        return {h["hop"]: sorted(n["id"] for n in h["reached"]) for h in t["hops"]}

    def test_without_and_with_the_proposal(self):
        e = self.c["expected"]
        self.assertEqual(self.hops()["identity"], [])
        with_it = self.hops(self.inv)
        self.assertEqual(with_it["identity"], [e["identity"]])
        self.assertEqual(with_it["reach"], sorted(e["reach"]))
        record = Audit(Facts(), index=self.index).search(action="mcp_tool", proposal=self.inv)
        self.assertTrue(record)


if __name__ == "__main__":
    unittest.main()
