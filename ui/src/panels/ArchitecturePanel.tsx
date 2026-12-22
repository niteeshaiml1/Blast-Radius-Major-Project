import type { GraphData } from "../types";
import { short } from "../ui";

interface Props { data: GraphData; onPick: (file: string) => void; onWhatIf: (file: string) => void }

export default function ArchitecturePanel({ data, onPick, onWhatIf }: Props) {
  const s = data.stats;
  const stat = (n: number | string, label: string) => (
    <div className="card pad" style={{ padding: 10, boxShadow: "none" }}><div style={{ fontSize: 20, fontWeight: 700 }}>{n}</div><div className="tiny muted">{label}</div></div>
  );
  return (
    <>
      <div className="grid3" style={{ gridTemplateColumns: "repeat(3, 1fr)", gap: 8 }}>
        {stat(s.files, "files")}{stat(s.edges, "dependency links")}{stat(s.cycles, "circular groups")}
        {stat(s.max_blast, "largest blast radius")}{stat(s.max_dependency_depth, "deepest chain")}{stat(data.analysis_ms + " ms", "analysis time")}
      </div>
      <div className="small muted">
        Languages: {Object.entries(data.languages).map(([k, v]) => `${k} (${v})`).join(", ")} · parser: {data.engines.join(", ")}
      </div>

      <div className="section"><h4>Riskiest files to change</h4>
        <table className="t"><thead><tr><th>File</th><th title="files affected if it changes">Blast</th><th title="files that import it">Used by</th><th /></tr></thead>
          <tbody>{data.hotspots.map((h) => (
            <tr key={h.file}>
              <td className="click" style={{ cursor: "pointer" }} onClick={() => onPick(h.file)} title={h.file}>{short(h.file)}<div className="path">{h.file}</div></td>
              <td>{h.blast_size}</td><td>{h.fan_in}</td>
              <td><button className="btn small" onClick={() => onWhatIf(h.file)}>What if?</button></td>
            </tr>))}
          </tbody></table>
        {!data.hotspots.length && <div className="small muted">No file depends on another one yet.</div>}
      </div>

      <div className="section"><h4>Circular dependencies ({data.cycles.length})</h4>
        {data.cycles.length ? data.cycles.slice(0, 15).map((c, i) => (
          <div key={i} className="small" style={{ marginBottom: 4 }}>🔁 {c.map((f, j) => <span key={f}>{j > 0 && " ↔ "}<a href="#" onClick={(e) => { e.preventDefault(); onPick(f); }}>{short(f)}</a></span>)}</div>
        )) : <div className="small muted">None. Good.</div>}
      </div>

      <div className="section"><h4>Architecture rules ({data.rule_violations.length} broken)</h4>
        {data.rule_violations.length ? data.rule_violations.slice(0, 30).map((v, i) => (
          <div key={i} className="small">⚠️ {v.rule}: <code>{short(v.source)}</code> → <code>{short(v.target)}</code></div>
        )) : <div className="small muted">No rule is broken. Add rules like "ui/** must not depend on db/**" in Settings.</div>}
      </div>

      <div className="section"><h4>Broken references ({data.broken_references.length})</h4>
        {data.broken_references.length ? data.broken_references.slice(0, 30).map((b, i) => (
          <div key={i} className="error-box small" style={{ marginBottom: 6 }}><code>{b.file}</code> line {b.line}: {b.detail}</div>
        )) : <div className="small muted">None found.</div>}
      </div>

      {data.errors.length > 0 && <div className="section"><h4>Files that could not be read ({data.errors.length})</h4>
        {data.errors.slice(0, 30).map((e) => <div key={e.file} className="small"><a href="#" onClick={(ev) => { ev.preventDefault(); onPick(e.file); }}>{e.file}</a>: <span className="muted">{e.error}</span></div>)}
      </div>}

      <div className="section"><h4>What static analysis cannot see</h4>
        <ul className="bullets small muted">{data.limitations.map((l, i) => <li key={i}>{l}</li>)}</ul>
      </div>
    </>
  );
}
