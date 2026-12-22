import { useEffect, useMemo, useRef } from "react";
import Graph from "graphology";
import Sigma from "sigma";
import forceAtlas2 from "graphology-layout-forceatlas2";
import type { GraphData, Report } from "./types";

export type NodeState = "changed" | "direct" | "indirect" | "possible" | "safe";

const COLORS: Record<NodeState, string> = { changed: "#d6336c", direct: "#e8590c", indirect: "#f59f00", possible: "#7950f2", safe: "#adb5bd" };

/** depth of every file in a report: 0 = changed, 1 = direct, 2+ = indirect; possible files get -1 */
export function depthMap(report: Report | null): Map<string, number> {
  const m = new Map<string, number>();
  if (!report) return m;
  for (const f of report.impact.changed) m.set(f, 0);
  for (const [f, h] of Object.entries(report.impact.hops)) if (!m.has(f)) m.set(f, h);
  for (const f of report.impact.possible || []) if (!m.has(f)) m.set(f, -1);
  return m;
}

export function stateOf(depth: number | undefined, visible: number): NodeState {
  if (depth === undefined) return "safe";
  if (depth === -1) return visible >= 99 ? "possible" : "safe";
  if (depth > visible) return "safe";
  return depth === 0 ? "changed" : depth === 1 ? "direct" : "indirect";
}

const positions = new Map<string, { x: number; y: number }>(); // kept between reloads so the map does not jump

interface Props {
  data: GraphData;
  report: Report | null;
  visibleDepth: number;
  focus: boolean;
  selected: string | null;
  search: string;
  hidden: (id: string) => boolean;
  onSelect: (id: string | null) => void;
  dark: boolean;
}

