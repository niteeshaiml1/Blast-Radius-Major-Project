import type { Architecture, ArchFile } from "../types";
import { NODE_SIZE, type VEdge, type VGraph, type VNode } from "./graphTypes";

interface RawNode {
  id: string; kind: VNode["kind"]; label: string; sub?: string; badge?: string; meta?: unknown;
  stats?: [string, string][];
}
interface RawEdge { source: string; target: string; weight: number; confirmed: number; possible: number; status: string }


/** file path -> "Domain / Module" */
export function moduleIndex(arch: Architecture): Map<string, string> {
  const m = new Map<string, string>();
  for (const d of arch.domains) for (const mod of d.modules) for (const f of mod.files) m.set(f, mod.id);
  return m;
}

export function fileIndex(arch: Architecture): Map<string, ArchFile> {
  return new Map(arch.files.map((f) => [f.path, f]));
}

// ---------------------------------------------------------------- level builders
function domainLevel(arch: Architecture): { nodes: RawNode[]; edges: RawEdge[] } {
  const nodes: RawNode[] = arch.domains.map((d) => ({
    id: d.id, kind: "domain", label: d.name,
    sub: `${d.function_count} functions`,
    stats: [
      ["modules", String(d.modules.length)],
      ["files", String(d.file_count)],
      ["in", String((arch.domain_edges || []).filter((e) => e.target === d.id).length)],
      ["out", String((arch.domain_edges || []).filter((e) => e.source === d.id).length)],
    ] as [string, string][],
  }));
  const edges = (arch.domain_edges || []).map((e) => ({
    source: e.source, target: e.target, weight: e.weight,
    confirmed: e.confirmed, possible: e.possible, status: e.status,
  }));
  return { nodes, edges };
}

function moduleLevel(arch: Architecture, domainId: string): { nodes: RawNode[]; edges: RawEdge[] } {
  const d = arch.domains.find((x) => x.id === domainId);
  if (!d) return { nodes: [], edges: [] };
  const nodes: RawNode[] = d.modules.map((m) => ({
    id: m.id, kind: "module", label: m.name, sub: `${m.files.length} file${m.files.length === 1 ? "" : "s"}`,
    stats: [["files", String(m.files.length)]], meta: { ...m, domain: d.name },
  }));
  const edges: RawEdge[] = [];
  const context = new Set<string>();
  for (const e of arch.module_edges || []) {
    if (e.source.startsWith(d.id + " / ") && e.target.startsWith(d.id + " / ")) {
      edges.push({ source: e.source, target: e.target, weight: e.weight, confirmed: e.confirmed, possible: e.possible, status: e.status });
    }
  }
  for (const e of arch.domain_edges || []) {
    if (e.source === d.id && e.target !== d.id) context.add(e.target);
    if (e.target === d.id && e.source !== d.id) context.add(e.source);
  }
  const moduleOf = moduleIndex(arch);
  const other = new Map<string, string>();
  for (const e of arch.file_edges || []) {
    const a = moduleOf.get(e.source);
    const b = moduleOf.get(e.target);
    if (a && a.startsWith(d.id + " / ") && b && !b.startsWith(d.id + " / ")) {
      const ctxId = "ctx:" + b;
      other.set(ctxId, b.split(" / ")[0]);
      edges.push({ source: a, target: ctxId, weight: e.weight, confirmed: e.confirmed, possible: e.possible, status: e.status });
    }
  }
  for (const dom of context) {
    const id = `ctxd:${dom}`;
    if (!other.has(id)) {
      other.set(id, dom);
      nodes.push({ id, kind: "context", label: dom, sub: "other domain" });
    }
  }
  for (const [id, label] of other) {
    if (!nodes.some((n) => n.id === id)) nodes.push({ id, kind: "context", label, sub: label.includes(" / ") ? "other module" : "other domain" });
  }
  return { nodes, edges: dedupe(edges) };
}

