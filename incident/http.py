"""Streamable HTTP for the incident MCP server, behind the portal's token check (design M3).

The ASGI middleware reads "Authorization: Bearer", checks the token with the portal's
Verifier (issuer, audience portal-web, signature from the realm JWKS) and requires the
tester role or above. It answers 401 or 403 before any MCP message reaches the server,
audits the refusal, and leaves the person in the request scope for the audit records.
"""
import json

import anyio

from portal.api.auth import KeySource, Settings as AuthSettings, TokenError, Verifier
from incident.server import build

MIN_ROLE = "tester"


class TokenGate:
    def __init__(self, app, verifier, settings):
        self.app, self.verifier, self.settings = app, verifier, settings

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = {k.decode().lower(): v.decode() for k, v in scope.get("headers", [])}
        scheme, _, token = headers.get("authorization", "").partition(" ")
        person = None
        if scheme.lower() != "bearer" or not token.strip():
            return await self.refuse(send, 401, "missing bearer token", None)
        try:
            person = self.verifier.person(token.strip())
        except TokenError as error:
            return await self.refuse(send, 401, f"invalid token: {error}", None)
        if not person.has(MIN_ROLE):
            return await self.refuse(send, 403, f"needs the {MIN_ROLE} role", person)
        scope.setdefault("state", {})["incident_person"] = person
        return await self.app(scope, receive, send)

    async def refuse(self, send, status, detail, person):
        record = {"person": person.username if person else None, "role": person.role if person else None,
                  "action": "mcp_http", "result": "refused", "detail": detail, "transport": "http",
                  "proposal": self.settings.proposal, "path": "/mcp"}
        await anyio.to_thread.run_sync(self.settings.audit.write, record)
        body = json.dumps({"detail": detail}).encode()
        extra = [(b"www-authenticate", b"Bearer")] if status == 401 else []
        await send({"type": "http.response.start", "status": status,
                    "headers": [(b"content-type", b"application/json"), *extra]})
        await send({"type": "http.response.body", "body": body})


def app(settings, verifier=None, host="127.0.0.1"):
    """The ASGI app: the SDK's Streamable HTTP app wrapped by the token gate."""
    settings.transport = "http"
    auth = AuthSettings.from_env()
    verifier = verifier or Verifier(auth, KeySource(auth.jwks_url))
    inner = build(settings).streamable_http_app(host=host)
    return TokenGate(inner, verifier, settings)
