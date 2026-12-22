import { useEffect, useState } from "react";
import { api } from "../api";
import type { EventRow, Report } from "../types";
import { timeAgo } from "../ui";
import type { Architecture } from "./types";

interface Props {
  projectId: string;
  arch: Architecture;
  report: Report | null;
  onOpen: (r: Report) => void;
  onGoImpact: () => void;
}

export default function ReportsView({ projectId, arch, report, onOpen, onGoImpact }: Props) {
  const [events, setEvents] = useState<EventRow[]>([]);
  const [busy, setBusy] = useState(false);

  useEffect(() => { api.events(projectId).then(setEvents).catch(() => {}); }, [projectId]);

  // show the most recent analysis straight away instead of an empty page
  useEffect(() => {
    if (report) return;
    api.events(projectId).then((ev) => {
      if (ev.length) api.event(projectId, ev[0].seq).then(onOpen).catch(() => {});
    }).catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [projectId, report]);

  const open = async (seq: number) => {
    setBusy(true);
    try { onOpen(await api.event(projectId, seq)); } finally { setBusy(false); }
  };

  const capabilities = report && report.impact.changed.length
    ? arch.capabilities.filter((c) => report.impact.changed.includes(c.file) ||
        [...report.impact.direct, ...report.impact.indirect].includes(c.file)).slice(0, 8)
    : [];

  return (
    <div className="biz-grid" style={{ gap: 18 }}>
      <div className="biz-head" style={{ marginBottom: 0 }}>
        <div>
          <h1>Impact report</h1>
          <p>A single document describing what a change touches, why, and what to test.</p>
        </div>
        <div className="right">
          {report?.seq && <>
            <a className="biz-btn" href={api.reportUrl(projectId, report.seq, "md")}>Markdown</a>
            <a className="biz-btn" href={api.reportUrl(projectId, report.seq, "json")}>JSON</a>
            <a className="biz-btn" href={api.reportUrl(projectId, report.seq, "sarif")}>SARIF</a>
            <a className="biz-btn" href={api.reportUrl(projectId, report.seq, "md")} target="_blank" rel="noreferrer">Open</a>
            <button className="biz-btn primary" onClick={() => window.print()}>Save as PDF</button>
          </>}
        </div>
      </div>

      {!report && (
        <div className="biz-card biz-empty" style={{ padding: 36 }}>
          No analysis selected yet.
          <div style={{ marginTop: 12 }}><button className="biz-btn primary" onClick={onGoImpact}>Analyse a change first â†’</button></div>
        </div>
      )}

      {report && (
        <>
          <div className="biz-card">
            <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 4 }}>
              <span className={`chip ${report.risk.level === "Low" ? "ok" : report.risk.level === "Moderate" ? "warn" : "bad"}`}>
                {report.risk.level} Â· {report.risk.score}/100
              </span>
              <h3 style={{ margin: 0 }}>{report.label}</h3>
            </div>
            <div className="biz-note">{new Date(report.time * 1000).toLocaleString()} Â· project {arch.overview.name}</div>
            <p className="summary" style={{ marginTop: 14 }}>{report.explanation.headline}</p>
            <ul style={{ margin: "10px 0 0", paddingLeft: 18, fontSize: 13.5, lineHeight: 1.7 }}>
              {report.explanation.bullets.map((b, i) => <li key={i}>{b}</li>)}
            </ul>
          </div>

          <div className="biz-grid c2">
            <div className="biz-card">
              <h3>Changed components</h3>
              <table className="biz-table">
                <tbody>
                  {report.impact.changed.map((f) => <tr key={f}><td><code>{f}</code></td></tr>)}
                  {(report.changed_symbols_display || []).map((s) => <tr key={s}><td><code>{s}</code></td></tr>)}
                </tbody>
              </table>
            </div>
            <div className="biz-card">
              <h3>Affected components</h3>
              <div className="biz-note">Direct: {report.impact.direct.length} Â· Indirect: {report.impact.indirect.length} Â· Possible: {report.impact.possible.length}</div>
              <table className="biz-table" style={{ marginTop: 8 }}>
                <thead><tr><th>File</th><th>Hop</th><th>Domain</th></tr></thead>
                <tbody>
                  {Object.entries(report.impact.hops).slice(0, 20).map(([f, h]) => (
                    <tr key={f}>
                      <td><code style={{ fontSize: 12 }}>{f}</code></td>
                      <td>{h as number}</td>
                      <td>{arch.files.find((x) => x.path === f)?.domain || "â€”"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="biz-grid c2">
            <div className="biz-card">
              <h3>Business capabilities affected <span className="chip grey">inferred</span></h3>
              {capabilities.length ? (
                <table className="biz-table">
                  <thead><tr><th>Capability</th><th>Function</th></tr></thead>
                  <tbody>
                    {capabilities.map((c) => (
                      <tr key={c.function}><td><b>{c.name}</b></td><td><code style={{ fontSize: 12 }}>{c.function.split("::").pop()}</code></td></tr>
                    ))}
                  </tbody>
                </table>
              ) : <div className="biz-empty">No verb-like capability could be inferred for the affected files.</div>}
            </div>
            <div className="biz-card">
              <h3>Tests recommended</h3>
              {report.tests.to_run.length ? (
                <ul style={{ margin: 0, paddingLeft: 18, fontSize: 13.5 }}>
                  {report.tests.to_run.map((t, i) => <li key={i}><code>{t}</code></li>)}
                </ul>
              ) : <div className="biz-banner warn">No covering test found.</div>}
              {report.broken.length > 0 && (
                <div className="biz-banner bad" style={{ marginTop: 12 }}>
                  {report.broken.length} broken reference{report.broken.length === 1 ? "" : "s"} left behind
                </div>
              )}
            </div>
          </div>
        </>
      )}

      <div className="biz-card">
        <h3>Previous analyses</h3>
        {events.length === 0 ? <div className="biz-empty">No analyses recorded yet.</div> : (
          <table className="biz-table">
            <thead><tr><th>When</th><th>What</th><th>Risk</th><th>Affected</th><th /></tr></thead>
            <tbody>
              {events.slice(0, 12).map((e) => (
                <tr key={e.seq} className="click" onClick={() => open(e.seq)}>
                  <td>{timeAgo(e.time)}</td>
                  <td>{e.label}</td>
                  <td><span className={`chip ${e.level === "Low" ? "ok" : e.level === "Moderate" ? "warn" : "bad"}`}>{e.level} {e.score}</span></td>
                  <td>{e.affected}</td>
                  <td><button className="biz-btn sm" disabled={busy}>Open</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}


