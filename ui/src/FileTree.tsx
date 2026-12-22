import { useEffect, useMemo, useState } from "react";
import type { GraphNode } from "./types";
import { stateOf } from "./GraphView";

interface Folder { name: string; path: string; folders: Map<string, Folder>; files: GraphNode[] }

function build(nodes: GraphNode[]): Folder {
  const root: Folder = { name: "", path: "", folders: new Map(), files: [] };
  for (const n of nodes) {
    const parts = n.id.split("/");
    let cur = root;
    for (let i = 0; i < parts.length - 1; i++) {
      const key = parts[i];
      if (!cur.folders.has(key)) cur.folders.set(key, { name: key, path: parts.slice(0, i + 1).join("/"), folders: new Map(), files: [] });
      cur = cur.folders.get(key)!;
    }
    cur.files.push(n);
  }
  return root;
}

interface Props {
  nodes: GraphNode[]; depths: Map<string, number>; visibleDepth: number; selected: string | null;
  onSelect: (id: string) => void; filter: string; revealId?: string | null;
}

export default function FileTree({ nodes, depths, visibleDepth, selected, onSelect, filter, revealId }: Props) {
  const q = filter.trim().toLowerCase();
  const shown = useMemo(() => (q ? nodes.filter((n) => n.id.toLowerCase().includes(q)) : nodes), [nodes, q]);
  const tree = useMemo(() => build(shown), [shown]);
  const [closed, setClosed] = useState<Set<string>>(new Set());

  // Find & Blast selected a file: force its ancestor folders open and scroll it into view.
  useEffect(() => {
    if (!revealId) return;
    const parts = revealId.split("/").slice(0, -1);
    const ancestors = parts.map((_, i) => parts.slice(0, i + 1).join("/"));
    setClosed((c) => {
      if (!ancestors.some((a) => c.has(a))) return c;
      const next = new Set(c);
      ancestors.forEach((a) => next.delete(a));
      return next;
    });
    const t = window.setTimeout(() => {
      document.querySelector(`[data-path="${CSS.escape(revealId)}"]`)?.scrollIntoView({ block: "center" });
    }, 0);
    return () => window.clearTimeout(t);
  }, [revealId]);

  const render = (f: Folder, depth: number): React.ReactNode[] => {
    const out: React.ReactNode[] = [];
    for (const sub of [...f.folders.values()].sort((a, b) => a.name.localeCompare(b.name))) {
      // collapse single-child chains like src/main/java/com
      let node = sub, label = sub.name;
      while (node.files.length === 0 && node.folders.size === 1) {
        node = [...node.folders.values()][0];
        label += "/" + node.name;
      }
      const isClosed = closed.has(node.path) && !q;
      out.push(
        <div key={"d" + node.path} className="tree-item tree-folder" style={{ paddingLeft: 6 + depth * 12 }}
          onClick={() => { const c = new Set(closed); c.has(node.path) ? c.delete(node.path) : c.add(node.path); setClosed(c); }}>
          <span aria-hidden>{isClosed ? "▸" : "▾"}</span><span className="ellipsis">{label}</span>
        </div>,
      );
      if (!isClosed) out.push(...render(node, depth + 1));
    }
    for (const n of [...f.files].sort((a, b) => a.label.localeCompare(b.label))) {
      const st = stateOf(depths.get(n.id), visibleDepth);
      out.push(
        <div key={n.id} data-path={n.id} className={"tree-item" + (selected === n.id ? " sel" : "")} style={{ paddingLeft: 18 + depth * 12 }}
          onClick={() => onSelect(n.id)} title={`${n.id}\nused by ${n.fan_in} file(s), ${n.blast_size} affected if it changes`}>
          <span className={`dot ${st}`} aria-label={st === "safe" ? undefined : st} />
          <span className="ellipsis grow">{n.label}</span>
          {n.error && <span title={n.error} aria-label="parse error">⚠️</span>}
          {n.test && <span className="tiny muted">test</span>}
          {n.blast_size > 0 && <span className="tiny muted" title="files affected if it changes">{n.blast_size}</span>}
        </div>,
      );
    }
    return out;
  };
  return <div className="tree" role="tree">{shown.length ? render(tree, 0) : <div className="muted small" style={{ padding: 10 }}>No file matches.</div>}</div>;
}
