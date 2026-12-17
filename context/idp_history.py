"""Derives sources from the captured configuration of the identity providers (openspec/changes/identity-provider-config).

No provider keeps its whole state at each change, as AWS Config does for resources. An exporter captures the
state of each object in a common envelope (source idp_config_items, D1):

  {"provider": "keycloak" | "google_workspace" | "entra_id" | "aws_iam",
   "provider_id": "keycloak:corp",           # the provider the object belongs to (none for aws_iam)
   "object_type": "provider" | "user" | "policy" | "account",
   "object_id": "keycloak:corp/users/ana.exemplo",
   "captured_at": "2026-11-19T21:52:00Z", "status": "present" | "deleted",
   "configuration": {...}}                   # the provider's own representation

This collector compares each state with the previous one of the same object and writes two derived sources:

  idp_config     one document per changed setting, with the value before and after (ConfigChange facts);
  idp_inventory  providers, people, policies and SSO roles, then the links between them with their periods:
                 who logs in where, who trusts whom, which policy covers or excludes whom, who assumes which
                 role. The nodes come before the links, so the links resolve to them in the same load.

Secrets never enter: of each MFA method only the type and the creation date are read.

The synthetic generator calls derive(). For data from outside, after a new capture:

  python -m context.idp_history
"""
import argparse
import json
import sys

from context.history import rederive_sources, text

RAW_SOURCE = "idp_config_items"  # in context.load.COLLECTOR_ONLY_SOURCES
DERIVED = ("idp_config", "idp_inventory")
DELETED = "deleted"

# The MFA methods of each provider, by the type it gives them; anything else (a password) is not MFA.
KEYCLOAK_MFA = {"otp": "otp", "webauthn": "webauthn", "webauthn-passwordless": "passkey"}
ENTRA_MFA = {
    "#microsoft.graph.microsoftAuthenticatorAuthenticationMethod": "authenticator",
    "#microsoft.graph.fido2AuthenticationMethod": "fido2",
    "#microsoft.graph.phoneAuthenticationMethod": "sms",
    "#microsoft.graph.softwareOathAuthenticationMethod": "otp",
    "#microsoft.graph.windowsHelloForBusinessAuthenticationMethod": "windows_hello",
}
ENTRA_STATE = {"enabled": "enabled", "enabledForReportingButNotEnforced": "report_only", "disabled": "disabled"}
ADMIN_ROLES = {"admin", "realm-admin", "Global Administrator", "Privileged Role Administrator"}


def when(item):
    return item["captured_at"]


def alive(item):
    return item.get("status") != DELETED


def joined(values):
    return ",".join(sorted(values))


def sso_role(account, permission_set):
    """The role IAM Identity Center creates in an account for a permission set (the ID Cartography gives it)."""
    import hashlib

    suffix = hashlib.sha256(f"{account}:{permission_set}".encode()).hexdigest()[:16]
    name = f"AWSReservedSSO_{permission_set}_{suffix}"
    return f"arn:aws:iam::{account}:role/aws-reserved/sso.amazonaws.com/{name}", name


# --- What each kind of object says, in the project's terms -------------------------------------------------
# view(item) -> the attributes of the object and its links; settings(view) -> {setting: text}, what becomes a
# ConfigChange when it changes.

def keycloak_provider(item):
    c = item["configuration"]
    # The external providers the realm accepts logins from (identity brokering).
    trusts = [(f"saml:{p['issuer']}" if p.get("issuer") else f"{item['object_id']}/brokers/{p['alias']}",
               p["alias"], p["providerId"], p["providerId"]) for p in c.get("identityProviders") or []]
    return {"name": c.get("displayName") or c["realm"], "kind": "keycloak", "issuer": c.get("issuer"),
            "password_policy": c.get("passwordPolicy") or "", "mfa_required": bool(c.get("otpRequiredForAll")),
            "trusts": trusts, "federation": text(sorted(t[0] for t in trusts))}


def keycloak_user(item):
    c = item["configuration"]
    methods = [(KEYCLOAK_MFA[m["type"]], m.get("createdDate") or "") for m in c.get("credentials") or []
               if m.get("type") in KEYCLOAK_MFA]
    return {"name": c["username"], "email": c.get("email"), "methods": methods,
            "admin": bool(ADMIN_ROLES & set(c.get("realmRoles") or [])),
            "groups": set(c.get("realmRoles") or []) | set(c.get("groups") or []), "enabled": c.get("enabled", True),
            "roles": []}


