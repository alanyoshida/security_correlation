"""Collector of the identity provider configuration, without the stores (openspec/changes/identity-provider-config)."""
import json
import unittest

from context import idp_history

KC = "keycloak:corp"
ENTRA = "entra:tenant-1"


def item(provider, object_type, object_id, at, configuration, status="present", provider_id=None):
    return {"provider": provider, "provider_id": provider_id, "object_type": object_type, "object_id": object_id,
            "captured_at": at, "status": status, "configuration": configuration}


def kc_realm(at, policy="length(12)"):
    return item("keycloak", "provider", KC, at, {"realm": "corp", "issuer": "https://sso.exemplo.test/realms/corp",
                                                 "passwordPolicy": policy}, provider_id=KC)


def kc_user(at, name, credentials, roles=(), status="present"):
    return item("keycloak", "user", f"{KC}/users/{name}", at,
                {"username": name, "email": f"{name}@exemplo.test", "realmRoles": list(roles),
                 "credentials": credentials}, status, KC)


def entra_tenant(at, certificates=("cert-a",)):
    federation = {"issuerUri": "http://adfs.exemplo.test/adfs/services/trust", "displayName": "AD FS",
                  "signingCertificate": certificates[0],
                  "nextSigningCertificate": certificates[1] if len(certificates) > 1 else None}
    return item("entra_id", "provider", ENTRA, at, {
        "tenantId": "tenant-1", "displayName": "Entra",
        "domains": [{"id": "exemplo.test", "authenticationType": "Federated", "federation": federation}]},
        provider_id=ENTRA)


def entra_user(at, upn, groups=()):
    return item("entra_id", "user", f"{ENTRA}/users/{upn}", at,
                {"userPrincipalName": upn, "memberOf": list(groups)}, provider_id=ENTRA)


def entra_policy(at, exclude=(), state="enabled"):
    return item("entra_id", "policy", f"{ENTRA}/policies/p1", at, {
        "displayName": "Exigir MFA", "state": state, "grantControls": {"builtInControls": ["mfa"]},
        "conditions": {"users": {"includeGroups": ["admins"], "excludeUsers": list(exclude)}}}, provider_id=ENTRA)


def account(at, saml=(), source=None, assignments=(), root_mfa=True):
    return item("aws_iam", "account", "222222222201", at, {
        "samlProviders": [{"arn": f"arn:aws:iam::222222222201:saml-provider/{n}", "name": n, "issuer": i}
                          for n, i in saml],
        "identityCenter": {"identitySourceIssuer": source,
                           "assignments": [{"principal": p, "permissionSet": s} for p, s in assignments]},
        "rootMfaActive": root_mfa})


def changes_of(items, setting=None):
    return [d for d in idp_history.derive(items)["idp_config"] if setting in (None, d["change"]["setting"])]


def inventory(items, kind):
    return [d for d in idp_history.derive(items)["idp_inventory"] if d["kind"] == kind]


class Changes(unittest.TestCase):
    def test_mfa_swapped_for_another_of_the_same_type(self):
        old = [{"type": "otp", "createdDate": "2026-03-01T10:00:00Z"}]
        new = [{"type": "otp", "createdDate": "2026-11-19T21:52:00Z"}]
        found = changes_of([kc_realm("2026-01-01T00:00:00Z"),
                            kc_user("2026-01-01T00:00:00Z", "ana", old),
                            kc_user("2026-11-19T21:52:00Z", "ana", new)], "mfa")
        self.assertEqual([(d["change"]["before"], d["change"]["after"]) for d in found],
                         [("", "otp (2026-03-01T10:00:00Z)"),
                          ("otp (2026-03-01T10:00:00Z)", "otp (2026-11-19T21:52:00Z)")])
        self.assertEqual(found[1]["target"], {"identity": f"{KC}/users/ana"})

    def test_first_state_and_deletion_are_status_changes(self):
        found = changes_of([kc_user("2026-01-01T00:00:00Z", "ana", []),
                            kc_user("2026-11-01T00:00:00Z", "ana", [], status="deleted")], "status")
        self.assertEqual([(d["change"]["before"], d["change"]["after"]) for d in found],
                         [("", "present"), ("present", "deleted")])

    def test_password_policy_goes_to_the_provider(self):
        found = changes_of([kc_realm("2026-01-01T00:00:00Z"), kc_realm("2026-11-18T00:00:00Z", "length(6)")],
                           "password_policy")
        self.assertEqual(found[-1]["target"], {"provider": KC})
        self.assertEqual((found[-1]["change"]["before"], found[-1]["change"]["after"]), ("length(12)", "length(6)"))

    def test_new_certificate_in_the_federation(self):
        found = changes_of([entra_tenant("2026-01-01T00:00:00Z"),
                            entra_tenant("2026-11-19T22:30:00Z", ("cert-a", "cert-x"))], "federation")
        self.assertIn("cert-x", found[-1]["change"]["after"])
        self.assertNotIn("cert-x", found[-1]["change"]["before"])

    def test_no_secret_of_a_credential_in_the_result(self):
        secret = "SEMENTE-SECRETA"
        credentials = [{"type": "otp", "createdDate": "2026-03-01T10:00:00Z", "secretData": secret,
                        "credentialData": secret}, {"type": "password", "secretData": secret}]
        derived = idp_history.derive([kc_user("2026-01-01T00:00:00Z", "ana", credentials)])
        self.assertNotIn(secret, json.dumps(derived))


