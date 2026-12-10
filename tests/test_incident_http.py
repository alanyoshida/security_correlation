"""The incident MCP server over Streamable HTTP, behind the token gate (spec incident-mcp; task 3.2).

The server runs in a thread with uvicorn on a free port; tokens are signed by a key made
for the test (tests/portal_support.py). Audit records go to a test index, removed at the end.
"""
import json
import socket
import threading
import time
import unittest
import urllib.error
import urllib.request
import uuid

import anyio
import httpx2
import uvicorn
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from context.stores import Facts
from discovery.workspace import Workspace
from incident.http import app
from incident.server import Settings
from portal.api.audit import Audit
from portal.api.auth import Verifier
from tests.portal_support import SETTINGS, Keys
from tests.test_portal_graph import stores_ready


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@unittest.skipUnless(stores_ready(), "stores with the synthetic data are not up")
class Http(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.keys = Keys()
        cls.index = f"portal-audit-test-{uuid.uuid4().hex[:8]}"
        cls.audit = Audit(Facts(), index=cls.index)
        settings = Settings(workspace=Workspace(), audit=cls.audit).prepare()
        cls.port = free_port()
        cls.url = f"http://127.0.0.1:{cls.port}/mcp"
        config = uvicorn.Config(app(settings, verifier=Verifier(SETTINGS, cls.keys)), host="127.0.0.1",
                                port=cls.port, log_level="warning")
        cls.server = uvicorn.Server(config)
        cls.thread = threading.Thread(target=cls.server.run, daemon=True)
        cls.thread.start()
        for _ in range(100):
            if cls.server.started:
                break
            time.sleep(0.05)

    @classmethod
    def tearDownClass(cls):
        cls.server.should_exit = True
        cls.thread.join(timeout=10)
        Facts().call("DELETE", f"{cls.index}?ignore_unavailable=true")

    def raw_status(self, headers):
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}}}).encode()
        req = urllib.request.Request(self.url, data=body, method="POST", headers={
            "Content-Type": "application/json", "Accept": "application/json, text/event-stream", **headers})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status
        except urllib.error.HTTPError as e:
            return e.code

    def test_tokens(self):
        self.assertEqual(self.raw_status({}), 401)
        self.assertEqual(self.raw_status({"Authorization": "Basic x"}), 401)
        self.assertEqual(self.raw_status(self.keys.header("tester", expires_in=-120)), 401)
        self.assertEqual(self.raw_status(self.keys.header("tester", issuer="http://other.test/realms/x")), 401)
        self.assertEqual(self.raw_status(self.keys.header("reader")), 403)
        refused = self.audit.search(action="mcp_http", result="refused")
        self.assertTrue(any(r.get("person") == "reader" for r in refused))
        self.assertTrue(all(r["transport"] == "http" for r in refused))

    def test_tester_uses_the_tools(self):
        async def main():
            async with httpx2.AsyncClient(headers=self.keys.header("tester"), timeout=30) as client:
                async with streamable_http_client(self.url, http_client=client) as (r, w, *_):
                    async with ClientSession(r, w) as s:
                        await s.initialize()
                        names = [t.name for t in (await s.list_tools()).tools]
                        res = await s.call_tool("list_patterns", {})
                        return names, json.loads(res.content[0].text)
        names, patterns = anyio.run(main)
        self.assertEqual(names, ["list_patterns", "resolve_observable", "traverse", "search_facts", "attack_paths", "crown_jewel_suggestions"])
        self.assertIn("T1071", [p["technique"] for p in patterns["patterns"]])
        calls = self.audit.search(action="mcp_tool", target="list_patterns")
        self.assertEqual((calls[0]["person"], calls[0]["role"], calls[0]["transport"]), ("tester", "tester", "http"))


if __name__ == "__main__":
    unittest.main()
