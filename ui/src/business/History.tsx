import { useEffect, useState } from "react";
import { api } from "../api";
import type { EventRow, Report } from "../types";
import { timeAgo } from "../ui";
import type { Architecture } from "./types";

interface Props { projectId: string; arch: Architecture; onOpen: (r: Report) => void }

export default function HistoryView({ projectId, arch, onOpen }: Props) {
  const [events, setEvents] = useState<EventRow[]>([]);
  const [busy, setBusy] = useState(false);

  const load = () => api.events(projectId).then(setEvents).catch(() => {});
  useEffect(() => { load(); }, [projectId]);

  const open = async (seq: number) => {
    setBusy(true);
    try { onOpen(await api.event(projectId, seq)); } finally { setBusy(false); }
  };

  return (
    <div className="biz-grid" style={{ gap: 18 }}>
      <div className="biz-head" style={{ marginBottom: 0 }}>
        <div>
          <h1>Change history</h1>
          <p>Every save, simulation and comparison recorded for {arch.overview.name}.</p>
        </div>
        <div className="right">
          <button className="biz-btn" onClick={load}>Reload</button>
          <button className="biz-btn" disabled={busy} onClick={async () => { await api.clearEvents(projectId); load(); }}>Clear history</button>
        </div>
      </div>

      <div className="biz-card">
        {events.length === 0 ? <div className="biz-empty">Nothing recorded yet. Open a project or analyse a change.</div> : (
          <table className="biz-table">
            <thead><tr><th>When</th><th>What happened</th><th>Risk</th><th>Files affected</th><th></th></tr></thead>
            <tbody>
              {events.map((e) => (
                <tr key={e.seq} className="click" onClick={() => open(e.seq)}>
                  <td style={{ whiteSpace: "nowrap" }}>{timeAgo(e.time)}</td>
                  <td>{e.label}</td>
                  <td><span className={`chip ${e.level === "Low" ? "ok" : e.level === "Moderate" ? "warn" : "bad"}`}>{e.level} · {e.score}</span></td>
                  <td>{e.affected}</td>
                  <td><button className="biz-btn sm" disabled={busy}>Open report</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
