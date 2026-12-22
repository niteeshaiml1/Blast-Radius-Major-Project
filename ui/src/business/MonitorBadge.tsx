import { useEffect, useRef, useState } from "react";
import { api, subscribe } from "../api";
import type { WsMessage } from "../api";

export interface MonitorState {
  watching: boolean;
  analyzing: boolean;
  version: number;
  last_file: string | null;
  last_analysis: number | null;
  error: string | null;
  root: string | null;
}

const EMPTY: MonitorState = {
  watching: false, analyzing: false, version: 0,
  last_file: null, last_analysis: null, error: null, root: null,
};

function ago(ts: number | null) {
  if (!ts) return "just now";
  const s = Math.max(0, Date.now() / 1000 - ts);
  if (s < 10) return "just now";
  if (s < 60) return `${Math.floor(s)}s ago`;
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  return new Date(ts * 1000).toLocaleTimeString();
}

function short(p: string | null) {
  if (!p) return "";
  return p.split("/").pop() || p;
}

export default function MonitorBadge({ projectId, onChanged }: {
  projectId: string;
  onChanged?: (files: string[]) => void;
}) {
  const [state, setState] = useState<MonitorState>(EMPTY);
  const [flash, setFlash] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    api.monitor(projectId).then(setState).catch(() => {});
  }, [projectId]);

  useEffect(() => {
    const stop = subscribe(projectId, (m: WsMessage) => {
      if (m.type === "status" && m.status) {
        setState((s) => ({ ...s, ...(m.status as unknown as Partial<MonitorState>) }));
      } else if (m.type === "analysis") {
        const a = m as { state: string; files?: string[] };
        if (a.state === "started") {
          setState((s) => ({ ...s, analyzing: true }));
          setFlash(`Change detected Â· updating analysisâ€¦`);
        } else if (a.state === "completed") {
          setState((s) => ({
            ...s, analyzing: false, version: s.version + 1,
            last_file: a.files?.[a.files.length - 1] || s.last_file,
            last_analysis: Date.now() / 1000,
          }));
          const n = a.files?.length || 0;
          setFlash(`Analysis updated Â· ${n} file${n === 1 ? "" : "s"} changed`);
          onChanged?.(a.files || []);
          window.setTimeout(() => setFlash(null), 6000);
        } else if (a.state === "failed") {
          setState((s) => ({ ...s, analyzing: false, error: (m as { message?: string }).message || "analysis failed" }));
          setFlash(null);
        }
      } else if (m.type === "error") {
        setState((s) => ({ ...s, error: m.message }));
      }
    }, () => {});
    return stop;
  }, [projectId, onChanged]);

  useEffect(() => {
    const h = (e: MouseEvent) => { if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("mousedown", h);
    return () => document.removeEventListener("mousedown", h);
  }, []);

  const control = async (kind: "pause" | "resume" | "reanalyze") => {
    setBusy(true);
    try { setState(await api.monitorControl(projectId, kind)); }
    catch { /* surfaced in the menu via error state */ }
    finally { setBusy(false); setOpen(false); }
  };

  if (!state.root) return null;

  const tone = state.error ? "err" : state.analyzing ? "busy" : state.watching ? "ok" : "idle";
  const label = state.error ? "Analysis error"
    : state.analyzing ? "Updating analysisâ€¦"
    : !state.watching ? "Monitoring paused"
    : flash ? flash
    : "Watching project Â· up to date";

  return (
    <div className="monitor" ref={ref}>
      <button className={`monitor-btn ${tone}`} onClick={() => setOpen((v) => !v)}
        title={`${state.root}\nLast analysis: ${ago(state.last_analysis)}`}>
        <span className={`monitor-dot ${tone}`} />
        <span className="monitor-label">{label}</span>
        {state.last_file && tone === "ok" && <span className="monitor-file">{short(state.last_file)}</span>}
      </button>

      {open && (
        <div className="monitor-menu">
          <div className="mm-head">
            <b>{state.watching ? "Monitoring active" : "Monitoring paused"}</b>
            <span>{state.root}</span>
          </div>
          <div className="mm-row"><span>Last analysis</span><b>{ago(state.last_analysis)}</b></div>
          <div className="mm-row"><span>Last changed file</span><b>{state.last_file ? short(state.last_file) : "â€”"}</b></div>
          <div className="mm-row"><span>Analysis version</span><b>{state.version}</b></div>
          {state.error && <div className="mm-error">{state.error}</div>}
          <div className="mm-actions">
            {state.watching
              ? <button disabled={busy} onClick={() => control("pause")}>Pause monitoring</button>
              : <button disabled={busy} onClick={() => control("resume")}>Resume monitoring</button>}
            <button disabled={busy} onClick={() => control("reanalyze")}>Reanalyze project</button>
          </div>
          <p className="mm-note">Changes you save in VS Code are detected automatically. Simulations never touch files.</p>
        </div>
      )}
    </div>
  );
}

