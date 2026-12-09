"""Bridge between the browser editor and the COGL language server (design P11).

  WS /api/lsp

The browser opens a WebSocket and sends, as its first message, {"token": "<access token>"},
so the token never goes in the URL nor in the access logs. After that, each WebSocket
message is one JSON-RPC message of the Language Server Protocol.

For each session the bridge copies the ontology folder to a temporary directory and
starts `python -m cogl.lsp` there. The language server speaks over stdio with
Content-Length headers; the bridge adds and removes them. The browser names files as
file:///workspace/ontology/...; the bridge rewrites that prefix to the temporary folder
and back, so the browser never learns a server path.

Limits: at most MAX_SESSIONS sessions at once, and a session idle for IDLE_SECONDS is
closed. Closing a session stops the process and removes the temporary folder.
"""
import asyncio
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from portal.api.auth import TokenError

router = APIRouter()
MAX_SESSIONS = 4
IDLE_SECONDS = 600
AUTH_SECONDS = 10
CLIENT_ROOT = "file:///workspace"
DOCS_PATH = "/api/docs/cogl"
# The project's grammars the editor files use, copied into the session folder (lsp-registered-grammars).
GRAMMARS = [{"kind": "crown_jewels", "source": Path(__file__).resolve().parents[2] / "context" / "grammar" /
             "crown_jewels.schema.yaml", "files": ["**/ontology/crown_jewels.yaml"]}]

# Close codes (4000-4999 are free for applications).
UNAUTHORIZED, TOO_MANY, IDLE = 4401, 4429, 4408


class Sessions:
    """Counts the open editor sessions. Runs on the event loop thread, so no await is needed."""

    def __init__(self, limit=MAX_SESSIONS):
        self.limit = limit
        self.active = 0

    def acquire(self):
        if self.active >= self.limit:
            return False
        self.active += 1
        return True

    def release(self):
        self.active -= 1


def frame(body):
    data = body.encode("utf-8")
    return f"Content-Length: {len(data)}\r\n\r\n".encode("ascii") + data


async def read_message(stream):
    """One LSP message from the server's stdout, or None at the end."""
    length = None
    while True:
        line = await stream.readline()
        if not line:
            return None
        line = line.strip()
        if not line:
            break
        name, _, value = line.decode("ascii").partition(":")
        if name.lower() == "content-length":
            length = int(value.strip())
    if length is None:
        return None
    return (await stream.readexactly(length)).decode("utf-8")


def session_grammars():
    """The grammars option of the language server: schema paths relative to the session folder."""
    return [{"kind": g["kind"], "schema": f"grammars/{g['source'].name}", "files": g["files"]} for g in GRAMMARS]


def to_server(text, root_uri, docs_url):
    """Rewrites the client's file names to the session folder and sets the docs address and the
    project's grammars on initialize."""
    text = text.replace(CLIENT_ROOT, root_uri)
    message = json.loads(text)
    if message.get("method") == "initialize":
        params = message.setdefault("params", {})
        options = params.get("initializationOptions")
        params["initializationOptions"] = {**(options if isinstance(options, dict) else {}), "docsUrl": docs_url,
                                           "grammars": session_grammars()}
        params["rootUri"] = root_uri
        params["workspaceFolders"] = [{"uri": root_uri, "name": "workspace"}]
        text = json.dumps(message)
    return text


def to_client(text, root_uri):
    return text.replace(root_uri, CLIENT_ROOT)


async def authenticate(ws, verifier):
    try:
        first = await asyncio.wait_for(ws.receive_text(), timeout=AUTH_SECONDS)
        token = json.loads(first).get("token")
        if not isinstance(token, str) or not token:
            raise TokenError("first message must be {\"token\": ...}")
        person = verifier.person(token)
    except (asyncio.TimeoutError, json.JSONDecodeError, AttributeError, TokenError) as error:
        await ws.close(code=UNAUTHORIZED, reason=f"unauthorized: {error}"[:120])
        return None
    if not person.has("reader"):
        await ws.close(code=UNAUTHORIZED, reason="needs the reader role")
        return None
    return person


@router.websocket("/api/lsp")
async def lsp(ws: WebSocket):
    state = ws.app.state
    await ws.accept()
    person = await authenticate(ws, state.verifier)
    if person is None:
        return
    sessions = state.lsp_sessions
    if not sessions.acquire():
        state.audit.write({"person": person.username, "role": person.role, "action": "open_editor",
                           "result": "refused", "detail": "too many editor sessions", "path": "/api/lsp"})
        await ws.close(code=TOO_MANY, reason=f"at most {sessions.limit} editor sessions at once")
        return
    folder = Path(tempfile.mkdtemp(prefix="cogl-lsp-"))
    process = None
    try:
        shutil.copytree(state.workspace.ontology, folder / "ontology",
                        ignore=shutil.ignore_patterns("__pycache__", "*.py"))
        (folder / "grammars").mkdir()
        for grammar in GRAMMARS:
            shutil.copy(grammar["source"], folder / "grammars" / grammar["source"].name)
        root_uri = folder.as_uri()
        origin = ws.headers.get("origin") or ""
        docs_url = f"{origin}{DOCS_PATH}" if origin else DOCS_PATH
        state.audit.write({"person": person.username, "role": person.role, "action": "open_editor",
                           "result": "ok", "path": "/api/lsp"})
        await ws.send_text(json.dumps({"bridge": "ready", "root": CLIENT_ROOT, "role": person.role,
                                       "can_save": person.has("tester")}))
        process = await asyncio.create_subprocess_exec(
            sys.executable, "-m", "cogl.lsp", cwd=str(folder),
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
        last = {"at": time.monotonic()}

        async def from_client():
            while True:
                text = await ws.receive_text()
                last["at"] = time.monotonic()
                process.stdin.write(frame(to_server(text, root_uri, docs_url)))
                await process.stdin.drain()

        async def from_server():
            while True:
                text = await read_message(process.stdout)
                if text is None:
                    return
                last["at"] = time.monotonic()
                await ws.send_text(to_client(text, root_uri))

        async def watchdog():
            while time.monotonic() - last["at"] < state.lsp_idle_seconds:
                await asyncio.sleep(min(5.0, state.lsp_idle_seconds / 4))
            await ws.close(code=IDLE, reason="the editor session was idle and was closed")

        tasks = [asyncio.create_task(t()) for t in (from_client, from_server, watchdog)]
        done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for t in pending:
            t.cancel()
        for t in done:
            if t.exception() and not isinstance(t.exception(), (WebSocketDisconnect, RuntimeError)):
                raise t.exception()
    except WebSocketDisconnect:
        pass
    finally:
        # Synchronous first: the handler may be cancelled at the next await.
        if process is not None and process.returncode is None:
            process.kill()
        shutil.rmtree(folder, ignore_errors=True)
        sessions.release()
        if process is not None:
            try:
                await process.wait()
            except (asyncio.CancelledError, ProcessLookupError):
                pass