function fileLevel(arch: Architecture, moduleId: string): { nodes: RawNode[]; edges: RawEdge[] } {
  const mod = arch.domains.flatMap((d) => d.modules).find((m) => m.id === moduleId);
  if (!mod) return { nodes: [], edges: [] };
  const inside = new Set(mod.files);
  const byPath = fileIndex(arch);
  const nodes: RawNode[] = mod.files.map((p) => {
    const f = byPath.get(p);
    return {
      id: p, kind: "file", label: p.split("/").pop()!, sub: `${f?.lines ?? 0} lines`,
      stats: [
        ["fn", String(f?.functions ?? 0)],
        ["in", String(f?.fan_in ?? 0)],
        ["blast", String(f?.blast_size ?? 0)],
      ] as [string, string][],
    };
  });
  const edges: RawEdge[] = [];
  const ctx = new Map<string, string>();
  for (const e of arch.file_edges || []) {
    const a = inside.has(e.source), b = inside.has(e.target);
    if (a && b) edges.push({ source: e.source, target: e.target, weight: e.weight, confirmed: e.confirmed, possible: e.possible, status: e.status });
    else if (a && !b) {
      const target = "ctxf:" + e.target;
      ctx.set(target, e.target);
      edges.push({ source: e.source, target, weight: e.weight, confirmed: e.confirmed, possible: e.possible, status: e.status });
    }
  }
  for (const [id, path] of ctx) nodes.push({ id, kind: "context", label: path.split("/").pop()!, sub: path });
  return { nodes, edges: dedupe(edges) };
}

export interface FunctionGraph {
  file: string;
  nodes: { id: string; name: string; kind: string; line: number; file: string; context: boolean }[];
  edges: { source: string; target: string; status: string; types: string[] }[];
}

function functionLevel(fg: FunctionGraph): { nodes: RawNode[]; edges: RawEdge[] } {
  const nodes: RawNode[] = fg.nodes.map((n) => ({
    id: n.id, kind: n.context ? "context" : "function", label: n.name.split("::").pop() || n.name,
    sub: n.context ? n.file : `line ${n.line}`, meta: n,
  }));
  const edges: RawEdge[] = fg.edges.map((e) => ({
    source: e.source, target: e.target, weight: 1, confirmed: e.status === "weak" ? 0 : 1,
    possible: e.status === "weak" ? 1 : 0, status: e.status,
  }));
  return { nodes, edges: dedupe(edges) };
}

function dedupe(edges: RawEdge[]): RawEdge[] {
  const m = new Map<string, RawEdge>();
  for (const e of edges) {
    const k = e.source + "\u0000" + e.target;
    const cur = m.get(k);
    if (!cur) m.set(k, { ...e });
    else {
      cur.weight += e.weight; cur.confirmed += e.confirmed; cur.possible += e.possible;
      cur.status = cur.confirmed && !cur.possible ? "confirmed" : !cur.confirmed && cur.possible ? "possible" : "mixed";
    }
  }
  return [...m.values()];
}

// ---------------------------------------------------------------- layout
/** Layered layout with a 2D grid per rank, barycenter ordering and even spacing.
 *  Fills the canvas: columns wrap into a grid instead of one endless vertical strip. */
