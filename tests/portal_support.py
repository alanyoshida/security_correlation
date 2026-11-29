"""Helpers for the portal API tests: signed test tokens and an in-memory audit store."""
import time

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from portal.api.auth import Settings

SETTINGS = Settings(issuer="http://issuer.test/realms/context-graph", audience="portal-web")


class Keys:
    """Signs tokens with a key generated for the test and serves its public half as the key source."""

    def __init__(self):
        self.private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.public = self.private.public_key()

    def key_for(self, token):
        return self.public

    def token(self, role=None, username=None, name=None, email="", issuer=SETTINGS.issuer,
              audience=SETTINGS.audience, expires_in=300, key=None, **extra):
        username = username or (role or "nobody")
        now = int(time.time())
        claims = {"iss": issuer, "aud": audience, "sub": f"id-{username}", "iat": now, "exp": now + expires_in,
                  "preferred_username": username, "name": name or f"Test {username.capitalize()}",
                  "email": email if email != "" else f"{username}@portal.test",
                  "realm_access": {"roles": [role] if role else []}, **extra}
        claims = {k: v for k, v in claims.items() if v is not None}
        return jwt.encode(claims, key or self.private, algorithm="RS256")

    def header(self, role=None, **kwargs):
        return {"Authorization": f"Bearer {self.token(role, **kwargs)}"}


class MemoryAudit:
    """Same interface as portal.api.audit.Audit, keeping the records in a list."""

    def __init__(self):
        from portal.api import audit
        self._audit = audit
        self.records = []

    def write(self, record):
        doc = {k: v for k, v in record.items() if v is not None}
        doc.setdefault("at", self._audit.now())
        self.records.append(doc)
        return doc

    def record(self, *args, **kwargs):
        return self._audit.Audit.record(self, *args, **kwargs)

    def refusal(self, request, person, detail):
        return self.record(request, person, "refused", detail=detail)