def keycloak_policy(item):
    """A browser flow step that asks for OTP: required for everyone, or only for some realm roles."""
    c = item["configuration"]
    state = {"REQUIRED": "enabled", "CONDITIONAL": "enabled", "DISABLED": "disabled"}.get(c.get("requirement"))
    roles = c.get("conditionRoles") or []
    return {"name": c["alias"], "state": state or "disabled", "requires_mfa": True,
            "conditions": text({"roles": roles} if roles else {}),
            "include_all": not roles, "include_groups": set(roles), "include_users": set(),
            "exclude_users": {f"{item['provider_id']}/users/{u}" for u in c.get("excludedUsers") or []},
            "exclude_groups": set()}


def workspace_provider(item):
    c = item["configuration"]
    org = c.get("gcpOrganization")
    return {"name": c.get("displayName") or c.get("domain"), "kind": "google_workspace", "issuer": None,
            "password_policy": text(c.get("passwordPolicy")),
            "mfa_required": bool((c.get("twoStepVerification") or {}).get("enforced")),
            "trusts": [], "federation": "", "trusted_by_accounts": [(org, "oidc")] if org else []}


def workspace_user(item):
    c = item["configuration"]
    return {"name": c["primaryEmail"].split("@")[0], "email": c["primaryEmail"],
            "methods": [("2sv", c.get("enrolledIn2SvAt") or "")] if c.get("isEnrolledIn2Sv") else [],
            "admin": bool(c.get("isAdmin")), "groups": set(c.get("groups") or []),
            "enabled": not c.get("suspended"), "roles": []}


def workspace_policy(item):
    """A context-aware access level bound to people or groups."""
    c = item["configuration"]
    return {"name": c.get("title") or c["name"], "state": "enabled" if c.get("enforced", True) else "report_only",
            "requires_mfa": bool(c.get("require2sv")), "conditions": text(c.get("basic")),
            "include_all": False, "include_groups": set(c.get("groups") or []),
            "include_users": {f"{item['provider_id']}/users/{u}" for u in c.get("users") or []},
            "exclude_users": set(), "exclude_groups": set()}


def entra_provider(item):
    """The tenant. A domain federated with another provider (an AD FS on premises) is a trust of the tenant."""
    c = item["configuration"]
    trusts, federation = [], {}
    for d in c.get("domains") or []:
        f = d.get("federation")
        if d.get("authenticationType") == "Federated" and f:
            trusts.append((f"saml:{f['issuerUri']}", f.get("displayName") or f["issuerUri"], "saml", "saml"))
            federation[d["id"]] = {"issuer": f["issuerUri"],
                                   "certificates": sorted(x for x in (f.get("signingCertificate"),
                                                                      f.get("nextSigningCertificate")) if x)}
    return {"name": c.get("displayName") or c["tenantId"], "kind": "entra_id",
            "issuer": f"https://sts.windows.net/{c['tenantId']}/", "password_policy": text(c.get("passwordPolicy")),
            "mfa_required": bool(c.get("securityDefaultsEnabled")), "trusts": trusts, "federation": text(federation)}


def entra_user(item):
    c = item["configuration"]
    methods = [(ENTRA_MFA[m["@odata.type"]], m.get("createdDateTime") or "")
               for m in c.get("authenticationMethods") or [] if m.get("@odata.type") in ENTRA_MFA]
    roles = [(r["roleArn"].split(":")[4], r["roleArn"], r["roleArn"].rsplit("/", 1)[-1])
             for r in c.get("appRoleAssignments") or [] if r.get("roleArn")]
    return {"name": c["userPrincipalName"].split("@")[0], "email": c.get("mail") or c["userPrincipalName"],
            "methods": methods, "admin": bool(ADMIN_ROLES & set(c.get("directoryRoles") or [])),
            "groups": set(c.get("memberOf") or []), "enabled": c.get("accountEnabled", True), "roles": roles}