export default function GraphView({ data, report, visibleDepth, focus, selected, search, hidden, onSelect, dark }: Props) {
  const container = useRef<HTMLDivElement>(null);
  const sigmaRef = useRef<Sigma | null>(null);
  const hovered = useRef<string | null>(null);
  const props = useRef({ report, visibleDepth, focus, selected, search, hidden, dark });
  props.current = { report, visibleDepth, focus, selected, search, hidden, dark };
  const depths = useMemo(() => depthMap(report), [report]);
  const depthsRef = useRef(depths);
  depthsRef.current = depths;

  // edges on an impact path, so the ripple can light up the route it travelled
  const pathEdges = useMemo(() => {
    const s = new Set<string>();
    if (!report) return s;
    for (const p of Object.values(report.impact.paths)) {
      const files = p.map((x) => x.split("::")[0]);
      for (let i = 0; i < files.length - 1; i++) if (files[i] !== files[i + 1]) s.add(`${files[i]}->${files[i + 1]}`);
    }
    return s;
  }, [report]);
  const pathEdgesRef = useRef(pathEdges);
  pathEdgesRef.current = pathEdges;

  // build graph + renderer when the data changes
  useEffect(() => {
    if (!container.current) return;
    const g = new Graph({ type: "directed", multi: false });
    const maxBlast = Math.max(1, ...data.nodes.map((n) => n.blast_size));
    const folders = [...new Set(data.nodes.map((n) => n.folder))].sort();
    const fIndex = new Map(folders.map((f, i) => [f, i]));
    let fresh = 0;
    for (const n of data.nodes) {
      let pos = positions.get(n.id);
      if (!pos) {
        fresh++;
        const a = (2 * Math.PI * (fIndex.get(n.folder) || 0)) / Math.max(folders.length, 1);
        pos = { x: Math.cos(a) * 100 + (Math.random() - 0.5) * 30, y: Math.sin(a) * 100 + (Math.random() - 0.5) * 30 };
      }
      g.addNode(n.id, { x: pos.x, y: pos.y, label: n.label, size: 4 + 11 * Math.sqrt(n.blast_size / maxBlast), color: COLORS.safe, raw: n });
    }
    for (const e of data.edges) {
      if (g.hasNode(e.source) && g.hasNode(e.target) && !g.hasEdge(e.source, e.target))
        g.addDirectedEdge(e.source, e.target, { size: 1, type: "arrow", weak: e.status === "weak" });
    }
    if (fresh > 0 && g.order > 1) {
      const n = g.order;
      forceAtlas2.assign(g, {
        iterations: n < 300 ? 400 : n < 1500 ? 150 : 50,
        settings: { ...forceAtlas2.inferSettings(g), gravity: 1, scalingRatio: n < 50 ? 18 : 8, barnesHutOptimize: n > 400, adjustSizes: n < 400 },
      });
    }
    g.forEachNode((id, a) => positions.set(id, { x: a.x, y: a.y }));

    const sigma = new Sigma(g, container.current, {
      renderEdgeLabels: false,
      defaultEdgeType: "arrow",
      labelRenderedSizeThreshold: g.order <= 80 ? 0 : 7,
      stagePadding: 60,
      labelFont: "Inter, system-ui, sans-serif",
      labelSize: 12,
      zIndex: true,
      minCameraRatio: 0.05,
      maxCameraRatio: 4,
      nodeReducer: (id, attr) => {
        const p = props.current;
        const d = depthsRef.current.get(id);
        const st = p.report ? stateOf(d, p.visibleDepth) : "safe";
        const res: Record<string, unknown> = { ...attr, color: COLORS[st], zIndex: st === "safe" ? 0 : 2 };
        if (p.dark && st === "safe") res.color = "#4a525d";
        if (p.hidden(id)) res.hidden = true;
        if (p.focus && p.report && st === "safe" && id !== p.selected) res.hidden = true;
        if (st !== "safe") res.forceLabel = true;
        if (st === "changed") res.size = (attr.size as number) + 4;
        const q = p.search.trim().toLowerCase();
        if (q && !id.toLowerCase().includes(q)) { res.color = p.dark ? "#2b313a" : "#e3e6ea"; res.label = ""; res.zIndex = 0; }
        else if (q) { res.forceLabel = true; res.zIndex = 3; }
        if (id === p.selected) { res.highlighted = true; res.forceLabel = true; res.zIndex = 4; }
        const h = hovered.current;
        if (h && h !== id && !g.areNeighbors(h, id)) { res.label = ""; res.color = p.dark ? "#2b313a" : "#e9ecef"; }
        if (h === id) { res.highlighted = true; res.forceLabel = true; }
        return res;
      },
      edgeReducer: (edge, attr) => {
        const p = props.current;
        const [s, t] = g.extremities(edge);
        const res: Record<string, unknown> = { ...attr, color: p.dark ? "#353c46" : "#d5dae0", size: 1 };
        if (p.report && pathEdgesRef.current.has(`${s}->${t}`)) {
          const ds = depthsRef.current.get(s), dt = depthsRef.current.get(t);
          if (ds !== undefined && dt !== undefined && ds >= 0 && ds <= p.visibleDepth && dt <= p.visibleDepth) {
            res.color = COLORS[stateOf(ds, p.visibleDepth)];
            res.size = 2.5;
            res.zIndex = 2;
          }
        }
        if (attr.weak) res.color = p.dark ? "#3d3566" : "#d0bfff";
        const h = hovered.current;
        if (h && (s === h || t === h)) { res.color = p.dark ? "#9aa5b4" : "#5f6b7a"; res.size = 2; }
        else if (h) res.hidden = true;
        if (p.focus && p.report && (stateOf(depthsRef.current.get(s), p.visibleDepth) === "safe" || stateOf(depthsRef.current.get(t), p.visibleDepth) === "safe")) res.hidden = true;
        return res;
      },
    });
    sigma.setSetting("labelColor", { color: props.current.dark ? "#e6e9ee" : "#1b1f24" });
    // hover label box that follows the light/dark theme (the default box is always white)
    sigma.setSetting("defaultDrawNodeHover", (ctx, d, settings) => {
      const size = settings.labelSize, label = d.label || "";
      ctx.font = `600 ${size}px ${settings.labelFont}`;
      const w = ctx.measureText(label).width + 10, h = size + 8;
      const dark = props.current.dark;
      ctx.fillStyle = dark ? "#1e232b" : "#ffffff";
      ctx.shadowColor = "rgba(0,0,0,.25)"; ctx.shadowBlur = 6;
      ctx.beginPath();
      ctx.roundRect(d.x + d.size + 2, d.y - h / 2, w, h, 4);
      ctx.fill();
      ctx.shadowBlur = 0;
      ctx.beginPath(); ctx.arc(d.x, d.y, d.size + 2, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = dark ? "#e6e9ee" : "#1b1f24";
      ctx.fillText(label, d.x + d.size + 7, d.y + size / 3);
    });
    sigma.on("clickNode", ({ node }) => onSelect(node));
    sigma.on("clickStage", () => onSelect(null));
    sigma.on("enterNode", ({ node }) => { hovered.current = node; container.current!.style.cursor = "pointer"; sigma.refresh({ skipIndexation: true }); });
    sigma.on("leaveNode", () => { hovered.current = null; container.current!.style.cursor = ""; sigma.refresh({ skipIndexation: true }); });
    sigmaRef.current = sigma;
    const fit = () => sigma.getCamera().animatedReset({ duration: 300 });
    window.addEventListener("blast:fit", fit);
    return () => { window.removeEventListener("blast:fit", fit); sigma.kill(); sigmaRef.current = null; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data]);

  useEffect(() => {
    const s = sigmaRef.current;
    if (!s) return;
    s.setSetting("labelColor", { color: dark ? "#e6e9ee" : "#1b1f24" });
    s.refresh({ skipIndexation: true });
  }, [report, visibleDepth, focus, selected, search, hidden, dark, depths]);

  // centre the camera on the selected file
  useEffect(() => {
    const s = sigmaRef.current;
    if (!s || !selected || !s.getGraph().hasNode(selected)) return;
    const pos = s.getNodeDisplayData(selected);
    if (pos) s.getCamera().animate({ x: pos.x, y: pos.y }, { duration: 400 });
  }, [selected]);

  return <div ref={container} className="graph" aria-label="Dependency map. Arrows point from a file to the file it depends on." />;
}

export function fitCamera() {
  // exposed through a custom event so the toolbar can reset the view
  window.dispatchEvent(new CustomEvent("blast:fit"));
}
