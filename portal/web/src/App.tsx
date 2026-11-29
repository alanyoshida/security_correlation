import { useEffect, useState } from "react";

type Health = { status: string } | { error: string };

// Skeleton screen: shows whether the API answers through the Vite proxy.
// Login and the portal screens come in tasks 7.x.
export function App() {
  const [health, setHealth] = useState<Health | null>(null);

  useEffect(() => {
    fetch("/api/health")
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`))))
      .then(setHealth)
      .catch((e: Error) => setHealth({ error: e.message }));
  }, []);

  return (
    <main style={{ fontFamily: "system-ui, sans-serif", padding: "2rem" }}>
      <h1>Portal da ontologia</h1>
      <p data-testid="health">
        API: {health === null ? "consultando…" : "status" in health ? health.status : `erro (${health.error})`}
      </p>
    </main>
  );
}
