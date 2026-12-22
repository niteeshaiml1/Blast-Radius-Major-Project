import type { Architecture } from "./types";

export default function Health({ arch, onWhatIf }: { arch: Architecture; onWhatIf: (file: string) => void }) {
  const h = arch.health;
  return (
    <div className="biz-grid" style={{ gap: 18 }}>
      <div className="biz-head" style={{ marginBottom: 0 }}>
        <div>
          <h1>Architecture health</h1>
          <p>Technical findings kept separate from the change-impact story, so they do not clutter it.</p>
        </div>
      </div>

      <div className="biz-grid c2">
        <div className="biz-card">
          <h3>Circular dependencies ({h.cycles.length})</h3>
          {h.cycles.length === 0 ? <div className="biz-banner ok">None found.</div> : (
            <div className="biz-tier-list">
              {h.cycles.map((c, i) => (
                <div key={i} className="reason" style={{ borderLeftColor: "var(--warn)" }}>
                  {c.map((f) => f.split("/").pop()).join(" ⇄ ")}
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="biz-card">
          <h3>Broken references ({h.broken.length})</h3>
          {h.broken.length === 0 ? <div className="biz-banner ok">Every import resolves.</div> : (
            <table className="biz-table">
              <tbody>
                {h.broken.map((b, i) => (
                  <tr key={i}><td><code style={{ fontSize: 12 }}>{b.file}</code></td><td>{b.detail}</td></tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        <div className="biz-card">
          <h3>Highest blast-radius files</h3>
          <table className="biz-table">
            <thead><tr><th>File</th><th>Area</th><th>Fan-in</th><th>Blast</th><th /></tr></thead>
            <tbody>
              {h.hotspots.map((x) => (
                <tr key={x.path} className="click" onClick={() => onWhatIf(x.path)}>
                  <td><code style={{ fontSize: 12 }}>{x.path}</code></td>
                  <td>{x.domain}</td>
                  <td>{x.fan_in}</td>
                  <td>{x.blast}</td>
                  <td><button className="biz-btn sm">What if?</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="biz-card">
          <h3>Files with no test coverage</h3>
          {h.untested.length === 0 ? <div className="biz-banner ok">All widely-used files are covered.</div> : (
            <table className="biz-table">
              <thead><tr><th>File</th><th>Area</th><th>Blast</th></tr></thead>
              <tbody>
                {h.untested.map((u) => (
                  <tr key={u.path}><td><code style={{ fontSize: 12 }}>{u.path}</code></td><td>{u.domain}</td><td>{u.blast}</td></tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        <div className="biz-card">
          <h3>Unused / orphan files ({h.orphans.length})</h3>
          {h.orphans.length === 0 ? <div className="biz-banner ok">No orphans.</div> : (
            <div className="biz-note" style={{ lineHeight: 1.9 }}>
              {h.orphans.map((o) => <div key={o}><code style={{ fontSize: 12 }}>{o}</code></div>)}
            </div>
          )}
        </div>

        <div className="biz-card">
          <h3>Architecture rule violations ({h.rules.length})</h3>
          {h.rules.length === 0 ? (
            <div className="biz-banner ok">No rules configured violations. Add rules in <code>blast.yml</code> to enforce layering.</div>
          ) : (
            <table className="biz-table">
              <tbody>
                {h.rules.map((r, i) => (
                  <tr key={i}><td><b>{r.rule}</b><div className="biz-note">{r.source} → {r.target}</div></td></tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </div>
  );
}
