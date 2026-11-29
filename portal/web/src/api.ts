// Calls to the portal API with the access token, and polling of background jobs (design P8).
import { users } from "./auth";

export class ApiError extends Error {
  constructor(public status: number, public detail: unknown) {
    super(typeof detail === "string" ? detail : (detail as { message?: string })?.message ?? `HTTP ${status}`);
  }
}

async function token(): Promise<string> {
  const user = await users.getUser();
  if (!user || user.expired) {
    await users.signinRedirect();
    throw new ApiError(401, "session expired");
  }
  return user.access_token;
}

export async function api<T = any>(path: string, options: { method?: string; body?: unknown; query?: Record<string, string | number | undefined | null> } = {}): Promise<T> {
  const url = new URL(path, window.location.origin);
  for (const [k, v] of Object.entries(options.query ?? {})) if (v !== undefined && v !== null && v !== "") url.searchParams.set(k, String(v));
  const response = await fetch(url, {
    method: options.method ?? (options.body === undefined ? "GET" : "POST"),
    headers: { Authorization: `Bearer ${await token()}`, ...(options.body === undefined ? {} : { "Content-Type": "application/json" }) },
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
  });
  const text = await response.text();
  const data = text ? JSON.parse(text) : null;
  if (!response.ok) throw new ApiError(response.status, data?.detail ?? data);
  return data as T;
}

export type Job = { id: string; action: string; target: string; state: "running" | "ok" | "error" | "interrupted"; result?: any; error?: string; refused?: boolean };

export async function waitJob(jobId: string, onUpdate?: (job: Job) => void): Promise<Job> {
  for (;;) {
    const job = await api<Job>(`/api/jobs/${jobId}`);
    onUpdate?.(job);
    if (job.state !== "running") return job;
    await new Promise((r) => setTimeout(r, 2000));
  }
}

export function errorText(error: unknown): string {
  if (error instanceof ApiError) {
    const d = error.detail as any;
    if (d && typeof d === "object" && Array.isArray(d.errors)) return `${d.message ?? "erro"}: ${d.errors.join("; ")}`;
    if (Array.isArray(d)) return d.map((x: any) => x.msg ?? JSON.stringify(x)).join("; ");
    return `${error.message} (HTTP ${error.status})`;
  }
  return String((error as Error)?.message ?? error);
}