def entra_policy(item):
    """A conditional access policy (Microsoft Graph conditionalAccessPolicy)."""
    c = item["configuration"]
    users = (c.get("conditions") or {}).get("users") or {}
    tenant = item["provider_id"]
    person = lambda upn: f"{tenant}/users/{upn}"
    include = set(users.get("includeUsers") or [])
    return {"name": c["displayName"], "state": ENTRA_STATE.get(c.get("state"), "disabled"),
            "requires_mfa": "mfa" in ((c.get("grantControls") or {}).get("builtInControls") or []),
            "conditions": text({k: v for k, v in (c.get("conditions") or {}).items() if k != "users"}),
            "include_all": "All" in include, "include_groups": set(users.get("includeGroups") or []),
            "include_users": {person(u) for u in include - {"All"}},
            "exclude_users": {person(u) for u in users.get("excludeUsers") or []},
            "exclude_groups": set(users.get("excludeGroups") or [])}


def aws_account(item):
    """An AWS account: its SAML and OIDC providers, the identity source of IAM Identity Center, the permission
    sets given to people, the root user and the password policy (from IAM and the credential report)."""
    c = item["configuration"]
    account = item["object_id"]
    center = c.get("identityCenter") or {}
    return {"name": c.get("accountName") or account, "saml_providers": [(p["arn"], p.get("name") or p["arn"].rsplit("/", 1)[-1],
                                                 p.get("issuer"), p.get("protocol") or "saml")
                                                for p in c.get("samlProviders") or []],
            "identity_source": center.get("identitySourceIssuer"),
            "assignments": [(a["principal"], *sso_role(account, a["permissionSet"]))
                            for a in center.get("assignments") or []],
            "root_mfa": bool(c.get("rootMfaActive")), "password_policy": text(c.get("passwordPolicy"))}


VIEWS = {
    ("keycloak", "provider"): keycloak_provider, ("keycloak", "user"): keycloak_user,
    ("keycloak", "policy"): keycloak_policy,
    ("google_workspace", "provider"): workspace_provider, ("google_workspace", "user"): workspace_user,
    ("google_workspace", "policy"): workspace_policy,
    ("entra_id", "provider"): entra_provider, ("entra_id", "user"): entra_user, ("entra_id", "policy"): entra_policy,
    ("aws_iam", "account"): aws_account,
}


def mfa_detail(view):
    """The MFA methods with their creation, so that a method swapped for another of the same type shows."""
    return ", ".join(f"{t} ({at})" if at else t for t, at in sorted(view["methods"], key=lambda m: (m[1], m[0])))


def settings(item, view):
    kind = item["object_type"]
    if kind == "provider":
        return {"password_policy": view["password_policy"], "mfa_required": text(str(view["mfa_required"]).lower()),
                "federation": view["federation"]}
    if kind == "user":
        return {"mfa": mfa_detail(view), "admin": str(view["admin"]).lower(), "groups": joined(view["groups"]),
                "enabled": str(view["enabled"]).lower(), "aws_roles": joined(r[1] for r in view["roles"])}
    if kind == "policy":
        return {"state": view["state"], "requires_mfa": str(view["requires_mfa"]).lower(),
                "conditions": view["conditions"],
                "include": joined((["All"] if view["include_all"] else []) + sorted(view["include_groups"])
                                  + sorted(view["include_users"])),
                "exclude": joined(sorted(view["exclude_groups"]) + sorted(view["exclude_users"]))}
    return {"saml_providers": joined(f"{name} ({issuer or arn})" for arn, name, issuer, _ in view["saml_providers"]),
            "identity_source": view["identity_source"] or "", "root_mfa": str(view["root_mfa"]).lower(),
            "password_policy": view["password_policy"],
            "sso_assignments": joined(f"{principal} -> {name}" for principal, _, name in view["assignments"])}


def view_of(item):
    return VIEWS[(item["provider"], item["object_type"])](item)


def by_object(items):
    """{object ID: [items in time order]}."""
    out = {}
    for item in sorted(items, key=lambda i: (when(i), i["object_id"])):
        out.setdefault(item["object_id"], []).append(item)
    return out


def synthetic(item):
    return {"synthetic": True} if item.get("synthetic") else {}


TARGET_FIELD = {"user": "identity", "account": "account", "provider": "provider", "policy": "policy"}


