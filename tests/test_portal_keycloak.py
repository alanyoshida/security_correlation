"""The portal realm (portal/keycloak/realm.json) and, when Keycloak is up, the test users.

The realm file is versioned, so it must carry no secret. The live check needs the
keycloak service of docker-compose.yml and the users of portal/keycloak/create_users.py;
without them it is skipped.
"""
import json
import unittest
import urllib.request
from pathlib import Path

from context.stores import config
from portal.keycloak import create_users

ROOT = Path(__file__).resolve().parent.parent
REALM = json.loads((ROOT / "portal" / "keycloak" / "realm.json").read_text(encoding="utf-8"))
SECRET_KEYS = {"secret", "password", "credentials", "users", "privateKey", "clientSecret"}


def keys(value):
    if isinstance(value, dict):
        for k, v in value.items():
            yield k
            yield from keys(v)
    elif isinstance(value, list):
        for v in value:
            yield from keys(v)


def keycloak_up():
    try:
        with urllib.request.urlopen(f"{create_users.KEYCLOAK}/realms/{create_users.REALM}", timeout=3):
            return True
    except OSError:
        return False


class RealmFile(unittest.TestCase):
    def test_no_secret_in_the_realm(self):
        self.assertEqual(SECRET_KEYS & set(keys(REALM)), set())

    def test_roles(self):
        self.assertEqual([r["name"] for r in REALM["roles"]["realm"]], list(create_users.ROLES))

    def test_web_client_is_public_with_pkce(self):
        web = next(c for c in REALM["clients"] if c["clientId"] == "portal-web")
        self.assertTrue(web["publicClient"])
        self.assertTrue(web["standardFlowEnabled"])
        self.assertFalse(web["implicitFlowEnabled"])
        self.assertFalse(web["directAccessGrantsEnabled"])
        self.assertEqual(web["attributes"]["pkce.code.challenge.method"], "S256")
        self.assertEqual(web["redirectUris"], ["http://127.0.0.1:5173/*"])

    def test_tokens_carry_name_email_roles_and_audience(self):
        for client in REALM["clients"]:
            mappers = {m["protocolMapper"] for m in client["protocolMappers"]}
            self.assertLessEqual({"oidc-audience-mapper", "oidc-full-name-mapper",
                                  "oidc-usermodel-attribute-mapper", "oidc-usermodel-realm-role-mapper"}, mappers,
                                 client["clientId"])


@unittest.skipUnless(keycloak_up(), "keycloak service is not up")
class TestUsers(unittest.TestCase):
    def test_each_user_gets_its_own_role(self):
        values = config()
        for role in create_users.ROLES:
            password = values.get(create_users.variable(role))
            if not password:
                self.skipTest("run portal.keycloak.create_users first")
            c = create_users.claims(create_users.user_token(role, password))
            self.assertEqual(sorted(set(c["realm_access"]["roles"]) & set(create_users.ROLES)), [role])
            self.assertIn("portal-web", c["aud"])
            self.assertEqual(c["iss"], f"{create_users.KEYCLOAK}/realms/{create_users.REALM}")
            self.assertEqual(c["email"], f"{role}@portal.test")


if __name__ == "__main__":
    unittest.main()