export function layout(raw: { nodes: RawNode[]; edges: RawEdge[] }): VGraph {
  const { nodes, edges } = raw;
  const byId = new Map(nodes.map((n) => [n.id, n]));
  if (!nodes.length) return { nodes: [], edges: [] };

  const adj = new Map<string, string[]>();
  const pred = new Map<string, string[]>();
  const indeg = new Map<string, number>();
  for (const n of nodes) { adj.set(n.id, []); pred.set(n.id, []); indeg.set(n.id, 0); }
  const live = edges.filter((e) => byId.has(e.source) && byId.has(e.target) && e.source !== e.target);
  for (const e of live) {
    adj.get(e.source)!.push(e.target);
    pred.get(e.target)!.push(e.source);
    indeg.set(e.target, (indeg.get(e.target) || 0) + 1);
  }

  // rank via Kahn; nodes inside a cycle start at 0 so the view never collapses
  const rank = new Map<string, number>();
  const q = nodes.filter((n) => (indeg.get(n.id) || 0) === 0).map((n) => n.id);
  for (const id of q) rank.set(id, 0);
  let guard = 0;
  while (q.length && guard++ < 40000) {
    const id = q.shift()!;
    for (const s of adj.get(id) || []) {
      rank.set(s, Math.max(rank.get(s) ?? 0, (rank.get(id) ?? 0) + 1));
      indeg.set(s, (indeg.get(s) || 1) - 1);
      if (indeg.get(s) === 0) q.push(s);
    }
  }
  for (const n of nodes) if (!rank.has(n.id)) rank.set(n.id, 0);

  // group by rank, then order each rank by the average position of its predecessors (barycenter)
  const ranks = [...new Set([...rank.values()])].sort((a, b) => a - b);
  const columns = new Map<number, string[]>();
  for (const r of ranks) columns.set(r, nodes.filter((n) => rank.get(n.id) === r).map((n) => n.id));
  const pos = new Map<string, number>();
  for (const r of ranks) columns.get(r)!.forEach((id, i) => pos.set(id, i));
  for (let pass = 0; pass < 2; pass++) {
    for (const r of ranks.slice(1)) {
      const ids = columns.get(r)!;
      const bary = new Map<string, number>();
      for (const id of ids) {
        const ps = pred.get(id) || [];
        const vals = ps.map((p) => pos.get(p)).filter((v): v is number => v !== undefined);
        bary.set(id, vals.length ? vals.reduce((a, b) => a + b, 0) / vals.length : pos.get(id) ?? 0);
      }
      ids.sort((a, b) => (bary.get(a)! - bary.get(b)!));
      ids.forEach((id, i) => pos.set(id, i));
      columns.set(r, ids);
    }
  }

  // small graphs (domains, modules): use a balanced grid so the canvas is filled evenly
  if (nodes.length <= 12) {
    const PAD = 52, GAP_X = 150, GAP_Y = 40;
    const cols = nodes.length <= 4 ? 2 : nodes.length <= 9 ? 3 : 4;
    const sorted = [...nodes].sort((a, b) =>
      (rank.get(b.id) ?? 0) - (rank.get(a.id) ?? 0) || a.label.localeCompare(b.label));
    const rows = Math.ceil(sorted.length / cols);
    const cellW = Math.max(...sorted.map((n) => NODE_SIZE[n.kind].w));
    const cellH = Math.max(...sorted.map((n) => NODE_SIZE[n.kind].h));
    const out: VNode[] = sorted.map((n, i) => {
      const size = NODE_SIZE[n.kind];
      const c = Math.floor(i / rows), r = i % rows;
      return { ...n, w: size.w, h: size.h,
        x: PAD + c * (cellW + GAP_X) + (cellW - size.w) / 2,
        y: PAD + r * (cellH + GAP_Y) + (cellH - size.h) / 2 };
    });
    return { nodes: out, edges: live.map((e) => ({ ...e, dashed: !e.confirmed && e.possible > 0 })) };
  }
  // geometry: each rank is a column of stacked nodes; columns wrap into a grid when too tall
  const PAD = 52;
  const GAP_X = 148;
  const GAP_Y = 30;
  const MAX_ROWS_BY_KIND: Record<string, number> = { domain: 3, module: 4, file: 6, function: 7, context: 4 };

  type Place = { id: string; col: number; row: number; w: number; h: number };
  const places: Place[] = [];
  let col = 0;
  const colX: number[] = [];
  let maxBottom = 0;
  for (const r of ranks) {
    const ids = columns.get(r)!;
    const kind = byId.get(ids[0])!.kind;
    const maxRows = MAX_ROWS_BY_KIND[kind] ?? 4;
    const groups = Math.ceil(ids.length / maxRows);
    const perGroup = Math.ceil(ids.length / groups);
    for (let g = 0; g < groups; g++) {
      const slice = ids.slice(g * perGroup, (g + 1) * perGroup);
      colX[col] = PAD + col * 0;
      let y = PAD;
      slice.forEach((id, i) => {
        const size = NODE_SIZE[byId.get(id)!.kind];
        places.push({ id, col, row: i, w: size.w, h: size.h });
        y += size.h + GAP_Y;
      });
      maxBottom = Math.max(maxBottom, y - GAP_Y);
      col++;
    }
  }
  // assign x per column cumulatively, sized to its widest node
  const colWidth: number[] = [];
  for (const p of places) colWidth[p.col] = Math.max(colWidth[p.col] || 0, p.w);
  let x = PAD;
  const colLeft: number[] = [];
  for (let c = 0; c < colWidth.length; c++) { colLeft[c] = x; x += (colWidth[c] || 0) + GAP_X; }

  const out: VNode[] = places.map((p) => {
    const n = byId.get(p.id)!;
    const left = colLeft[p.col] + ((colWidth[p.col] || p.w) - p.w) / 2;
    return { ...n, x: left, y: 0, w: p.w, h: p.h, ...{ } } as VNode;
  });
  // vertical positions, each column centred against the tallest column
  const rowOf = new Map<string, number>();
  places.forEach((p) => rowOf.set(p.id, p.row));
  const colBottom = new Map<number, number>();
  places.forEach((p, i) => {
    const node = out[i];
    const h = NODE_SIZE[byId.get(p.id)!.kind].h;
    const y = PAD + p.row * (h + GAP_Y);
    node.y = y;
    colBottom.set(p.col, Math.max(colBottom.get(p.col) || 0, y + h));
  });
  const bottomMost = Math.max(0, ...[...colBottom.values()]);
  places.forEach((p, i) => {
    const node = out[i];
    const bottom = colBottom.get(p.col) || 0;
    node.y += (bottomMost - bottom) / 2;
  });

  const vEdges: VEdge[] = live.map((e) => ({ ...e, dashed: !e.confirmed && e.possible > 0 }));
  return { nodes: out, edges: vEdges };
}
// ---------------------------------------------------------------- entry point
export function buildVisibleGraph(
  arch: Architecture,
  ctx: { level: 1 | 2 | 3 | 4; domainId?: string; moduleId?: string; file?: string },
  funcGraph?: FunctionGraph | null,
): VGraph {
  if (ctx.level === 2 && ctx.domainId) return layout(moduleLevel(arch, ctx.domainId));
  if (ctx.level === 3 && ctx.moduleId) return layout(fileLevel(arch, ctx.moduleId));
  if (ctx.level === 4 && funcGraph) return layout(functionLevel(funcGraph));
  return layout(domainLevel(arch));
}

