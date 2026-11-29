// OIDC login against the local Keycloak (design P2): Authorization Code with PKCE, public client portal-web.
// The token stays in memory and in sessionStorage (oidc-client-ts user store).
import { UserManager, WebStorageStateStore, type User } from "oidc-client-ts";

export const ROLES = ["reader", "tester", "approver"] as const;
export type Role = (typeof ROLES)[number];

const origin = window.location.origin;

export const users = new UserManager({
  authority: import.meta.env.VITE_OIDC_ISSUER ?? "http://127.0.0.1:8080/realms/context-graph",
  client_id: "portal-web",
  redirect_uri: `${origin}/callback`,
  post_logout_redirect_uri: `${origin}/`,
  response_type: "code",
  scope: "openid profile email",
  userStore: new WebStorageStateStore({ store: window.sessionStorage }),
  automaticSilentRenew: false,
});

export type Person = { name: string; email: string; username: string; roles: Role[]; role: Role | null };

function claims(token: string): Record<string, unknown> {
  const part = token.split(".")[1] ?? "";
  const json = atob(part.replace(/-/g, "+").replace(/_/g, "/"));
  return JSON.parse(decodeURIComponent(escape(json)));
}

export function personOf(user: User): Person {
  const c = claims(user.access_token);
  const held = (((c.realm_access as { roles?: string[] }) ?? {}).roles ?? []).filter((r): r is Role =>
    (ROLES as readonly string[]).includes(r),
  );
  const top = ROLES.filter((r) => held.includes(r)).pop() ?? null;
  return {
    name: String(c.name ?? c.preferred_username ?? ""),
    email: String(c.email ?? ""),
    username: String(c.preferred_username ?? ""),
    roles: held,
    role: top,
  };
}

// Roles are cumulative in the portal: approver includes tester, tester includes reader.
export function has(person: Person | null, role: Role): boolean {
  if (!person?.role) return false;
  return ROLES.indexOf(person.role) >= ROLES.indexOf(role);
}

let pending: Promise<User | null> | null = null;

// Memoized: React's StrictMode runs effects twice in development, and a login code can be used once.
export function currentUser(): Promise<User | null> {
  pending ??= readUser();
  return pending;
}

async function readUser(): Promise<User | null> {
  if (window.location.pathname === "/callback") {
    const user = await users.signinRedirectCallback();
    window.history.replaceState({}, "", "/" + window.location.hash);
    return user;
  }
  const user = await users.getUser();
  return user && !user.expired ? user : null;
}