def changes(items):
    """idp_config: one document per setting that changed from the previous state of the same object."""
    docs = []
    for object_id, items_ in by_object(items).items():
        previous = None
        for item in items_:
            if not alive(item):
                found = [("status", "present" if previous else "", DELETED)]
            else:
                now = settings(item, view_of(item))
                before = settings(previous, view_of(previous)) if previous and alive(previous) else {}
                found = [] if previous else [("status", "", "present")]
                found += [(s, before.get(s, ""), v) for s, v in now.items() if before.get(s, "") != v]
            last_alive = item if alive(item) else previous
            name = view_of(last_alive)["name"] if last_alive else object_id
            aws = item["provider"] == "aws_iam"
            for setting, before, after in found:
                docs.append({
                    "change_id": f"{object_id}@{when(item)}#{setting}", "@timestamp": when(item),
                    **({"cloud": {"provider": "aws", "account": {"id": object_id}}} if aws else {}),
                    "idp": {"provider": item["provider"], "id": item.get("provider_id")},
                    "object": {"type": item["object_type"], "id": object_id, "name": name},
                    "target": {TARGET_FIELD[item["object_type"]]: object_id},
                    "config": {"status": item.get("status", "present")},
                    "change": {"setting": setting, "before": before, "after": after}, **synthetic(item)})
            previous = item
    return docs


def periods(events):
    """[(key, since, until)] from [(instant, {key: doc})], each set being what held from that instant on."""
    out, active = [], {}
    for at, now in sorted(events, key=lambda e: e[0]):
        for key in [k for k in active if k not in now]:
            since, doc = active.pop(key)
            out.append((key, doc, since, at))
        for key, doc in now.items():
            active.setdefault(key, (at, doc))
    out += [(key, doc, since, None) for key, (since, doc) in active.items()]
    return sorted(out, key=lambda p: (str(p[0]), p[2]))


def state_at(items_, at):
    """The view of the object at the instant (its last state up to it), or None if absent or deleted."""
    last = [i for i in items_ if when(i) <= at]
    return view_of(last[-1]) if last and alive(last[-1]) else None


