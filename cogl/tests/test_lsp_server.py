"""The language server through the protocol: a test client starts `python -m cogl.lsp` and
speaks JSON-RPC over its standard input and output, with nothing specific to an editor."""
import json
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
EXAMPLE = DATA / "example"
TIMEOUT = 15


class Client:
    def __init__(self, root, initialization_options=None):
        self.process = subprocess.Popen([sys.executable, "-m", "cogl.lsp"], stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.inbox = queue.Queue()
        self.notifications = []
        self.next_id = 0
        threading.Thread(target=self._read, daemon=True).start()
        self.request("initialize", {"processId": None, "rootUri": root.as_uri(), "capabilities": {},
                                    "initializationOptions": initialization_options or {}})
        self.notify("initialized", {})
        self.versions = {}

    def _read(self):
        stream = self.process.stdout
        while True:
            length = None
            while True:
                header = stream.readline()
                if not header:
                    return
                header = header.decode("ascii").strip()
                if not header:
                    break
                name, _, value = header.partition(":")
                if name.lower() == "content-length":
                    length = int(value)
            self.inbox.put(json.loads(stream.read(length).decode("utf-8")))

    def send(self, message):
        body = json.dumps({"jsonrpc": "2.0", **message}).encode("utf-8")
        self.process.stdin.write(f"Content-Length: {len(body)}\r\n\r\n".encode("ascii") + body)
        self.process.stdin.flush()

    def notify(self, method, params):
        self.send({"method": method, "params": params})

    def request(self, method, params):
        self.next_id += 1
        self.send({"id": self.next_id, "method": method, "params": params})
        deadline = time.monotonic() + TIMEOUT
        while time.monotonic() < deadline:
            message = self._next(deadline)
            if message.get("id") == self.next_id and "method" not in message:
                if "error" in message:
                    raise AssertionError(message["error"])
                return message.get("result")
        raise AssertionError(f"no answer to {method}")

    def _next(self, deadline):
        try:
            message = self.inbox.get(timeout=max(deadline - time.monotonic(), 0.01))
        except queue.Empty:
            raise AssertionError("the server did not answer in time") from None
        if "method" in message and "id" not in message:
            self.notifications.append(message)
        return message

    def diagnostics(self, uri, after=0, predicate=lambda found: True):
        """Diagnostics of the first publish for `uri` after `after` notifications that meets `predicate`."""
        deadline = time.monotonic() + TIMEOUT
        while True:
            for message in self.notifications[after:]:
                if message["method"] == "textDocument/publishDiagnostics" and message["params"]["uri"] == uri \
                        and predicate(message["params"]["diagnostics"]):
                    return message["params"]["diagnostics"]
            if time.monotonic() > deadline:
                raise AssertionError(f"no diagnostics for {uri}")
            try:
                self._next(min(deadline, time.monotonic() + 0.5))
            except AssertionError:
                pass

    def published_for(self, uri):
        return [m for m in self.notifications
                if m["method"] == "textDocument/publishDiagnostics" and m["params"]["uri"] == uri]

    def open(self, path, text=None):
        uri = path.as_uri()
        self.versions[uri] = 1
        self.notify("textDocument/didOpen", {"textDocument": {
            "uri": uri, "languageId": "yaml", "version": 1,
            "text": path.read_text(encoding="utf-8") if text is None else text}})
        return uri

    def change(self, uri, text):
        self.versions[uri] += 1
        self.notify("textDocument/didChange", {"textDocument": {"uri": uri, "version": self.versions[uri]},
                                               "contentChanges": [{"text": text}]})

    def close(self):
        try:
            self.request("shutdown", None)
            self.notify("exit", None)
            self.process.wait(timeout=5)
        finally:
            if self.process.poll() is None:
                self.process.kill()
            self.process.stdin.close()
            self.process.stdout.close()
            self.process.stderr.close()


class Protocol(unittest.TestCase):
    options = None

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.folder = self.root / "ontology"
        shutil.copytree(EXAMPLE, self.folder)
        self.client = Client(self.root, self.options)

    def tearDown(self):
        self.client.close()
        self.tmp.cleanup()

    def broken_adapter(self):
        path = self.folder / "adapters" / "tenable_vm.yaml"
        return path, path.read_text(encoding="utf-8").replace("type: VirtualMachine", "type: Ghost")


class Server(Protocol):
    def test_adapter_with_an_error(self):
        path, text = self.broken_adapter()
        uri = self.client.open(path, text)
        found = self.client.diagnostics(uri)
        self.assertEqual([d["message"] for d in found],
                         ["adapters/tenable_vm.yaml: entities.machine (field asset.cloud.instance_id): unknown type Ghost"])
        line = text.split("\n").index("    type: Ghost")
        self.assertEqual(found[0]["range"], {"start": {"line": line, "character": 10},
                                             "end": {"line": line, "character": 15}})
        self.assertEqual(found[0]["severity"], 1)
        mark = len(self.client.notifications)
        self.client.change(uri, path.read_text(encoding="utf-8"))
        self.assertEqual(self.client.diagnostics(uri, after=mark), [])

    def test_type_deleted_in_the_open_ontology_breaks_an_open_pattern(self):
        pattern = self.client.open(self.folder / "patterns" / "T1071.yaml")
        self.assertEqual(self.client.diagnostics(pattern), [])
        ontology_path = self.folder / "ontology.yaml"
        text = ontology_path.read_text(encoding="utf-8")
        ontology = self.client.open(ontology_path, text)
        self.client.diagnostics(ontology)
        mark = len(self.client.notifications)
        workload = "  Workload:\n    is_a: Compute\n    description: Kubernetes workload (deployment, statefulset) and its pods.\n"
        runs_on = "  - name: RUNS_ON\n    from: [Workload]\n    to: [Cluster]\n"
        self.assertIn(workload, text)
        self.assertIn(runs_on, text)
        # the only relationship that names Workload now names its parent, so the ontology stays valid
        self.client.change(ontology, text.replace(workload, "").replace(runs_on, runs_on.replace("Workload", "Compute")))
        found = self.client.diagnostics(pattern, after=mark, predicate=bool)
        self.assertEqual([d["message"] for d in found], ["T1071.yaml: hops.cluster: unknown type Workload"])
        self.assertEqual(ontology_path.read_text(encoding="utf-8"), text)   # nothing was saved
        self.assertFalse([d for d in self.client.diagnostics(ontology, after=mark) if d["severity"] == 1])

    def test_yaml_outside_the_patterns_gets_nothing(self):
        other = self.root / "config" / "settings.yaml"
        other.parent.mkdir()
        other.write_text("storge: [\n", encoding="utf-8")
        other_uri = self.client.open(other)
        path, text = self.broken_adapter()
        adapter = self.client.open(path, text)
        self.client.diagnostics(adapter)
        self.assertEqual(self.client.published_for(other_uri), [])
        position = {"textDocument": {"uri": other_uri}, "position": {"line": 0, "character": 3}}
        self.assertIsNone(self.client.request("textDocument/hover", position))
        self.assertIsNone(self.client.request("textDocument/completion", position))

    def test_diagnostics_wait_for_the_last_change(self):
        path, text = self.broken_adapter()
        uri = self.client.open(path, text)
        for _ in range(5):
            self.client.change(uri, text)
        self.client.diagnostics(uri)
        time.sleep(0.6)
        self.client.request("textDocument/hover", {"textDocument": {"uri": uri}, "position": {"line": 0, "character": 0}})
        self.assertEqual(len(self.client.published_for(uri)), 1)

    def test_completion_hover_and_definition(self):
        path = self.folder / "patterns" / "T1078.004.yaml"
        text = path.read_text(encoding="utf-8")
        lines = text.split("\n")
        uri = self.client.open(path, text)
        line = lines.index("    relationship: AUTHENTICATES_AS")
        result = self.client.request("textDocument/completion", {
            "textDocument": {"uri": uri}, "position": {"line": line, "character": len(lines[line])}})
        self.assertEqual(result["items"][0]["label"], "AUTHENTICATES_AS")
        found = self.client.request("textDocument/hover", {"textDocument": {"uri": uri},
                                                           "position": {"line": line, "character": 22}})
        self.assertIn("**AUTHENTICATES_AS**", found["contents"]["value"])
        found = self.client.request("textDocument/definition", {"textDocument": {"uri": uri},
                                                                "position": {"line": line, "character": 22}})
        self.assertEqual(found["uri"], (self.folder / "ontology.yaml").as_uri())
        ontology_lines = (self.folder / "ontology.yaml").read_text(encoding="utf-8").split("\n")
        self.assertEqual(ontology_lines[found["range"]["start"]["line"]], "  - name: AUTHENTICATES_AS")


class Options(Protocol):
    options = {"docsUrl": "https://docs.example/cogl", "filePatterns": ["**/patterns/*.yaml"]}

    def test_file_patterns_and_docs_url(self):
        path, text = self.broken_adapter()
        adapter = self.client.open(path, text)
        pattern_path = self.folder / "patterns" / "T1071.yaml"
        pattern = self.client.open(pattern_path)
        self.client.diagnostics(pattern)
        self.assertEqual(self.client.published_for(adapter), [])
        line = pattern_path.read_text(encoding="utf-8").split("\n").index("hops:")
        found = self.client.request("textDocument/hover", {"textDocument": {"uri": pattern},
                                                           "position": {"line": line, "character": 1}})
        self.assertIn("https://docs.example/cogl/reference/pattern/#hops", found["contents"]["value"])


if __name__ == "__main__":
    unittest.main()
