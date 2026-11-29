import { createContext, useContext } from "react";
import { has, type Person, type Role } from "./auth";

export const Session = createContext<Person | null>(null);

export function usePerson(): Person {
  const p = useContext(Session);
  if (!p) throw new Error("no session");
  return p;
}

export function useCan(role: Role): boolean {
  return has(useContext(Session), role);
}
