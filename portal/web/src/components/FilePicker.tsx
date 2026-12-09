// File picker of the Editor: a dropdown with search, the files grouped by kind (ontology, ATT&CK patterns,
// own patterns, adapters). The name of a pattern comes from its `name:` line, so the search finds it by
// technique ID, by name or by path.
import { useEffect, useMemo, useRef, useState } from "react";

export type PickerFile = { path: string; text: string; editable: boolean };

type Group = { key: string; label: string; test: (path: string) => boolean };

const GROUPS: Group[] = [
  { key: "ontology", label: "Ontologia", test: (p) => !p.includes("/") },
  { key: "attack", label: "Padrões MITRE ATT&CK", test: (p) => /^patterns\/T\d{4}(\.\d{3})?\.yaml$/.test(p) },
  { key: "own", label: "Padrões próprios", test: (p) => p.startsWith("patterns/") },
  { key: "adapters", label: "Adaptadores", test: (p) => p.startsWith("adapters/") },
  { key: "other", label: "Outros", test: () => true },
];

export function groupOf(path: string): Group {
  return GROUPS.find((g) => g.test(path))!;
}

function title(f: PickerFile): string {
  return f.text.match(/^name:\s*(.+)$/m)?.[1].trim().replace(/^["']|["']$/g, "") ?? "";
}

function base(path: string): string {
  return path.split("/").pop()!.replace(/\.yaml$/, "");
}

const fold = (s: string) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

export function FilePicker({ files, current, changed, onPick }: {
  files: PickerFile[]; current: string; changed: Set<string>; onPick: (path: string) => void;
}) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const box = useRef<HTMLDivElement>(null);
  const search = useRef<HTMLInputElement>(null);

  const items = useMemo(() => files.map((f) => ({ ...f, name: title(f), group: groupOf(f.path) })), [files]);
  const shown = useMemo(() => {
    const words = fold(query).split(/\s+/).filter(Boolean);
    const hits = items.filter((f) => words.every((w) => fold(`${f.path} ${f.name} ${f.group.label}`).includes(w)));
    // Group order first, then by file name.
    return hits.sort((a, b) => GROUPS.indexOf(a.group) - GROUPS.indexOf(b.group) || a.path.localeCompare(b.path));
  }, [items, query]);

  useEffect(() => {
    if (!open) return;
    setActive(Math.max(0, shown.findIndex((f) => f.path === current)));
    search.current?.focus();
    const outside = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("mousedown", outside);
    return () => document.removeEventListener("mousedown", outside);
  }, [open]);

  useEffect(() => { setActive(0); }, [query]);
  useEffect(() => {
    box.current?.querySelector(`[data-index="${active}"]`)?.scrollIntoView({ block: "nearest" });
  }, [active, open]);

  function pick(path: string) {
    onPick(path);
    setOpen(false);
    setQuery("");
  }

  function key(e: React.KeyboardEvent) {
    if (e.key === "ArrowDown") { e.preventDefault(); setActive((i) => Math.min(i + 1, shown.length - 1)); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setActive((i) => Math.max(i - 1, 0)); }
    else if (e.key === "Enter" && shown[active]) { e.preventDefault(); pick(shown[active].path); }
    else if (e.key === "Escape") { setOpen(false); }
  }

  const file = items.find((f) => f.path === current);
  const counts = new Map<string, number>();
  items.forEach((f) => counts.set(f.group.key, (counts.get(f.group.key) ?? 0) + 1));

  return (
    <div className="picker" ref={box}>
      <button className="picker-button" onClick={() => setOpen(!open)} data-testid="file-picker" aria-haspopup="listbox" aria-expanded={open}>
        <span className="picker-group">{file?.group.label}</span>
        <span className="picker-path">{current}{file && !file.editable ? " 🔒" : ""}{changed.has(current) ? " ●" : ""}</span>
        {file?.name && <span className="muted">{file.name}</span>}
        <span className="picker-caret">▾</span>
      </button>
      {open && (
        <div className="picker-menu" role="dialog">
          <input ref={search} value={query} onChange={(e) => setQuery(e.target.value)} onKeyDown={key}
            placeholder="Buscar por técnica, nome ou arquivo…" data-testid="file-search" aria-controls="picker-list" />
          <div className="picker-list" id="picker-list" role="listbox">
            {shown.length === 0 && <div className="muted picker-empty">Nenhum arquivo com “{query}”.</div>}
            {shown.map((f, i) => (
              <div key={f.path}>
                {(i === 0 || shown[i - 1].group !== f.group) && (
                  <div className="picker-heading">{f.group.label} <span className="muted">{query ? `${shown.filter((s) => s.group === f.group).length} de ` : ""}{counts.get(f.group.key)}</span></div>)}
                <div role="option" aria-selected={f.path === current} data-index={i} data-path={f.path}
                  className={`picker-item${i === active ? " active" : ""}${f.path === current ? " current" : ""}`}
                  onMouseEnter={() => setActive(i)} onMouseDown={(e) => { e.preventDefault(); pick(f.path); }}>
                  <span className="picker-id">{f.group.key === "ontology" ? f.path : base(f.path)}</span>
                  <span className="muted">{f.name}</span>
                  <span className="picker-flags">{changed.has(f.path) ? "●" : ""}{f.editable ? "" : "🔒"}</span>
                </div>
              </div>
            ))}
          </div>
          <div className="picker-foot muted">{shown.length} de {items.length} arquivos · ↑↓ para escolher, Enter para abrir, Esc para fechar</div>
        </div>
      )}
    </div>
  );
}
