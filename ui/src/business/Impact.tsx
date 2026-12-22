import { useEffect, useMemo, useState } from "react";
import { api } from "../api";
import type { Report, SearchItem } from "../types";
import type { Architecture } from "./types";
import { BeforeAfter, ImpactHeatmap, PathViewer, RippleTimeline } from "./ImpactPanels";

interface Props {
  projectId: string;
  arch: Architecture;
  initialTarget?: { files?: string[]; symbols?: string[] } | null;
  onReport: (r: Report) => void;
  onGoReports: () => void;
}

const LEVEL_CLASS: Record<string, string> = { Low: "ok", Moderate: "warn", High: "bad", Critical: "bad" };
const LEVEL_COLOR: Record<string, string> = { Low: "var(--ok)", Moderate: "var(--warn)", High: "var(--bad)", Critical: "#ef4444" };
const OPS: [string, string][] = [
  ["edit", "Modify the file"],
  ["break_reference", "Break a reference"],
  ["remove_dependency", "Remove an import"],
  ["add_dependency", "Add an import"],
  ["delete", "Delete the file"],
];

function Gauge({ score, level }: { score: number; level: string }) {
  const r = 68, c = Math.PI * r, pct = Math.max(0, Math.min(100, score)) / 100;
  return (
    <svg className="gauge-big" viewBox="0 0 160 116" role="img" aria-label={`Risk ${score} of 100, ${level}`}>
      <path d="M12 92 A68 68 0 0 1 148 92" fill="none" stroke="#1a2532" strokeWidth="13" strokeLinecap="round" />
      <path d="M12 92 A68 68 0 0 1 148 92" fill="none" stroke={LEVEL_COLOR[level] || "var(--neon)"} strokeWidth="13"
        strokeLinecap="round" strokeDasharray={`${c * pct} ${c}`} />
      <text x="80" y="80" textAnchor="middle" fontSize="40" fontWeight="700" fill="#fff">{Math.round(score)}</text>
      <text x="80" y="102" textAnchor="middle" fontSize="11.5" fill="#8b9aae">out of 100</text>
    </svg>
  );
}

