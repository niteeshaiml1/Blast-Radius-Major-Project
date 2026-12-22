import { useState } from "react";
import type { Architecture } from "./types";
import GuidedDemo from "./GuidedDemo";

interface Props {
  arch: Architecture;
  onGo: (section: "architecture" | "impact" | "reports" | "health", domain?: string) => void;
  projectId: string;
  onWhatIf?: (file: string) => void;
}

function Kpi({ label, value, sub, tone }: { label: string; value: string | number; sub?: string; tone?: "ok" | "warn" | "bad" }) {
  return (
    <div className="biz-card">
      <div className="kpi">
        <span className="label">{label}</span>
        <span className="value" style={tone === "bad" ? { color: "var(--bad)" } : tone === "warn" ? { color: "var(--warn)" } : undefined}>{value}</span>
        {sub && <span className="sub">{sub}</span>}
      </div>
    </div>
  );
}

export default function Overview({ arch, onGo, projectId }: Props) {
  const [demo, setDemo] = useState(false);
  const o = arch.overview;
  const langLine = Object.entries(o.languages).map(([l, n]) => `${n} ${l}`).join(" Ã‚Â· ");
  const issues = o.cycles + o.broken;

  return (
    <div className="biz-grid" style={{ gap: 20 }}>
      <div className="biz-head">
        <div>
          <h1>{o.name}</h1>
          <p>
            Analysed {o.files} files in {o.analysis_ms} ms Ã‚Â· static analysis only, no code was executed
          </p>
        </div>
        <div className="right">
          <button className="biz-btn" onClick={() => onGo("architecture")}>Explore architecture</button>
          <button className="biz-btn primary" onClick={() => onGo("impact")}>Analyse a change</button>
        </div>
      </div>

      {demo && (
        <GuidedDemo arch={arch} projectId={projectId} onReport={() => onGo("impact")} onExit={() => setDemo(false)} />
      )}

      <div className="biz-grid c4">
        <Kpi label="Files analysed" value={o.files} sub={langLine || undefined} />
        <Kpi label="Business areas" value={o.domains} sub={`${o.modules} modules`} />
        <Kpi label="Dependencies" value={o.links} sub={`${o.confirmed_links} resolved Ã‚Â· ${o.possible_links} name-guessed`} />
        <Kpi label="Architecture issues" value={issues} sub={`${o.cycles} cycles Ã‚Â· ${o.broken} broken references`}
          tone={issues ? "bad" : undefined} />
      </div>

      <div className="biz-card">
        <h3>What this project looks like</h3>
        <p className="summary">{arch.summary}</p>
        <div className="biz-note" style={{ marginTop: 10 }}>
          Generated from the parsed dependency graph Ã¢â‚¬â€ every number above comes from the analysis, not from a template.
        </div>
      </div>

      <div className="biz-grid c3">
        {arch.domains.slice(0, 9).map((d) => (
          <button key={d.id} className="domain-card" onClick={() => onGo("architecture", d.id)}>
            <div className="top">
              <span className="name">{d.name}</span>
              <span className={`chip ${d.dependents > 3 ? "warn" : "grey"}`}>{d.file_count} files</span>
            </div>
            <div className="stats">
              <span>{d.function_count} functions</span>
              <span>{d.dependency_pairs} outgoing</span>
              <span>{d.tests} tests</span>
            </div>
            <div className="mods">
              {d.modules.slice(0, 4).map((m) => <span key={m.id} className="chip grey">{m.name}</span>)}
              {d.modules.length > 4 && <span className="chip grey">+{d.modules.length - 4}</span>}
            </div>
          </button>
        ))}
      </div>

      <div className="biz-grid c2">
        <div className="biz-card">
          <h3>Business capabilities <span className="chip grey" style={{ marginLeft: 6 }}>inferred from names</span></h3>
          {arch.capabilities.length === 0 ? (
            <div className="biz-empty">No verb-like function names were found to suggest capabilities.</div>
          ) : (
            <table className="biz-table">
              <thead><tr><th>Capability</th><th>Code</th><th>Used by</th></tr></thead>
              <tbody>
                {arch.capabilities.slice(0, 7).map((c, i) => (
                  <tr key={i}>
                    <td><b>{c.name}</b></td>
                    <td><code style={{ fontSize: 12 }}>{c.file.split("/").pop()} Ã‚Â· {c.function.split("::").pop()}</code></td>
                    <td>{c.fan_in} callers</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <div className="biz-note" style={{ marginTop: 8 }}>
            Inferred from verb-like function names. Configure <code>domains:</code> in blast.yml for exact mapping.
          </div>
        </div>

        <div className="biz-card">
          <h3>Project health</h3>
          <div className="biz-grid" style={{ gap: 10 }}>
            <div className={`biz-banner ${arch.health.cycles.length ? "warn" : "ok"}`}>
              {arch.health.cycles.length
                ? `${arch.health.cycles.length} circular dependenc${arch.health.cycles.length === 1 ? "y" : "ies"} between modules`
                : "No circular dependencies between modules"}
            </div>
            <div className={`biz-banner ${arch.health.broken.length ? "bad" : "ok"}`}>
              {arch.health.broken.length ? `${arch.health.broken.length} broken references` : "No broken references"}
            </div>
            <div className={`biz-banner ${arch.health.untested.length ? "warn" : "ok"}`}>
              {arch.health.untested.length
                ? `${arch.health.untested.length} widely-used files have no test reaching them`
                : "Every widely-used file is reachable from a test"}
            </div>
            <div className="biz-banner info">
              {arch.external.length} external packages hidden from the business view ({arch.external.slice(0, 3).map((e) => e.name).join(", ") || "none"})
              {arch.external.length > 3 ? "Ã¢â‚¬Â¦" : ""}
            </div>
          </div>
          <div style={{ marginTop: 12 }}>
            <button className="biz-btn sm" onClick={() => onGo("health")}>Open architecture health Ã¢â€ â€™</button>
          </div>
        </div>
      </div>

      <div className="biz-card">
        <h3>Quick actions</h3>
        <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
          <button className="biz-btn" onClick={() => onGo("architecture")}>Browse domains Ã¢â€ â€™ modules Ã¢â€ â€™ files Ã¢â€ â€™ functions</button>
          <button className="biz-btn" onClick={() => onGo("impact")}>Simulate a change and see the ripple</button>
          <button className="biz-btn" onClick={() => onGo("reports")}>Export an impact report</button>
        </div>
      </div>
    </div>
  );
}