class Inventory(unittest.TestCase):
    def test_person_excluded_and_included_again(self):
        items = [entra_tenant("2026-01-01T00:00:00Z"), entra_user("2026-01-01T00:00:00Z", "bia", ["admins"]),
                 entra_policy("2026-01-01T00:00:00Z"),
                 entra_policy("2026-11-18T10:00:00Z", exclude=["bia"]),
                 entra_policy("2026-11-25T10:00:00Z")]
        periods = [(d["effect"], d["since"], d["until"]) for d in inventory(items, "coverage")]
        self.assertEqual(sorted(periods), [
            ("exclude", "2026-11-18T10:00:00Z", "2026-11-25T10:00:00Z"),
            ("include", "2026-01-01T00:00:00Z", "2026-11-18T10:00:00Z"),
            ("include", "2026-11-25T10:00:00Z", None)])

    def test_federation_added_and_removed(self):
        items = [kc_realm("2026-01-01T00:00:00Z"),
                 account("2026-01-01T00:00:00Z", source="https://sso.exemplo.test/realms/corp"),
                 account("2026-11-19T22:10:00Z", saml=[("idp-externo", "https://idp.desconhecido.test")],
                         source="https://sso.exemplo.test/realms/corp"),
                 account("2026-11-21T00:00:00Z", source="https://sso.exemplo.test/realms/corp")]
        trusts = {(d["trusted_ref"], d["since"], d["until"]) for d in inventory(items, "trust")}
        unknown = "arn:aws:iam::222222222201:saml-provider/idp-externo"
        self.assertEqual(trusts, {(KC, "2026-01-01T00:00:00Z", None),
                                  (unknown, "2026-11-19T22:10:00Z", "2026-11-21T00:00:00Z")})
        created = [d["provider"] for d in inventory(items, "provider") if d["provider"]["id"] == unknown]
        self.assertEqual([p["kind"] for p in created], ["saml"])

    def test_known_issuer_is_the_known_provider(self):
        items = [entra_tenant("2026-01-01T00:00:00Z"),
                 account("2026-01-01T00:00:00Z", saml=[("EntraID", "https://sts.windows.net/tenant-1/")])]
        self.assertEqual({d["trusted_ref"] for d in inventory(items, "trust") if "account_id" in d}, {ENTRA})
        self.assertEqual(len(inventory(items, "provider")), 2)  # Entra and the AD FS of its federated domain

    def test_keycloak_broker_is_a_trust_of_the_realm(self):
        realm = kc_realm("2026-01-01T00:00:00Z")
        realm["configuration"]["identityProviders"] = [
            {"alias": "idp-externo", "providerId": "saml", "issuer": "https://idp.desconhecido.test"}]
        [trust] = inventory([realm], "trust")
        self.assertEqual((trust["provider_ref"], trust["trusted_ref"], trust["protocol"]),
                         (KC, "saml:https://idp.desconhecido.test", "saml"))

    def test_deleted_person_keeps_the_node_and_ends_the_login(self):
        items = [kc_user("2026-01-01T00:00:00Z", "ana", []),
                 kc_user("2026-11-01T00:00:00Z", "ana", [], status="deleted")]
        person = inventory(items, "person")[0]
        self.assertEqual((person["since"], person["until"]), ("2026-01-01T00:00:00Z", "2026-11-01T00:00:00Z"))

    def test_disabled_policy_is_a_change_and_an_attribute(self):
        items = [entra_tenant("2026-01-01T00:00:00Z"), entra_policy("2026-01-01T00:00:00Z"),
                 entra_policy("2026-11-19T00:00:00Z", state="disabled")]
        self.assertEqual(inventory(items, "policy")[0]["policy"]["state"], "disabled")
        self.assertEqual(changes_of(items, "state")[-1]["change"]["after"], "disabled")

    def test_sso_assignment_and_root(self):
        person = f"{KC}/users/ana"
        items = [kc_realm("2026-01-01T00:00:00Z"), kc_user("2026-01-01T00:00:00Z", "ana", []),
                 account("2026-01-01T00:00:00Z", source="https://sso.exemplo.test/realms/corp",
                         assignments=[(person, "AdministratorAccess")], root_mfa=False)]
        sso = inventory(items, "sso")
        role = inventory(items, "role")[0]
        self.assertEqual([(d["person_ref"], d["role_ref"]) for d in sso], [(person, role["role"]["id"])])
        self.assertTrue(role["role"]["name"].startswith("AWSReservedSSO_AdministratorAccess_"))
        root = [d["person"] for d in inventory(items, "person") if d["person"]["default_account"]][0]
        self.assertEqual((root["id"], root["mfa"]), ("arn:aws:iam::222222222201:root", ""))


class Discovery(unittest.TestCase):
    def test_the_collector_sources_are_not_sources_without_adapter(self):
        from discovery.discover import raw_sources

        class Facts:
            def call(self, method, path):
                return {"raw-idp_config_items": {}, "raw-aws_config_items": {}, "raw-idp_config": {}}

        self.assertEqual(raw_sources(Facts()), ["idp_config"])


if __name__ == "__main__":
    unittest.main()
