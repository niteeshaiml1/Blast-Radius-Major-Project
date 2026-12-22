import { useEffect, useMemo, useState } from "react";
import { api } from "./api";
import type { SearchItem } from "./types";
import { Modal } from "./ui";

interface Props { projectId: string; onClose: () => void; onPick: (item: SearchItem) => void }

export default function FindAndBlast({ projectId, onClose, onPick }: Props) {
  const [items, setItems] = useState<SearchItem[]>([]);
  const [q, setQ] = useState("");
  const [cursor, setCursor] = useState(0);

  useEffect(() => { api.searchIndex(projectId).then(setItems).catch(() => {}); }, [projectId]);
  useEffect(() => setCursor(0), [q]);

  const results = useMemo(() => {
    const query = q.trim().toLowerCase();
    if (!query) return items.slice(0, 50);
    const scored: { it: SearchItem; score: number }[] = [];
    for (const it of items) {
      const hay = (it.qualname || it.label).toLowerCase();
      const idx = hay.indexOf(query);
      if (idx === -1) continue;
      scored.push({ it, score: (idx === 0 ? 0 : 1) * 1000 + hay.length });
    }
    scored.sort((a, b) => a.score - b.score);
    return scored.slice(0, 50).map((s) => s.it);
  }, [items, q]);

  const choose = (it: SearchItem) => { onPick(it); onClose(); };

  return (
    <Modal title="Find & Blast" onClose={onClose}>
      <input
        className="input" autoFocus placeholder="Search files, functions, classes..." value={q}
        onChange={(e) => setQ(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown") { e.preventDefault(); setCursor((c) => Math.min(c + 1, results.length - 1)); }
          else if (e.key === "ArrowUp") { e.preventDefault(); setCursor((c) => Math.max(c - 1, 0)); }
          else if (e.key === "Enter" && results[cursor]) choose(results[cursor]);
        }}
      />
      <ul className="list" style={{ maxHeight: 360, overflow: "auto" }}>
        {results.map((it, i) => (
          <li key={it.id} className={"row click" + (i === cursor ? " sel" : "")} onMouseEnter={() => setCursor(i)} onClick={() => choose(it)}>
            <span className="tiny muted" style={{ width: 56, flex: "none" }}>{it.kind}</span>
            <span className="ellipsis grow">{it.qualname || it.label}</span>
            <span className="tiny muted ellipsis" style={{ maxWidth: 220, flex: "none" }}>{it.file}</span>
          </li>
        ))}
        {!results.length && <li className="muted small" style={{ padding: 10 }}>No match.</li>}
      </ul>
    </Modal>
  );
}
