import { useState } from "react";
import type { DeltaRow, Report } from "../types";
import { Gauge, LevelBadge, short } from "../ui";
import { api } from "../api";

function Rows({ rows }: { rows: DeltaRow[] }) {
  if (!rows.length) return null;
  return (
    <table className="t">
      <tbody>
        {rows.map((r, i) => (
          <tr key={i}>
            <td>{r.metric}</td>
            <td className="mono" style={{ whiteSpace: "nowrap" }}>{String(r.before ?? "–")} → {String(r.after ?? "–")}</td>
            <td><span className={`tag ${r.tag}`}>{r.tag}</span></td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function ReportCard({ report }: { report: Report }) {
  const d = report.delta;
  if (!d) return null;
  return (
    <div className="section">
      <h4>Refactor report card</h4>
      <div className="row" style={{ marginBottom: 8 }}>
        <span className={`tag ${d.verdict}`} style={{ fontSize: 12 }}>{d.verdict}</span>
        <span className="small">{d.summary}</span>
      </div>
      <Rows rows={[...d.rows, ...d.file_rows, ...d.project_rows]} />
      {(d.edges_added.length > 0 || d.edges_removed.length > 0) && (
        <div className="small" style={{ marginTop: 8 }}>
          {d.edges_added.slice(0, 6).map(([a, b]) => <div key={"a" + a + b}>➕ <code>{short(a)}</code> now depends on <code>{short(b)}</code></div>)}
          {d.edges_removed.slice(0, 6).map(([a, b]) => <div key={"r" + a + b}>➖ <code>{short(a)}</code> no longer depends on <code>{short(b)}</code></div>)}
        </div>
      )}
    </div>
  );
}

interface Props { report: Report | null; projectId: string; onPick: (file: string) => void; busy: boolean }

export default function ImpactPanel({ report, projectId, onPick, busy }: Props) {
  const [open, setOpen] = useState<string | null>(null);
  if (!report || (!report.impact.changed.length && report.kind === "initial")) {
    return (
      <div className="col muted" style={{ padding: 6 }}>
        <p style={{ marginTop: 0 }}><strong style={{ color: "var(--text)" }}>Nothing changed yet.</strong></p>
        <p>Save a file in your editor and the ripple appears here. You can also:</p>
        <ul className="bullets">
          <li>click any file on the map and press <em>What if this changes?</em></li>
          <li>use <em>Changes</em> in the top bar to check everything changed since <code>main</code></li>
          <li>use <em>Simulate</em> to see a scripted edit</li>
        </ul>
        {busy && <p>Working…</p>}
      </div>
    );
  }
  const { impact: imp, risk, explanation: ex, tests } = report;
  const maxPts = Math.max(1, ...Object.values(risk.contributions).map((c) => c.points));
  const affected = [
    ...imp.direct.map((f) => ({ f, kind: "direct" })),
    ...imp.indirect.map((f) => ({ f, kind: "indirect" })),
    ...(imp.possible || []).map((f) => ({ f, kind: "possible" })),
  ].sort((a, b) => (imp.hops[a.f] ?? 99) - (imp.hops[b.f] ?? 99));
  return (
    <>
      <div className="risk">
        <Gauge score={risk.score} level={risk.level} />
        <div className="col" style={{ gap: 4 }}>
          <div className="row"><LevelBadge level={risk.level} /><span className="small muted">{report.label}</span></div>
          <div style={{ fontWeight: 600 }}>{ex.headline}</div>
          <div className="tiny muted">Explanation: {ex.source === "built-in" ? "built-in (offline)" : ex.source} · {report.analysis_ms} ms</div>
        </div>
      </div>

      {ex.bullets.length > 0 && <div className="section"><h4>What this change can break</h4><ul className="bullets">{ex.bullets.map((b, i) => <li key={i}>{b}</li>)}</ul></div>}
      {ex.what_to_do.length > 0 && <div className="section"><h4>What to do</h4><ul className="bullets">{ex.what_to_do.map((b, i) => <li key={i}>{b}</li>)}</ul></div>}

      {report.broken.length > 0 && (
        <div className="section"><h4>Confirmed problems</h4>
          {report.broken.map((b, i) => <div key={i} className="error-box small" style={{ marginBottom: 6 }}><code>{b.file}</code> line {b.line}: {b.detail}</div>)}
        </div>
      )}

      <div className="section">
        <h4>Affected files ({imp.affected_count}{imp.possible?.length ? ` + ${imp.possible.length} possible` : ""})</h4>
        {affected.length === 0 && <div className="small muted">No other file depends on the changed code.</div>}
        <ul className="list">
          {affected.slice(0, 80).map(({ f, kind }) => (
            <li key={f} className="click" onClick={() => setOpen(open === f ? null : f)}>
              <div className="row">
                <span className={`dot ${kind}`} />
                <span className="grow ellipsis" title={f}>{f}</span>
                <span className="tiny muted">{kind === "possible" ? "possible" : `${imp.hops[f]} step${imp.hops[f] === 1 ? "" : "s"}`}</span>
              </div>
              {open === f && (
                <div className="path" style={{ marginTop: 4, paddingLeft: 16 }}>
                  {(imp.paths[f] || [f]).map((x, i) => <div key={i}>{i === 0 ? "" : "↳ depends on "}{x}</div>)}
                  <button className="btn small" style={{ marginTop: 6 }} onClick={(e) => { e.stopPropagation(); onPick(f); }}>Show on map</button>
                </div>
              )}
            </li>
          ))}
        </ul>
      </div>

      {imp.functions && imp.functions.length > 0 && (
        <div className="section"><h4>Changed functions</h4>
          <table className="t"><thead><tr><th>Function</th><th>Callers</th><th>Files</th></tr></thead>
            <tbody>{imp.functions.slice(0, 20).map((f) => (
              <tr key={f.id} title={f.callers.map((c) => `${c.possible ? "(possible) " : ""}${c.name} in ${c.file}`).join("\n")}>
                <td><code>{f.name}</code>{f.critical && <span className="tag" style={{ marginLeft: 4 }}>critical</span>}<div className="path">{f.file}:{f.line}</div></td>
                <td>{f.affected_functions}{f.possible_functions ? <span className="muted"> +{f.possible_functions}?</span> : ""}</td>
                <td>{f.affected_files}</td>
              </tr>))}
            </tbody></table>
        </div>
      )}

      <div className="section"><h4>Tests to run</h4>
        {tests.to_run.length ? <ul className="list">{tests.to_run.map((t) => <li key={t} className="click mono" onClick={() => onPick(t)}>🧪 {t}</li>)}</ul>
          : <div className="small muted">{tests.total_tests ? "No test file reaches this change." : "This project has no test files."}</div>}
      </div>

      <div className="section"><h4>Why this score ({risk.score}/100)</h4>
        <div className="col" style={{ gap: 6 }}>
          {Object.entries(risk.contributions).filter(([, c]) => c.points > 0).sort((a, b) => b[1].points - a[1].points).map(([k, c]) => (
            <div key={k} className="contrib" title={`raw value ${c.raw}, normalised ${c.normalized}, weight ${c.weight}`}>
              <span>{c.label} <span className="muted">({String(c.raw)})</span></span>
              <div className="bar"><div style={{ width: `${(100 * c.points) / maxPts}%` }} /></div>
              <span className="mono" style={{ textAlign: "right" }}>+{c.points}</span>
            </div>
          ))}
          {risk.overrides.filter((o) => o.applied).map((o, i) => (
            <div key={i} className="small">⬆️ Raised to at least <strong>{o.minimum}</strong>: {o.reason}</div>
          ))}
        </div>
      </div>

      {report.rule_violations.length > 0 && (
        <div className="section"><h4>Architecture rules broken</h4>
          {report.rule_violations.map((v, i) => <div key={i} className="small">⚠️ {v.rule}: <code>{short(v.source)}</code> → <code>{short(v.target)}</code></div>)}
        </div>
      )}

      <ReportCard report={report} />

      {report.seq && (
        <div className="section"><h4>Export</h4>
          <div className="row">
            <a className="btn small" href={api.reportUrl(projectId, report.seq, "md")}>Markdown</a>
            <a className="btn small" href={api.reportUrl(projectId, report.seq, "json")}>JSON</a>
            <a className="btn small" href={api.reportUrl(projectId, report.seq, "sarif")}>SARIF</a>
            <button className="btn small" onClick={() => window.print()}>Print / PDF</button>
          </div>
        </div>
      )}
      <div className="tiny muted">{ex.manager}</div>
    </>
  );
}
