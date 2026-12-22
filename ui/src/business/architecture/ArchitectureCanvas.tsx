import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { Impact } from "../../types";
import type { VGraph, VNode } from "./graphTypes";

interface Props {
  graph: VGraph;
  selected: string | null;
  hovered: string | null;
  onHover: (id: string | null) => void;
  onOpen: (n: VNode) => void;
  cmd: { type: "in" | "out" | "fit" | "reset"; n: number } | null;
  impact: Impact | null;
  showPossible: boolean;
  activeId: string | null;
}

function trunc(s: string, n: number) { return s.length > n ? s.slice(0, n - 1) + "…" : s; }

function edgePath(a: VNode, b: VNode) {
  const x1 = a.x + a.w, y1 = a.y + a.h / 2;
  const x2 = b.x, y2 = b.y + b.h / 2;
  if (x2 >= x1 + 10) {
    const dx = Math.max(50, (x2 - x1) / 2);
    return `M ${x1} ${y1} C ${x1 + dx} ${y1}, ${x2 - dx} ${y2}, ${x2} ${y2}`;
  }
  // backwards / same column: route around below
  const mid = Math.max(x1, x2 + b.w) + 56;
  return `M ${x1} ${y1} C ${mid} ${y1}, ${mid} ${y2}, ${x2 + b.w} ${y2}`;
}

