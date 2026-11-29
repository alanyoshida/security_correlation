"""Creates one test user per portal role in the local Keycloak, with generated passwords kept in .env.

Idempotent: a user that exists keeps its password from .env, and a missing
variable gets a new password. Passwords are never printed.

Usage:
  .venv/bin/python -m portal.keycloak.create_users          # create or update the users
  .venv/bin/python -m portal.keycloak.create_users --check  # get a token per user and show its roles
"""
import argparse
import base64
import json
import secrets
import sys
import urllib.error
import urllib.parse
import urllib.request

from context.stores import ROOT, config

KEYCLOAK = "http://127.0.0.1:8080"
REALM = "context-graph"
CHECK_CLIENT = "portal-cli"
ROLES = ("reader", "tester", "approver")
ENV_FILE = ROOT / ".env"


def variable(role):
    return f"PORTAL_{role.upper()}_PASSWORD"


class KeycloakError(RuntimeError):
    pass


def _call(method, path, token=None, body=None, form=None):
    data, headers = None, {}
    if form is not None:
        data = urllib.parse.urlencode(form).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    elif body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(KEYCLOAK + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            text = r.read().decode()
            return json.loads(text) if text else None
    except urllib.error.HTTPError as e:
        raise KeycloakError(f"{method} {path}: HTTP {e.code} {e.read().decode()[:300]}") from e
    except urllib.error.URLError as e:
        raise KeycloakError(f"{method} {path}: {e.reason} (is the keycloak service up?)") from e


def admin_token(password):
    return _call("POST", "/realms/master/protocol/openid-connect/token",
                 form={"grant_type": "password", "client_id": "admin-cli", "username": "admin",
                       "password": password})["access_token"]


def user_token(username, password):
    return _call("POST", f"/realms/{REALM}/protocol/openid-connect/token",
                 form={"grant_type": "password", "client_id": CHECK_CLIENT, "username": username,
                       "password": password, "scope": "openid"})["access_token"]


def claims(token):
    payload = token.split(".")[1]
    return json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))


def save_passwords(passwords):
    """Writes the PORTAL_*_PASSWORD variables to .env, keeping every other line as it is."""
    lines = ENV_FILE.read_text(encoding="utf-8").splitlines() if ENV_FILE.exists() else []
    pending = dict(passwords)
    out = []
    for line in lines:
        key = line.split("=", 1)[0].strip()
        if key in pending:
            out.append(f"{key}={pending.pop(key)}")
        else:
            out.append(line)
    if pending:
        out += ["", "# Usuários de teste do portal (portal/keycloak/create_users.py). Gerados automaticamente."]
        out += [f"{k}={v}" for k, v in pending.items()]
    ENV_FILE.write_text("\n".join(out) + "\n", encoding="utf-8")


def ensure_user(token, role, password):
    base = f"/admin/realms/{REALM}"
    found = _call("GET", f"{base}/users?exact=true&username={role}", token)
    if found:
        user_id, action = found[0]["id"], "updated"
    else:
        _call("POST", f"{base}/users", token, body={
            "username": role, "enabled": True, "emailVerified": True,
            "firstName": "Test", "lastName": role.capitalize(), "email": f"{role}@portal.test"})
        user_id, action = _call("GET", f"{base}/users?exact=true&username={role}", token)[0]["id"], "created"
    _call("PUT", f"{base}/users/{user_id}/reset-password", token,
          body={"type": "password", "value": password, "temporary": False})
    wanted = _call("GET", f"{base}/roles/{role}", token)
    mappings = _call("GET", f"{base}/users/{user_id}/role-mappings/realm", token)
    current = {r["name"] for r in mappings}
    extra = [r for r in mappings if r["name"] in ROLES and r["name"] != role]
    if extra:
        _call("DELETE", f"{base}/users/{user_id}/role-mappings/realm", token, body=extra)
    if role not in current:
        _call("POST", f"{base}/users/{user_id}/role-mappings/realm", token, body=[wanted])
    return action


def create(values):
    admin_password = values.get("KEYCLOAK_ADMIN_PASSWORD")
    if not admin_password:
        raise KeycloakError("define KEYCLOAK_ADMIN_PASSWORD in .env (see .env.example)")
    token = admin_token(admin_password)
    passwords = {variable(r): values.get(variable(r)) or secrets.token_urlsafe(18) for r in ROLES}
    save_passwords(passwords)
    for role in ROLES:
        action = ensure_user(token, role, passwords[variable(role)])
        print(f"{role:9} {action}, role {role}, password in .env as {variable(role)}")


def check(values):
    ok = True
    for role in ROLES:
        password = values.get(variable(role))
        if not password:
            print(f"{role:9} missing {variable(role)} in .env; run without --check first")
            ok = False
            continue
        c = claims(user_token(role, password))
        roles = sorted(set(c.get("realm_access", {}).get("roles", [])) & set(ROLES))
        aud = c.get("aud")
        right = roles == [role] and "portal-web" in (aud if isinstance(aud, list) else [aud])
        ok &= right
        print(f"{role:9} {'ok' if right else 'WRONG'}  roles={roles} name={c.get('name')!r} "
              f"email={c.get('email')!r} aud={aud} iss={c.get('iss')}")
    return ok


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="get a token per user and show its roles")
    args = parser.parse_args(argv)
    try:
        if args.check:
            return 0 if check(config()) else 1
        create(config())
        return 0 if check(config()) else 1
    except KeycloakError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
