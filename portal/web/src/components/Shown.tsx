// How much of a result is on screen: "mostrando 8 de 1.400 achados", with a warning when it is cut,
// so that a cut list never reads as the whole (openspec/changes/bounded-lists).
const fmt = (n: number) => n.toLocaleString("pt-BR");

export function Shown({ shown, total, atLeast, noun = "", hint }: {
  shown: number; total?: number | null; atLeast?: number | null; noun?: string; hint?: string;
}) {
  const known = total ?? null;
  const cut = known !== null ? known > shown : atLeast !== undefined && atLeast !== null && atLeast > shown;
  const word = noun ? ` ${noun}` : "";
  if (!cut) return <span className="small muted" data-testid="shown">{fmt(known ?? shown)}{word}</span>;
  const of = known !== null ? fmt(known) : `mais de ${fmt((atLeast ?? shown + 1) - 1)}`;
  return (
    <span className="badge warn" data-testid="shown" title="O resultado foi cortado: não está tudo aqui.">
      mostrando {fmt(shown)} de {of}{word}{hint ? ` · ${hint}` : ""}
    </span>
  );
}