export default function ArchitectureCanvas({ graph, hovered, onHover, onOpen, cmd, impact, showPossible, activeId }: Props) {
  const [view, setView] = useState({ k: 1, tx: 0, ty: 0 });
  const drag = useRef<{ x: number; y: number; tx: number; ty: number } | null>(null);
  const svgRef = useRef<SVGSVGElement>(null);

  // the drawing area is exactly the content plus padding, so nothing floats in empty space
  const box = useMemo(() => {
    if (!graph.nodes.length) return { w: 1000, h: 560 };
    const minX = Math.min(...graph.nodes.map((n) => n.x)) - 40;
    const minY = Math.min(...graph.nodes.map((n) => n.y)) - 34;
    const maxX = Math.max(...graph.nodes.map((n) => n.x + n.w)) + 40;
    const maxY = Math.max(...graph.nodes.map((n) => n.y + n.h)) + 34;
    return { w: Math.max(880, maxX - minX), h: Math.max(440, maxY - minY), minX, minY };
  }, [graph]);

  const impactOf = useMemo(() => {
    const m = new Map<string, "changed" | "direct" | "indirect" | "possible">();
    if (!impact) return m;
    for (const f of impact.changed) m.set(f, "changed");
    for (const f of impact.direct) m.set(f, "direct");
    for (const f of impact.indirect) m.set(f, "indirect");
    for (const f of impact.possible) m.set(f, "possible");
    return m;
  }, [impact]);

  const fit = useCallback(() => {
    setView({ k: 1, tx: 0, ty: 0 });
  }, []);

  useEffect(() => { fit(); }, [graph, fit]);

  useEffect(() => {
    if (!cmd) return;
    if (cmd.type === "fit" || cmd.type === "reset") fit();
    else setView((v) => {
      const k = Math.max(0.4, Math.min(2.4, v.k * (cmd.type === "in" ? 1.18 : 1 / 1.18)));
      return { ...v, k };
    });
  }, [cmd, fit]);

  const zoomAt = (factor: number) => {
    setView((v) => {
      const k = Math.max(0.4, Math.min(2.4, v.k * factor));
      return { ...v, k };
    });
  };

  const nodeById = useMemo(() => new Map(graph.nodes.map((n) => [n.id, n])), [graph]);
  const neighbours = useMemo(() => {
    const s = new Set<string>();
    if (!activeId) return s;
    for (const e of graph.edges) {
      if (e.source === activeId) s.add(e.target);
      if (e.target === activeId) s.add(e.source);
    }
    return s;
  }, [graph, activeId]);

  const edges = graph.edges.filter((e) => showPossible || e.confirmed > 0);
  const maxWeight = Math.max(1, ...edges.map((e) => e.weight));

  return (
    <svg ref={svgRef} className="arch-svg" viewBox={`${box.minX} ${box.minY} ${box.w} ${box.h}`}
      preserveAspectRatio="xMidYMid meet" role="img" aria-label="Architecture map"
      onPointerDown={(e) => {
        if ((e.target as Element).closest(".arch-node")) return;
        drag.current = { x: e.clientX, y: e.clientY, tx: view.tx, ty: view.ty };
        (e.target as Element).setPointerCapture?.(e.pointerId);
      }}
      onPointerMove={(e) => {
        if (!drag.current) return;
        const scale = box.w / (svgRef.current?.clientWidth || box.w);
        setView((v) => ({ ...v, tx: drag.current!.tx + (e.clientX - drag.current!.x) * scale, ty: drag.current!.ty + (e.clientY - drag.current!.y) * scale }));
      }}
      onPointerUp={() => { drag.current = null; }}
      onPointerLeave={() => { drag.current = null; }}
      onWheel={(e) => { e.preventDefault(); zoomAt(e.deltaY < 0 ? 1.08 : 1 / 1.08); }}>
      <defs>
        <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
          <path d="M 0 0 L 10 5 L 0 10 z" fill="#5a7089" />
        </marker>
        <marker id="arrow-hot" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">
          <path d="M 0 0 L 10 5 L 0 10 z" fill="#22d3ee" />
        </marker>
        <marker id="arrow-weak" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
          <path d="M 0 0 L 10 5 L 0 10 z" fill="#8a7cc0" />
        </marker>
      </defs>

      <g transform={`translate(${view.tx} ${view.ty}) scale(${view.k})`}>
        {edges.map((e, i) => {
          const a = nodeById.get(e.source), b = nodeById.get(e.target);
          if (!a || !b) return null;
          const hot = activeId && (e.source === activeId || e.target === activeId);
          const t = Math.min(1, Math.log2(1 + e.weight) / Math.log2(1 + maxWeight));
          const size = 1.4 + t * 3.4;
          const stroke = hot ? "#22d3ee" : e.confirmed === 0 ? "#8a7cc0" : "#5a7089";
          const mx = (a.x + a.w + b.x) / 2, my = (a.y + a.h / 2 + b.y + b.h / 2) / 2;
          return (
            <g key={i}>
              <path d={edgePath(a, b)} fill="none" stroke={stroke} strokeWidth={hot ? size + 1.2 : size}
                strokeLinecap="round" strokeDasharray={e.dashed ? "7 5" : undefined}
                opacity={hot ? 1 : activeId ? 0.22 : 0.82}
                markerEnd={hot ? "url(#arrow-hot)" : e.dashed ? "url(#arrow-weak)" : "url(#arrow)"} />
              {e.weight > 1 && (
                <g opacity={hot ? 1 : activeId ? 0.25 : 0.9}>
                  <rect x={mx - 12} y={my - 9} width={24} height={17} rx={8} className="edge-pill" />
                  <text x={mx} y={my + 3} textAnchor="middle" className="edge-pill-text">{e.weight}</text>
                </g>
              )}
            </g>
          );
        })}

        {graph.nodes.map((n) => {
          const isActive = n.id === activeId || n.id === hovered;
          const dim = activeId ? !(n.id === activeId || neighbours.has(n.id)) : false;
          const meta = (n.meta || {}) as { path?: string };
          const imp = impactOf.get(n.id) || (meta.path ? impactOf.get(meta.path) : undefined);
          const titleY = n.kind === "function" ? n.h / 2 - 2 : 30;
          return (
            <g key={n.id}
              className={`arch-node kind-${n.kind}${dim ? " dim" : ""}${isActive ? " active" : ""}${imp ? " imp-" + imp : ""}`}
              transform={`translate(${n.x} ${n.y})`}
              onMouseEnter={() => onHover(n.id)} onMouseLeave={() => onHover(null)}
              onClick={() => onOpen(n)}>
              <rect width={n.w} height={n.h} rx={n.kind === "function" ? 28 : 14} className="node-box" />
              <rect width={n.w} height={3} rx={1.5} className="node-accent" />

              <text x={16} y={titleY} className="node-title">{trunc(n.label, 24)}</text>
              {n.kind !== "function" && n.sub && <text x={16} y={48} className="node-sub">{trunc(n.sub, 30)}</text>}

              {n.stats && n.kind !== "function" && (
                <g transform={`translate(16 ${n.kind === "domain" ? 66 : 60})`}>
                  {n.stats.map(([k, v], i) => (
                    <g key={k} transform={`translate(${i * 66} 0)`}>
                      <text className="node-stat-value" x={0} y={12}>{v}</text>
                      <text className="node-stat-label" x={0} y={26}>{k}</text>
                    </g>
                  ))}
                </g>
              )}

              {n.badge && (
                <g transform={`translate(${n.w - 56} 11)`}>
                  <rect width={44} height={17} rx={8.5} className="node-badge" />
                  <text x={22} y={12} textAnchor="middle" className="node-badge-text">{n.badge}</text>
                </g>
              )}
              {n.kind !== "function" && n.kind !== "context" && (
                <text x={n.w - 16} y={n.h - 14} textAnchor="end" className="node-open">open →</text>
              )}
            </g>
          );
        })}
      </g>
    </svg>
  );
}
