"""The language server bridge /api/lsp (design P11; task 6.3), with a real python -m cogl.lsp process."""
import json
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from discovery.workspace import Workspace
from portal.api import lsp
from portal.api.app import create_app
from portal.api.jobs import Jobs, MemoryJobStore
from portal.api.results import MemoryResults
from tests.portal_support import SETTINGS, Keys, MemoryAudit

ROOT = Path(__file__).resolve().parent.parent
URI = "file:///workspace/ontology/ontology.yaml"


def sessions_on_disk():
    return {p.name for p in Path(tempfile.gettempdir()).glob("cogl-lsp-*")}


class Bridge(unittest.TestCase):
    def setUp(self):
        self.keys, self.audit = Keys(), MemoryAudit()
        self.app = create_app(settings=SETTINGS, keys=self.keys, audit=self.audit, workspace=Workspace(ROOT),
                              results=MemoryResults(), jobs=Jobs(MemoryJobStore()))
        self.client = TestClient(self.app)

    def open(self, role="reader"):
        ws = self.client.websocket_connect("/api/lsp", headers={"origin": "http://127.0.0.1:5173"})
        socket = ws.__enter__()
        socket.send_text(json.dumps({"token": self.keys.token(role)}))
        return ws, socket

    def until(self, socket, test, limit=50):
        for _ in range(limit):
            message = json.loads(socket.receive_text())
            if test(message):
                return message
        self.fail("message not received")

    def test_diagnostics_hover_and_cleanup(self):
        before = sessions_on_disk()
        ws, socket = self.open()
        ready = json.loads(socket.receive_text())
        self.assertEqual((ready["bridge"], ready["role"], ready["can_save"]), ("ready", "reader", False))
        self.assertEqual(len(sessions_on_disk() - before), 1)
        socket.send_text(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                                     "params": {"processId": None, "rootUri": "file:///workspace",
                                                "capabilities": {}}}))
        init = self.until(socket, lambda m: m.get("id") == 1)
        self.assertIn("capabilities", init["result"])
        socket.send_text(json.dumps({"jsonrpc": "2.0", "method": "initialized", "params": {}}))
        text = (ROOT / "ontology" / "ontology.yaml").read_text(encoding="utf-8").replace(
            "  Workload:\n    is_a: Compute\n", "  Workload:\n    is_a: Compute\n    storge: graph\n")
        socket.send_text(json.dumps({"jsonrpc": "2.0", "method": "textDocument/didOpen", "params": {
            "textDocument": {"uri": URI, "languageId": "yaml", "version": 1, "text": text}}}))
        diagnostics = self.until(socket, lambda m: m.get("method") == "textDocument/publishDiagnostics"
                                 and m["params"]["diagnostics"])
        self.assertEqual(diagnostics["params"]["uri"], URI)
        messages = " ".join(d["message"] for d in diagnostics["params"]["diagnostics"])
        self.assertIn("storge", messages)
        self.assertIn("storage", messages)
        self.assertNotIn("cogl-lsp-", json.dumps(diagnostics))
        line = text.split("\n").index("    is_a: Compute", text.split("\n").index("  Workload:"))
        socket.send_text(json.dumps({"jsonrpc": "2.0", "id": 2, "method": "textDocument/hover", "params": {
            "textDocument": {"uri": URI}, "position": {"line": line, "character": 5}}}))
        hover = self.until(socket, lambda m: m.get("id") == 2)
        self.assertIn("http://127.0.0.1:5173/api/docs/cogl/reference/ontology/#is_a", json.dumps(hover))
        ws.__exit__(None, None, None)
        for _ in range(50):
            if not (sessions_on_disk() - before):
                break
            import time
            time.sleep(0.1)
        self.assertEqual(sessions_on_disk() - before, set())
        self.assertEqual(self.app.state.lsp_sessions.active, 0)

    # lsp-registered-grammars 3.2: the crown jewels file gets its shape errors while typing, and the client
    # can neither see nor replace the grammar path of the session.
    def test_crown_jewels_shape_while_typing(self):
        ws, socket = self.open()
        socket.receive_text()
        socket.send_text(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "processId": None, "rootUri": "file:///workspace", "capabilities": {},
            "initializationOptions": {"grammars": [{"kind": "crown_jewels", "schema": "/etc/passwd",
                                                    "files": ["**/*.yaml"]}]}}}))
        self.until(socket, lambda m: m.get("id") == 1)
        socket.send_text(json.dumps({"jsonrpc": "2.0", "method": "initialized", "params": {}}))
        uri = "file:///workspace/ontology/crown_jewels.yaml"
        text = (ROOT / "ontology" / "crown_jewels.yaml").read_text(encoding="utf-8").replace("    reason:", "    rationale:", 1)
        socket.send_text(json.dumps({"jsonrpc": "2.0", "method": "textDocument/didOpen", "params": {
            "textDocument": {"uri": uri, "languageId": "yaml", "version": 1, "text": text}}}))
        found = self.until(socket, lambda m: m.get("method") == "textDocument/publishDiagnostics"
                           and m["params"]["uri"] == uri and m["params"]["diagnostics"])
        messages = " ".join(d["message"] for d in found["params"]["diagnostics"])
        self.assertIn("crown_jewels.yaml: ", messages)
        self.assertIn("rationale", messages)
        self.assertNotIn("grammar crown_jewels", messages)
        self.assertNotIn("cogl-lsp-", json.dumps(found))
        line = text.split("\n").index("    rationale: >") if "    rationale: >" in text.split("\n") else None
        self.assertIsNotNone(line)
        self.assertEqual(found["params"]["diagnostics"][0]["range"]["start"]["line"], line)
        ws.__exit__(None, None, None)

    def test_without_token_the_connection_is_closed(self):
        with self.client.websocket_connect("/api/lsp") as socket:
            socket.send_text(json.dumps({"hello": 1}))
            with self.assertRaises(WebSocketDisconnect) as closed:
                socket.receive_text()
        self.assertEqual(closed.exception.code, lsp.UNAUTHORIZED)
        with self.client.websocket_connect("/api/lsp") as socket:
            socket.send_text(json.dumps({"token": "not.a.token"}))
            with self.assertRaises(WebSocketDisconnect) as closed:
                socket.receive_text()
        self.assertEqual(closed.exception.code, lsp.UNAUTHORIZED)

    def test_session_limit(self):
        self.app.state.lsp_sessions = lsp.Sessions(limit=1)
        ws, socket = self.open()
        socket.receive_text()
        ws2, second = self.open()
        with self.assertRaises(WebSocketDisconnect) as closed:
            second.receive_text()
        self.assertEqual(closed.exception.code, lsp.TOO_MANY)
        self.assertEqual(self.audit.records[-1]["result"], "refused")
        ws.__exit__(None, None, None)

    def test_idle_session_is_closed(self):
        self.app.state.lsp_idle_seconds = 0.5
        ws, socket = self.open()
        socket.receive_text()
        with self.assertRaises(WebSocketDisconnect) as closed:
            socket.receive_text()
        self.assertEqual(closed.exception.code, lsp.IDLE)

    def test_docs_site_is_served(self):
        if not (ROOT / "cogl" / "site").is_dir():
            self.skipTest("docs site not built")
        r = self.client.get("/api/docs/cogl/reference/ontology/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("is_a", r.text)


if __name__ == "__main__":
    unittest.main()
