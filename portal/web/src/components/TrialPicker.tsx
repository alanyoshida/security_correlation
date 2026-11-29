// Picks one proposal under trial, whose data then becomes visible (spec graph-visualization).
import { useEffect, useState } from "react";
import { api } from "../api";

type Item = { id: string; kind: string; summary: string };

export function TrialPicker({ value, onChange, label = "Proposta em teste" }: { value: string; onChange: (v: string) => void; label?: string }) {
  const [items, setItems] = useState<Item[]>([]);
  useEffect(() => {
    api<{ proposals: Item[] }>("/api/proposals", { query: { trial: "active" } }).then((r) => setItems(r.proposals)).catch(() => setItems([]));
  }, []);
  return (
    <label>
      {label}
      <select value={value} onChange={(e) => onChange(e.target.value)} data-testid="trial-picker">
        <option value="">nenhuma (só dados definitivos)</option>
        {items.map((p) => <option key={p.id} value={p.id}>{p.id} · {p.summary}</option>)}
      </select>
    </label>
  );
}

export function Failure({ error }: { error: string | null }) {
  return error ? <div className="error" role="alert">{error}</div> : null;
}