export default function Impact({ projectId, arch, initialTarget, onReport, onGoReports }: Props) {
  const [index, setIndex] = useState<SearchItem[]>([]);
  const [q, setQ] = useState("");
  const [target, setTarget] = useState<SearchItem | null>(null);
  const [report, setReport] = useState<Report | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [panel, setPanel] = useState<"timeline" | "heatmap" | "paths" | "compare">(() => {
    const p = new URLSearchParams(location.search).get("panel");
    return p === "heatmap" || p === "paths" || p === "compare" ? p : "timeline";
  });
  const [op, setOp] = useState("edit");
  const [simFile, setSimFile] = useState("");
  const [simOther, setSimOther] = useState("");
  const [simulated, setSimulated] = useState(false);

  useEffect(() => { api.searchIndex(projectId).then(setIndex).catch(() => {}); }, [projectId]);

  const domainOf = useMemo(() => {
    const m = new Map<string, string>();
    for (const f of arch.files) m.set(f.path, f.domain);
    return m;
  }, [arch]);

  const run = async (files: string[], symbols: string[]) => {
    setBusy(true); setError(null);
    try {
      const r = await api.impact(projectId, files, symbols);
      setReport(r); setSimulated(false); onReport(r);
    } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  };

  useEffect(() => {
    if (!initialTarget) return;
    run(initialTarget.files || [], initialTarget.symbols || []);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialTarget]);

  const simulate = async () => {
    if (!simFile) { setError("Pick a file to simulate a change on."); return; }
    setBusy(true); setError(null);
    try {
      const r = await api.simulate(projectId, op, simFile, simOther || undefined);
      setReport(r); setSimulated(true); onReport(r);
    } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  };

  const suggestions = useMemo(() => {
    const s = q.trim().toLowerCase();
    if (!s) return [];
    return index.filter((i) => i.label.toLowerCase().includes(s) || i.file.toLowerCase().includes(s))
      .slice(0, 10);
  }, [q, index]);

  const pick = (item: SearchItem) => {
    setTarget(item); setQ(item.kind === "file" ? item.file : `${item.file}::${item.qualname}`);
    setSimFile(item.file);
    if (item.kind === "file") run([item.file], []);
    else run([], [item.id]);
  };

  const derived = useMemo(() => {
    if (!report) return null;
    const imp = report.impact;
    const affected = [...imp.direct, ...imp.indirect, ...imp.possible];
    const domains = new Map<string, number>();
    for (const f of affected) {
      const d = domainOf.get(f);
      if (d) domains.set(d, (domains.get(d) || 0) + 1);
    }
    const changedName = imp.changed.map((f) => f.split("/").pop()).join(", ") ||
      (report.changed_symbols_display || []).map((s) => s.split("::").pop()).join(", ");
    const factors = Object.entries(report.risk.contributions || {})
      .filter(([, v]) => (v as { points: number }).points > 0)
      .sort((a, b) => (b[1] as { points: number }).points - (a[1] as { points: number }).points)
      .slice(0, 5)
      .map(([k, v]) => ({ key: k, label: String((v as { label: string }).label), points: (v as { points: number }).points }));
    const maxPts = Math.max(1, ...factors.map((f) => f.points));
    return {
      domains: [...domains.entries()].sort((a, b) => b[1] - a[1]),
      changedName,
      factors,
      maxPts,
      reasons: affected.filter((f) => imp.paths[f])
        .sort((a, b) => (imp.hops[a] || 0) - (imp.hops[b] || 0))
        .slice(0, 8)
        .map((f) => ({ file: f, chain: imp.paths[f], hop: imp.hops[f], domain: domainOf.get(f) })),
    };
  }, [report, domainOf]);

  const domainSentence = derived && derived.domains.length
    ? derived.domains.slice(0, 3).map(([d, n]) => `${d} (${n} file${n === 1 ? "" : "s"})`).join(", ")
    : "";

  return (
    <div className="biz-grid" style={{ gap: 16 }}>
      <div className="biz-head" style={{ marginBottom: 0 }}>
        <div>
          <h1>Change impact</h1>
          <p>Analyse a file or function, or simulate an edit. The written summary comes first; the evidence follows.</p>
        </div>
        {report && (
          <div className="right">
            <span className={`chip ${simulated ? "warn" : "grey"}`}>{simulated ? "SIMULATED" : "ANALYSIS"}</span>
            <button className="biz-btn" onClick={() => { setReport(null); setSimulated(false); setTarget(null); setQ(""); }}>Reset</button>
          </div>
        )}
      </div>

      {/* ---------------- A. selection ---------------- */}
      <div className="biz-card">
        <div className="imp-select">
          <div className="imp-field grow">
            <label>Find a component</label>
            <input className="biz-input" placeholder="file or function name…" value={q}
              onChange={(e) => { setQ(e.target.value); setTarget(null); }} />
          </div>
          <div className="imp-field">
            <label>Simulate</label>
            <select className="biz-select" value={op} onChange={(e) => setOp(e.target.value)}>
              {OPS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </div>
          <div className="imp-field">
            <label>On file</label>
            <select className="biz-select" value={simFile} onChange={(e) => setSimFile(e.target.value)}>
              <option value="">choose…</option>
              {arch.files.map((f) => <option key={f.path} value={f.path}>{f.path}</option>)}
            </select>
          </div>
          {op === "add_dependency" && (
            <div className="imp-field">
              <label>Import</label>
              <select className="biz-select" value={simOther} onChange={(e) => setSimOther(e.target.value)}>
                <option value="">which file…</option>
                {arch.files.filter((f) => f.path !== simFile).map((f) => <option key={f.path} value={f.path}>{f.path}</option>)}
              </select>
            </div>
          )}
          <button className="biz-btn primary imp-run" disabled={busy || !simFile} onClick={simulate}>Run what-if</button>
        </div>

        {suggestions.length > 0 && !target && (
          <div className="biz-tier-list" style={{ marginTop: 12 }}>
            {suggestions.map((s) => (
              <button key={s.id} className="suggestion" onClick={() => pick(s)}>
                <b>{s.label}</b><span className="biz-note"> · {s.kind} · {s.file}</span>
              </button>
            ))}
          </div>
        )}
        {target && (
          <div style={{ marginTop: 12 }}>
            <span className="chip">Selected: {target.kind === "file" ? target.file : `${target.file} :: ${target.qualname}`}</span>
          </div>
        )}
        {error && <div className="biz-banner bad" style={{ marginTop: 12 }}>{error}</div>}
        <p className="biz-note" style={{ marginTop: 12 }}>
          Simulations run on an in-memory copy that is discarded immediately — your files are never modified.
        </p>
      </div>

      {!report && (
        <div className="biz-card biz-empty" style={{ padding: 46 }}>
          Choose a file above, or run a what-if simulation, to see what could break and why.
        </div>
      )}

      {report && derived && (
        <>
          {/* ---------------- B. summary ---------------- */}
          <div className="imp-hero">
            <div className="kicker">Impact summary</div>
            <div className="sentence">
              {derived.changedName ? (
                <>
                  Changing <span className="hl">{derived.changedName}</span>{" "}
                  {derived.domains.length > 0
                    ? <>may affect <b>{domainSentence}</b> because these components depend on its functionality.</>
                    : <>does not reach any other component in this project.</>}
                </>
              ) : "Nothing changed, so nothing is affected."}
            </div>
            <div className="facts">
              <span className="fact"><b>{report.impact.affected_count}</b> files affected ({report.impact.affected_percentage}%)</span>
              <span className="fact"><b>{derived.domains.length}</b> business areas</span>
              <span className="fact"><b>{report.impact.depth}</b> hops deep</span>
              <span className="fact"><b>{report.analysis_ms}</b> ms analysis</span>
            </div>
          </div>

          {/* ---------------- C + D. risk and metrics ---------------- */}
          <div className="biz-grid c2" style={{ gap: 14, alignItems: "stretch" }}>
            <div className="biz-card">
              <h3>Risk assessment</h3>
              <div className="risk-panel">
                <Gauge score={report.risk.score} level={report.risk.level} />
                <div>
                  <div className={`biz-banner ${LEVEL_CLASS[report.risk.level] || "info"}`} style={{ marginBottom: 10 }}>
                    {report.risk.level} risk
                  </div>
                  <div className="risk-factors">
                    {derived.factors.map((f) => (
                      <div className="risk-factor" key={f.key}>
                        <span>{f.label}</span>
                        <span className="bar"><i style={{ width: `${(f.points / derived.maxPts) * 100}%` }} /></span>
                        <span className="pts">+{f.points.toFixed(1)}</span>
                      </div>
                    ))}
                    {derived.factors.length === 0 && <span className="biz-note">No signal contributed to this score.</span>}
                  </div>
                </div>
              </div>
              <p className="biz-note" style={{ marginTop: 12 }}>
                A prioritisation aid from static dependency data — not a probability of runtime failure.
              </p>
            </div>

            <div className="biz-card" style={{ display: "flex", flexDirection: "column", justifyContent: "center" }}>
              <h3>Blast radius</h3>
              <div className="imp-metrics" style={{ border: 0 }}>
                <div className="imp-metric direct"><div className="v">{report.impact.direct.length}</div><div className="l">Direct</div></div>
                <div className="imp-metric indirect"><div className="v">{report.impact.indirect.length}</div><div className="l">Indirect</div></div>
                <div className="imp-metric"><div className="v">{derived.domains.length}</div><div className="l">Areas</div></div>
                <div className="imp-metric"><div className="v">{report.impact.depth}</div><div className="l">Depth</div></div>
              </div>
              {report.impact.possible.length > 0 && (
                <p className="biz-note" style={{ marginTop: 10 }}>
                  + {report.impact.possible.length} possibly affected through name-matched calls (not certain).
                </p>
              )}
            </div>
          </div>

          {/* ---------------- E. ripple ---------------- */}
          <div className="biz-card">
            <div className="rf-controls" style={{ marginBottom: 12 }}>
              {([["timeline", "Ripple flow"], ["heatmap", "Heatmap"], ["paths", "Paths"], ["compare", "Before / after"]] as const)
                .map(([k, l]) => (
                  <button key={k} className={`biz-btn sm${panel === k ? " primary" : ""}`} onClick={() => setPanel(k)}>{l}</button>
                ))}
            </div>
            {panel === "timeline" && <RippleTimeline impact={report.impact} domainOf={(f) => domainOf.get(f)} onSelectFile={(f) => run([f], [])} />}
            {panel === "heatmap" && <ImpactHeatmap arch={arch} impact={report.impact} onWhatIf={(f) => run([f], [])} />}
            {panel === "paths" && <PathViewer impact={report.impact} />}
            {panel === "compare" && <BeforeAfter arch={arch} impact={report.impact} />}
          </div>

          {/* ---------------- F. evidence ---------------- */}
          <div className="biz-grid c2" style={{ gap: 14 }}>
            <div className="biz-card">
              <h3>Why each component is affected</h3>
              {derived.reasons.map((r, i) => (
                <div className="ev-row" key={i}>
                  <div className="ev-head">
                    <b>{r.file.split("/").pop()}</b>
                    <span className="chip grey">{r.domain || "core"}</span>
                    <span className="biz-note">hop {r.hop}</span>
                  </div>
                  <div className="ev-chain">
                    {r.chain.map((c, j) => (
                      <span key={j} style={{ display: "contents" }}>
                        {j > 0 && <span className="ev-arrow">←</span>}
                        <code>{c.split("::").pop()}</code>
                      </span>
                    ))}
                  </div>
                </div>
              ))}
              {derived.reasons.length === 0 && <div className="biz-empty">No other component reaches this code.</div>}
            </div>

            <div className="biz-card">
              <h3>Recommended actions</h3>
              <ul className="action-list">
                {(report.explanation.what_to_do || []).map((t, i) => <li key={i}>{t}</li>)}
              </ul>
              <div className="ins-sep" />
              <h3 style={{ marginTop: 0 }}>Tests to run</h3>
              {report.tests.to_run.length ? (
                <ul className="action-list">
                  {report.tests.to_run.slice(0, 8).map((t, i) => <li key={i}><code>{t}</code></li>)}
                </ul>
              ) : <div className="biz-banner warn">No test reaches this code — add one before merging.</div>}
              {report.broken.length > 0 && (
                <div className="biz-banner bad" style={{ marginTop: 10 }}>
                  {report.broken.length} broken reference{report.broken.length === 1 ? "" : "s"} left behind
                </div>
              )}
              <div style={{ display: "flex", gap: 8, marginTop: 14, flexWrap: "wrap" }}>
                <button className="biz-btn primary" onClick={onGoReports}>Open impact report →</button>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
