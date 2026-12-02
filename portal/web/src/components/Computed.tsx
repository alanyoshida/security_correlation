// When a background computation ran and whether it is up to date (openspec/changes/archive/2026-12-01-background-computations).
import { useState } from "react";
import { api, errorText, waitJob } from "../api";
import { useCan } from "../session";

export type ComputedStatus = {
  name: string; pending: boolean; finished?: string | null; seconds?: number | null;
  change?: string | null; change_at?: string | null; change_kind?: string | null; ontology_version?: string | null;
  stale: boolean; running?: string | null; error?: string | null; error_at?: string | null;
  other_ontology?: boolean; latest_change?: { id: string; kind: string; at: string; detail?: string } | null;
};

const KIND: Record<string, string> = {
  load: "carga completa", source: "carga de uma fonte", crown_jewels: "potes de ouro", trial: "proposta em teste",
  discard_trial: "teste descartado", approve: "aprovação",
};

/** "2026-12-01T23:21:38.435672Z" -> "2026-12-01 23:21:38 UTC". */
export function when(at?: string | null) {
  return at ? `${at.slice(0, 10)} ${at.slice(11, 19)} UTC` : "?";
}

export function changeText(kind?: string | null, at?: string | null) {
  if (!kind) return "dados carregados antes das marcas de mudança";
  return `${KIND[kind] ?? kind} de ${when(at)}`;
}

/** The line under a computed result: when, over which data change, stale or running, and the recompute button. */
export function ComputedNote({ status, onDone }: { status: ComputedStatus; onDone: () => void }) {
  const canTest = useCan("tester");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function recompute() {
    setBusy(true); setError(null);
    try {
      const r = await api<{ job_id: string }>(`/api/computations/${status.name}`, { body: {} });
      const job = await waitJob(r.job_id);
      if (job.state !== "ok") setError(job.error ?? job.state);
      onDone();
    } catch (e) { setError(errorText(e)); }
    finally { setBusy(false); }
  }

  return (
    <p className="small muted" data-testid={`computed-${status.name}`}>
      {status.pending
        ? <>Calculando pela primeira vez…</>
        : <>Calculado em {when(status.finished)} ({status.seconds} s) sobre a {changeText(status.change_kind, status.change_at)}, ontologia {status.ontology_version}.</>}
      {status.stale && !status.pending && <> <span className="badge warn">desatualizado</span></>}
      {status.running && !status.pending && <> recalculando…</>}
      {status.other_ontology && <> Os dados atuais foram carregados com outra pasta de ontologia: o portal não recalcula sozinho.</>}
      {status.error && <span className="error"> Último erro ({when(status.error_at)}): {status.error}</span>}
      {canTest && <> <button type="button" disabled={busy || !!status.running} onClick={() => void recompute()}
        data-testid={`recompute-${status.name}`}>{busy ? "Recalculando…" : "Recalcular"}</button></>}
      {error && <span className="error"> {error}</span>}
    </p>
  );
}