def inventory(items):
    """idp_inventory: the nodes (providers, people, policies, SSO roles) and then the links with their periods."""
    history = by_object(items)
    kind = lambda t: {o: i for o, i in history.items() if i[0]["object_type"] == t}
    providers, users, policies, accounts = kind("provider"), kind("user"), kind("policy"), kind("account")
    instants = sorted({when(i) for items_ in history.values() for i in items_})
    nodes, links = [], []

    # Providers: the captured ones, and those only known by a trust (an AD FS, an unknown SAML provider).
    issuers = {}
    for object_id, items_ in providers.items():
        v = view_of([i for i in items_ if alive(i)][-1])
        issuers[v["issuer"]] = object_id
        nodes.append({"kind": "provider", "provider": {"id": object_id, "name": v["name"], "kind": v["kind"],
                                                       "password_policy": v["password_policy"],
                                                       "mfa_required": v["mfa_required"]}, **synthetic(items_[0])})
    trust_events = []
    for at in instants:
        now = {}
        for object_id, items_ in providers.items():
            v = state_at(items_, at)
            for trusted, name, kind_, protocol in (v or {}).get("trusts", []):
                now[("provider", object_id, trusted, protocol)] = (name, kind_)
            for org, protocol in (v or {}).get("trusted_by_accounts", []):
                now[("account", org, object_id, protocol)] = None
        for account, items_ in accounts.items():
            v = state_at(items_, at)
            if not v:
                continue
            if v["identity_source"] in issuers:
                now[("account", account, issuers[v["identity_source"]], "saml")] = None
            for arn, name, issuer, protocol in v["saml_providers"]:
                trusted = issuers.get(issuer)
                now[("account", account, trusted or arn, protocol)] = None if trusted else (name, protocol)
        trust_events.append((at, now))
    known = set(providers)
    for (from_kind, source, trusted, protocol), created, since, until in periods(trust_events):
        if created and trusted not in known:
            known.add(trusted)
            nodes.append({"kind": "provider", "provider": {"id": trusted, "name": created[0], "kind": created[1]},
                          **synthetic(items[0])})
        links.append({"kind": "trust", **({"account_id": source} if from_kind == "account" else
                                           {"provider_ref": source}),
                      "trusted_ref": trusted, "protocol": protocol, "since": since, "until": until,
                      **synthetic(items[0])})

    # People of the providers, and the root of each account.
    for object_id, items_ in users.items():
        v = view_of([i for i in items_ if alive(i)][-1])
        last = items_[-1]
        nodes.append({"kind": "person", "person": {
            "id": object_id, "name": v["name"], "email": v["email"], "mfa": joined(t for t, _ in v["methods"]),
            "admin": v["admin"], "default_account": False}, "provider_ref": items_[0]["provider_id"],
            "since": when(items_[0]), "until": None if alive(last) else when(last), **synthetic(items_[0])})
    for account, items_ in accounts.items():
        v = view_of([i for i in items_ if alive(i)][-1])
        nodes.append({"kind": "person", "person": {
            "id": f"arn:aws:iam::{account}:root", "name": f"root ({v['name']})", "mfa": "mfa" if v["root_mfa"] else "",
            "admin": True, "default_account": True, "cloud_provider": "aws"}, "account_id": account,
            "since": when(items_[0]), **synthetic(items_[0])})

    # Policies of the providers.
    for object_id, items_ in policies.items():
        v = view_of([i for i in items_ if alive(i)][-1])
        last = items_[-1]
        nodes.append({"kind": "policy", "policy": {"id": object_id, "name": v["name"], "state": v["state"],
                                                   "requires_mfa": v["requires_mfa"], "conditions": v["conditions"]},
                      "provider_ref": items_[0]["provider_id"], "since": when(items_[0]),
                      "until": None if alive(last) else when(last), **synthetic(items_[0])})

    # Who each policy covers or excludes, and who assumes which SSO role, at each instant.
    coverage_events, sso_events = [], []
    for at in instants:
        people = {o: v for o, i in users.items() if (v := state_at(i, at))}
        covered = {}
        for policy, items_ in policies.items():
            p = state_at(items_, at)
            if not p:
                continue
            owner = items_[0]["provider_id"]
            for person, v in people.items():
                if users[person][0]["provider_id"] != owner:
                    continue
                excluded = person in p["exclude_users"] or v["groups"] & p["exclude_groups"]
                included = p["include_all"] or person in p["include_users"] or v["groups"] & p["include_groups"]
                if excluded:
                    covered[(policy, person, "exclude")] = None
                elif included:
                    covered[(policy, person, "include")] = None
        coverage_events.append((at, covered))
        assumed = {}
        for person, v in people.items():
            for account, arn, name in v["roles"]:
                assumed[(person, arn)] = (account, name)
        for account, items_ in accounts.items():
            a = state_at(items_, at)
            for principal, arn, name in (a or {}).get("assignments", []):
                if principal in people:
                    assumed[(principal, arn)] = (account, name)
        sso_events.append((at, assumed))
    for (policy, person, effect), _, since, until in periods(coverage_events):
        links.append({"kind": "coverage", "policy_ref": policy, "person_ref": person, "effect": effect,
                      "since": since, "until": until, **synthetic(items[0])})
    roles = {}
    for (person, arn), (account, name), since, until in periods(sso_events):
        roles.setdefault(arn, {"kind": "role", "role": {"id": arn, "name": name, "cloud_provider": "aws"},
                               "account_id": account, "since": since, **synthetic(items[0])})
        links.append({"kind": "sso", "person_ref": person, "role_ref": arn, "since": since, "until": until,
                      **synthetic(items[0])})
    nodes += sorted(roles.values(), key=lambda d: d["role"]["id"])
    return nodes + links


def derive(items, _graph=None):
    """{derived source: documents} from the captured states."""
    return {"idp_config": changes(items), "idp_inventory": inventory(items)}


def rederive(graph, facts):
    """Derives the sources again from the raw index of the captured states and reprocesses each one."""
    return rederive_sources(graph, facts, RAW_SOURCE, derive)


def main():
    from context.stores import Facts, Graph

    argparse.ArgumentParser(description=__doc__.splitlines()[0]).parse_args()
    print(json.dumps(rederive(Graph(), Facts()), indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