/** Resolve a search query to the deepest hierarchy level that contains it. */
export function locate(arch: Architecture, query: string): { level: 1 | 2 | 3 | 4; domainId?: string; moduleId?: string; file?: string; label: string } | null {
  const q = query.trim().toLowerCase();
  if (!q) return null;
  for (const f of arch.files) {
    if (f.path.toLowerCase().includes(q)) {
      const mod = arch.domains.flatMap((d) => d.modules).find((m) => m.files.includes(f.path));
      const dom = arch.domains.find((d) => d.modules.includes(mod!));
      if (mod && dom && f.path.split("/").pop()!.toLowerCase() === q) {
        return { level: 3, domainId: dom.id, moduleId: mod.id, label: f.path };
      }
      if (mod && dom) return { level: 3, domainId: dom.id, moduleId: mod.id, label: f.path };
    }
    for (const fn of f.function_list) {
      if (fn.name.toLowerCase().includes(q)) {
        const mod = arch.domains.flatMap((d) => d.modules).find((m) => m.files.includes(f.path));
        const dom = arch.domains.find((d) => d.modules.includes(mod!));
        if (mod && dom) return { level: 4, domainId: dom.id, moduleId: mod.id, file: f.path, label: fn.name };
      }
    }
  }
  for (const d of arch.domains) {
    if (d.name.toLowerCase().includes(q)) return { level: 1, label: d.name };
    for (const m of d.modules) {
      if (m.name.toLowerCase().includes(q)) return { level: 2, domainId: d.id, label: `${d.name} / ${m.name}` };
    }
  }
  return null;
}




