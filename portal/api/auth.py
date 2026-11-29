"""Access to the portal API: OIDC token validation and cumulative roles (design P2).

The browser sends the Keycloak access token as "Authorization: Bearer ...". The API
checks the signature against the keys of the realm (JWKS, cached), the issuer,
the audience and the expiry, and reads the roles from realm_access.roles.

Roles are cumulative in the portal: approver includes tester, and tester includes
reader. The author of every decision comes from the token (Person.author), never
from the request.
"""
import os
from dataclasses import dataclass, field

import jwt
from fastapi import HTTPException, Request

from context.git import AUTHOR

ROLES = ("reader", "tester", "approver")
LEVEL = {role: i for i, role in enumerate(ROLES)}
ALGORITHMS = ["RS256"]
LEEWAY_SECONDS = 30


@dataclass(frozen=True)
class Settings:
    issuer: str = "http://127.0.0.1:8080/realms/context-graph"
    audience: str = "portal-web"

    @property
    def jwks_url(self):
        return f"{self.issuer}/protocol/openid-connect/certs"

    @classmethod
    def from_env(cls):
        return cls(issuer=os.environ.get("PORTAL_OIDC_ISSUER", cls.issuer),
                   audience=os.environ.get("PORTAL_OIDC_AUDIENCE", cls.audience))


@dataclass(frozen=True)
class Person:
    """The authenticated person, as the token describes them."""
    username: str
    name: str
    email: str | None
    roles: frozenset = field(default_factory=frozenset)

    @property
    def role(self):
        """The highest portal role held, or None."""
        held = [r for r in ROLES if r in self.roles]
        return held[-1] if held else None

    def has(self, role):
        return self.role is not None and LEVEL[self.role] >= LEVEL[role]

    @property
    def author(self):
        """'Name <email>', the form context.git.AUTHOR accepts for the commits of the decisions."""
        value = f"{self.name} <{self.email}>" if self.email else ""
        if not AUTHOR.match(value):
            raise HTTPException(403, "the token has no usable name and e-mail for the author of a decision")
        return value


class KeySource:
    """Signing keys of the realm, from its JWKS endpoint, cached by PyJWT."""

    def __init__(self, jwks_url):
        self.client = jwt.PyJWKClient(jwks_url, cache_keys=True, lifespan=600, timeout=10)

    def key_for(self, token):
        return self.client.get_signing_key_from_jwt(token).key


class TokenError(Exception):
    pass


class Verifier:
    def __init__(self, settings, keys):
        self.settings = settings
        self.keys = keys

    def person(self, token):
        """The Person of a valid token. Raises TokenError otherwise."""
        try:
            key = self.keys.key_for(token)
            claims = jwt.decode(token, key, algorithms=ALGORITHMS, audience=self.settings.audience,
                                issuer=self.settings.issuer, leeway=LEEWAY_SECONDS,
                                options={"require": ["exp", "iat", "iss", "aud", "sub"]})
        except (jwt.PyJWTError, OSError) as error:
            raise TokenError(str(error)) from error
        roles = frozenset((claims.get("realm_access") or {}).get("roles") or []) & set(ROLES)
        username = claims.get("preferred_username") or claims["sub"]
        return Person(username=username, name=claims.get("name") or username, email=claims.get("email"),
                      roles=roles)


def bearer(request):
    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    return token.strip() if scheme.lower() == "bearer" and token.strip() else None


def _refuse(request, status, detail, person=None):
    audit = getattr(request.app.state, "audit", None)
    if audit is not None:
        audit.refusal(request, person, detail)
    headers = {"WWW-Authenticate": "Bearer"} if status == 401 else None
    raise HTTPException(status, detail, headers=headers)


def authenticate(request: Request):
    """Dependency: the Person of the request, or 401."""
    token = bearer(request)
    if token is None:
        _refuse(request, 401, "missing bearer token")
    try:
        return request.app.state.verifier.person(token)
    except TokenError as error:
        _refuse(request, 401, f"invalid token: {error}")


def require(role):
    """Dependency factory: the Person of the request when they hold `role` or a higher one; else 401 or 403."""
    if role not in LEVEL:
        raise ValueError(f"unknown role {role}")

    def dependency(request: Request):
        person = authenticate(request)
        if not person.has(role):
            _refuse(request, 403, f"needs the {role} role", person)
        return person

    dependency.__name__ = f"require_{role}"
    return dependency
