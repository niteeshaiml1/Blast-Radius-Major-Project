import type { CallGraphResult, EventRow, FunctionRow, GraphData, ProjectInfo, Report, SearchItem } from "./types";
import type { Architecture } from "./business/types";

const BASE = "/api/v2";

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(BASE + path, {
    ...init,
    headers: init?.body && !(init.body instanceof FormData) ? { "Content-Type": "application/json" } : undefined,
  });
  if (!res.ok) {
    let msg = `${res.status} ${res.statusText}`;
    try {
      const j = await res.json();
      msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail);
    } catch { /* not JSON */ }
    throw new Error(msg);
  }
  const ct = res.headers.get("content-type") || "";
  return (ct.includes("json") ? res.json() : res.text()) as Promise<T>;
}

const post = <T,>(path: string, body: unknown) => call<T>(path, { method: "POST", body: JSON.stringify(body) });

export const api = {
  health: () => call<{ ok: boolean; version: string; tree_sitter: boolean; data_dir: string }>("/health"),
  samples: () => call<{ id: string; name: string; description: string }[]>("/samples"),
  projects: () => call<ProjectInfo[]>("/projects"),
  create: (body: Record<string, unknown>) => post<ProjectInfo>("/projects", body),
  uploadZip: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return call<ProjectInfo>("/projects/upload", { method: "POST", body: fd });
  },
  project: (id: string) => call<ProjectInfo>(`/projects/${id}`),
  remove: (id: string) => call(`/projects/${id}`, { method: "DELETE" }),
  refresh: (id: string) => post(`/projects/${id}/refresh`, {}),
  graph: (id: string) => call<GraphData>(`/projects/${id}/graph`),
  architecture: (id: string) => call<Architecture>(`/projects/${id}/architecture`),
  functionGraph: (id: string, file: string) =>
    call<{ file: string; nodes: { id: string; name: string; kind: string; line: number; file: string; context: boolean }[]; edges: { source: string; target: string; status: string; types: string[] }[] }>(`/projects/${id}/function-graph?file=${encodeURIComponent(file)}`),
  functions: (id: string, path: string) => call<FunctionRow[]>(`/projects/${id}/functions?path=${encodeURIComponent(path)}`),
  searchIndex: (id: string) => call<SearchItem[]>(`/projects/${id}/search-index`),
  callGraph: (id: string, target: { file?: string; symbol?: string }) =>
    call<CallGraphResult>(`/projects/${id}/callgraph?${target.symbol ? `symbol=${encodeURIComponent(target.symbol)}` : `file=${encodeURIComponent(target.file || "")}`}`),
  source: (id: string, path: string) => call<string>(`/projects/${id}/source?path=${encodeURIComponent(path)}`),
  impact: (id: string, files: string[], symbols: string[] = []) => post<Report>(`/projects/${id}/impact`, { files, symbols }),
  git: (id: string) => call<{ is_git: boolean; branch?: string; default_base?: string; branches?: string[]; uncommitted?: { path: string; status: string }[] }>(`/projects/${id}/git`),
  diff: (id: string, base?: string) => post<Report>(`/projects/${id}/diff`, { base: base || null }),
  changes: (id: string, changes: Record<string, string | null>) => post<Report | { changed: false }>(`/projects/${id}/changes`, { changes }),
  simulate: (id: string, kind: string, file?: string, other?: string) => post<Report>(`/projects/${id}/simulate`, { kind, file: file || null, other: other || null }),
  live: (id: string, enabled: boolean) => post<{ live: boolean }>(`/projects/${id}/live`, { enabled }),
  monitor: (id: string) => call<{ pid: string; watching: boolean; analyzing: boolean; version: number; last_file: string | null; last_analysis: number | null; error: string | null; root: string | null }>(`/projects/${id}/monitor`),
  monitorControl: (id: string, kind: "pause" | "resume" | "reanalyze") =>
    post<{ pid: string; watching: boolean; analyzing: boolean; version: number; last_file: string | null; last_analysis: number | null; error: string | null; root: string | null }>(`/projects/${id}/monitor`, { kind }),
  events: (id: string) => call<EventRow[]>(`/projects/${id}/events`),
  event: (id: string, seq: number) => call<Report>(`/projects/${id}/events/${seq}`),
  clearEvents: (id: string) => call(`/projects/${id}/events`, { method: "DELETE" }),
  config: (id: string) => call<{ values: Record<string, any>; yaml: string; defaults: Record<string, any>; on_disk: boolean; can_save: boolean; errors: string[] }>(`/projects/${id}/config`),
  saveConfig: (id: string, body: { yaml?: string; values?: Record<string, unknown>; save_to_disk: boolean }) =>
    call(`/projects/${id}/config`, { method: "PUT", body: JSON.stringify(body) }),
  reportUrl: (id: string, seq: number | undefined, format: "md" | "json" | "sarif") =>
    `${BASE}/projects/${id}/report?format=${format}${seq ? `&seq=${seq}` : ""}`,
};

export type WsMessage =
  | { type: "event"; report: Report }
  | { type: "status"; live: boolean; status?: Record<string, unknown> }
  | { type: "analysis"; state: "started" | "completed" | "failed"; files?: string[]; version?: number; time?: number; message?: string }
  | { type: "error"; message: string }
  | { type: "pong" };

/** WebSocket with automatic reconnect. Returns a function that closes it for good. */
export function subscribe(id: string, onMessage: (m: WsMessage) => void, onState: (connected: boolean) => void): () => void {
  let ws: WebSocket | null = null;
  let closed = false;
  let retry = 500;
  let ping: number | undefined;
  const open = () => {
    const proto = location.protocol === "https:" ? "wss" : "ws";
    ws = new WebSocket(`${proto}://${location.host}${BASE}/projects/${id}/ws`);
    ws.onopen = () => {
      retry = 500;
      onState(true);
      ping = window.setInterval(() => ws?.readyState === 1 && ws.send("ping"), 25000);
    };
    ws.onmessage = (e) => onMessage(JSON.parse(e.data));
    ws.onclose = () => {
      onState(false);
      window.clearInterval(ping);
      if (!closed) window.setTimeout(open, (retry = Math.min(retry * 2, 8000)));
    };
  };
  open();
  return () => {
    closed = true;
    ws?.close();
  };
}



