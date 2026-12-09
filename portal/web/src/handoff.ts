// Hands data from one screen to the next (the app routes by hash, so screens share no state).
// The value lives in sessionStorage until the next screen takes it, once.

export type TraversalHandoff = { technique: string; value: string; at: string; network: string; scope: string; note?: string };
export type DraftHandoff = { run: string; path: string; text: string; technique: string; status: string | null };
// A crown jewel suggestion opened in the editor (openspec/specs/crown-jewel-suggestions).
export type SuggestionHandoff = { resource: string; name: string; draft: string };
type Key = "traversal" | "draft" | "suggestion";

export function handOff(key: Key, value: TraversalHandoff | DraftHandoff | SuggestionHandoff, screen: string) {
  sessionStorage.setItem(`handoff:${key}`, JSON.stringify(value));
  window.location.hash = screen;
}

export function take<T>(key: Key): T | null {
  const raw = sessionStorage.getItem(`handoff:${key}`);
  if (!raw) return null;
  sessionStorage.removeItem(`handoff:${key}`);
  try { return JSON.parse(raw) as T; } catch { return null; }
}
