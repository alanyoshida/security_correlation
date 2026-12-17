"""Rehearsal of the identity configuration with the project's local Keycloak (openspec/changes/identity-provider-config, D8).

Creates a synthetic realm, separate from the portal's (corp-sintetico), with people, a password policy, OTP for
some of them and an external SAML provider. Captures its state in the common envelope of context/idp_history.py,
changes some settings (removes the OTP of an admin, loosens the password policy), captures again, and runs the
result through the collector and the adapters, without the stores. Writes the captured items and a summary to
experiments/idp-rehearsal/data/ and deletes the realm at the end (--keep keeps it).

The admin password is read from .env (KEYCLOAK_ADMIN_PASSWORD) and never printed. The secrets of the
credentials never leave Keycloak: of each credential only the type and the creation date are read.

  .venv/bin/python experiments/idp-rehearsal/export_keycloak.py
"""
import argparse
import json
import secrets
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "cogl" / "src")]

from context import idp_history  # noqa: E402
from context.adapt import EntityIndex, apply  # noqa: E402
from context.stores import config  # noqa: E402
from ontology import validate  # noqa: E402
from portal.keycloak.create_users import KeycloakError, _call, admin_token  # noqa: E402

REALM = "corp-sintetico"
PORTAL_REALM = "context-graph"  # never touched
PROVIDER_ID = f"keycloak:{REALM}"
OUT = Path(__file__).resolve().parent / "data"
PEOPLE = [("joana.exemplo", ["user"], True), ("carla.exemplo", ["user", "admin"], True),
          ("diego.exemplo", ["user"], False)]


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def millis_iso(value):
    return datetime.fromtimestamp(value / 1000, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if value else None


def otp_credential():
    """An OTP credential with a random seed: it only exists inside Keycloak and is never read back."""
    return {"type": "otp", "userLabel": "celular",
            "secretData": json.dumps({"value": secrets.token_hex(10)}),
            "credentialData": json.dumps({"subType": "totp", "digits": 6, "counter": 0, "period": 30,
                                          "algorithm": "HmacSHA1"})}


def create_realm(token):
    assert REALM != PORTAL_REALM
    if any(r["realm"] == REALM for r in _call("GET", "/admin/realms", token)):
        _call("DELETE", f"/admin/realms/{REALM}", token)
    _call("POST", "/admin/realms", token, body={
        "realm": REALM, "displayName": "Corp sintético (ensaio)", "enabled": True,
        "passwordPolicy": "length(12) and digits(1) and notUsername",
        "roles": {"realm": [{"name": "user"}, {"name": "admin"}]},
        "users": [{"username": name, "email": f"{name}@exemplo.test", "enabled": True, "realmRoles": roles,
                   "credentials": [otp_credential()] if otp else []} for name, roles, otp in PEOPLE],
        "identityProviders": [{"alias": "idp-externo", "providerId": "saml", "enabled": True,
                               "config": {"idpEntityId": "https://login.idp-desconhecido.test/saml",
                                          "singleSignOnServiceUrl": "https://login.idp-desconhecido.test/sso"}}]})


def capture(token):
    """The realm, its people, its OTP step and its external providers, in the common envelope."""
    base, at = f"/admin/realms/{REALM}", now()
    realm = _call("GET", base, token)
    providers = _call("GET", f"{base}/identity-provider/instances", token)
    items = [{"provider": "keycloak", "provider_id": PROVIDER_ID, "object_type": "provider",
              "object_id": PROVIDER_ID, "captured_at": at, "status": "present", "configuration": {
                  "realm": realm["realm"], "displayName": realm.get("displayName"),
                  "issuer": f"http://127.0.0.1:8080/realms/{REALM}", "passwordPolicy": realm.get("passwordPolicy"),
                  "identityProviders": [{"alias": p["alias"], "providerId": p["providerId"],
                                         "issuer": (p.get("config") or {}).get("idpEntityId")} for p in providers]}}]
    for user in _call("GET", f"{base}/users?briefRepresentation=false&max=1000", token):
        roles = [r["name"] for r in _call("GET", f"{base}/users/{user['id']}/role-mappings/realm", token)]
        credentials = [{"type": c["type"], "createdDate": millis_iso(c.get("createdDate"))}  # no secret
                       for c in _call("GET", f"{base}/users/{user['id']}/credentials", token)]
        items.append({"provider": "keycloak", "provider_id": PROVIDER_ID, "object_type": "user",
                      "object_id": f"{PROVIDER_ID}/users/{user['username']}", "captured_at": at, "status": "present",
                      "configuration": {"username": user["username"], "email": user.get("email"),
                                        "enabled": user.get("enabled", True),
                                        "realmRoles": sorted(r for r in roles if r in ("user", "admin")),
                                        "credentials": credentials}})
    for execution in _call("GET", f"{base}/authentication/flows/browser/executions", token):
        if execution.get("providerId") == "auth-otp-form":
            items.append({"provider": "keycloak", "provider_id": PROVIDER_ID, "object_type": "policy",
                          "object_id": f"{PROVIDER_ID}/policies/browser-otp", "captured_at": at,
                          "status": "present", "configuration": {
                              "alias": "browser-otp", "providerId": "auth-otp-form",
                              "requirement": execution.get("requirement")}})
    return items


def change(token):
    """Removes the OTP of the admin and loosens the password policy."""
    base = f"/admin/realms/{REALM}"
    carla = _call("GET", f"{base}/users?exact=true&username=carla.exemplo", token)[0]
    for c in _call("GET", f"{base}/users/{carla['id']}/credentials", token):
        if c["type"] == "otp":
            _call("DELETE", f"{base}/users/{carla['id']}/credentials/{c['id']}", token)
    realm = _call("GET", base, token)
    _call("PUT", base, token, body={**realm, "passwordPolicy": "length(6)"})


def through_the_adapters(items):
    """The derived sources through the adapters, over an empty graph: facts, created nodes, pending items."""
    model, adapters = validate.load_model(), validate.load_adapters()
    derived = idp_history.derive(items)
    index = EntityIndex([], model)
    _, edges, pending_inventory = apply(adapters["idp_inventory"], derived["idp_inventory"], index, model.version)
    facts, _, pending_facts = apply(adapters["idp_config"], derived["idp_config"], index, model.version)
    return derived, facts, edges, {**pending_inventory, **pending_facts}, index.created


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--keep", action="store_true", help="keep the synthetic realm in Keycloak")
    args = parser.parse_args(argv)
    password = config().get("KEYCLOAK_ADMIN_PASSWORD")
    if not password:
        print("define KEYCLOAK_ADMIN_PASSWORD in .env", file=sys.stderr)
        return 1
    try:
        token = admin_token(password)
        create_realm(token)
        items = capture(token)
        change(token)
        token = admin_token(password)
        items += capture(token)
        if not args.keep:
            _call("DELETE", f"/admin/realms/{REALM}", token)
    except KeycloakError as error:
        print(error, file=sys.stderr)
        return 1
    derived, facts, edges, pending, created = through_the_adapters(items)
    carla = f"{PROVIDER_ID}/users/carla.exemplo"
    summary = {
        "items": len(items),
        "changes": sorted((f["config"]["object_id"].rsplit("/", 1)[-1], f["change"]["setting"])
                          for f in facts if f["change"]["setting"] != "status"),
        "facts_without_target": sum(1 for f in facts if "target" not in f["context"]),
        "nodes": sorted(f"{n['type']}:{n['props']['name']}" for n in created.values()),
        "edges": sorted({e["relationship"] for e in edges}),
        "carla_mfa_now": [d["person"].get("mfa") for d in derived["idp_inventory"]
                          if d["kind"] == "person" and d["person"]["id"] == carla],
        "pending": pending,
        "secret_in_items": any("secretData" in json.dumps(i) or "credentialData" in json.dumps(i) for i in items),
    }
    OUT.mkdir(exist_ok=True)
    (OUT / "idp_config_items.json").write_text(json.dumps(items, indent=1, ensure_ascii=False), encoding="utf-8")
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=1, ensure_ascii=False))
    return 0 if not pending and not summary["facts_without_target"] and not summary["secret_in_items"] else 1


if __name__ == "__main__":
    sys.exit(main())
