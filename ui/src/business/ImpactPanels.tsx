import { useEffect, useMemo, useState } from "react";
import type { Impact } from "../types";
import type { Architecture } from "./types";

const short = (p: string) => (p.includes("::") ? p.split("::").pop()! : p.split("/").pop()!);

/* ------------------------------------------------------------------ ripple flow */
export function RippleTimeline({ impact, onSelectFile, domainOf }: {
  impact: Impact; onSelectFile?: (f: string) => void; domainOf?: (f: string) => string | undefined;
}) {
  const groups = useMemo(() => {
    const m = new Map<number, string[]>();
    for (const [f, h] of Object.entries(impact.hops)) {
      const k = Number(h);
      m.set(k, [...(m.get(k) || []), f]);
    }
    return [...m.entries()].sort((a, b) => a[0] - b[0]);
  }, [impact]);

  const max = impact.depth;
  const [step, setStep] = useState(max || 1);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(900);

  useEffect(() => { setStep(0); setPlaying(false); }, [impact]);
  useEffect(() => {
    if (!playing) return;
    const t = window.setInterval(() => {
      setStep((s) => { if (s >= max) { setPlaying(false); return s; } return s + 1; });
    }, speed);
    return () => window.clearInterval(t);
  }, [playing, speed, max]);

  const card = (hop: number, files: string[], title: string, tone: string) => (
    <div className={`rf-col${hop <= step ? " on" : ""}`} key={hop}>
      <div className="rf-head">
        <span className={`rf-hop ${tone}`}>{hop}</span>
        <div>
          <div className="rf-title">{title}</div>
          <div className="rf-count">{files.length} file{files.length === 1 ? "" : "s"}</div>
        </div>
      </div>
      <div className="rf-list">
        {files.slice(0, 7).map((f) => (
          <button key={f} className={`rf-item ${tone}`} onClick={() => onSelectFile?.(f)}>
            <span className="rf-name">{short(f)}</span>
            {domainOf?.(f) && <span className="rf-domain">{domainOf(f)}</span>}
          </button>
        ))}
        {files.length > 7 && <div className="rf-more">+{files.length - 7} more</div>}
      </div>
    </div>
  );

  return (
    <div>
      <div className="rf-controls">
        <button className="biz-btn sm primary" onClick={() => { if (step >= max) setStep(0); setPlaying(!playing); }}>
          {playing ? "Pause" : "Play ripple"}
        </button>
        <button className="biz-btn sm" onClick={() => setStep((s) => Math.min(max, s + 1))}>Step</button>
        <button className="biz-btn sm" onClick={() => { setPlaying(false); setStep(max); }}>Show all</button>
        <button className="biz-btn sm" onClick={() => { setPlaying(false); setStep(0); }}>Reset</button>
        <span className="rf-progress">hop {step} of {max}</span>
        <input className="range" type="range" min={300} max={2000} step={100} value={speed}
          onChange={(e) => setSpeed(Number(e.target.value))} style={{ width: 96 }} aria-label="Ripple speed" />
      </div>

      <div className="rf-track">
        <div className="rf-col changed on">
          <div className="rf-head">
            <span className="rf-hop changed">0</span>
            <div>
              <div className="rf-title">Changed</div>
              <div className="rf-count">{impact.changed.length} file{impact.changed.length === 1 ? "" : "s"}</div>
            </div>
          </div>
          <div className="rf-list">
            {impact.changed.map((f) => (
              <div key={f} className="rf-item changed"><span className="rf-name">{short(f)}</span></div>
            ))}
          </div>
        </div>
        {groups.length === 0 && <div className="rf-empty">No other component reaches this code — the change is contained.</div>}
        {groups.map(([hop, files]) =>
          card(hop, files, hop === 1 ? "Direct impact" : hop === 2 ? "Indirect impact" : "Extended impact",
            hop === 1 ? "direct" : "indirect"))}
      </div>
    </div>
  );
}
/* ------------------------------------------------------------------ heatmap */
export function ImpactHeatmap({ arch, impact, onWhatIf }: { arch: Architecture; impact: Impact; onWhatIf: (f: string) => void }) {
  const total = Math.max(arch.overview.files, 1);
  const direct = new Set(impact.direct);
  const indirect = new Set(impact.indirect);
  const changed = new Set(impact.changed);
  const [picked, setPicked] = useState<string | null>(null);

  const rows = arch.domains.map((d) => {
    const files = d.modules.flatMap((m) => m.files);
    const dDirect = files.filter((f) => direct.has(f)).length;
    const dIndirect = files.filter((f) => indirect.has(f)).length;
    const dChanged = files.filter((f) => changed.has(f)).length;
    return { ...d, files, dDirect, dIndirect, dChanged,
      cls: dChanged ? "changed" : dDirect ? "direct" : dIndirect ? "indirect" : "" };
  });

  const selected = rows.find((r) => r.id === picked);

  return (
    <div>
      <div className="heat">
        {rows.map((r) => (
          <button key={r.id} className={`tile ${r.cls}`} title={`${r.name}: ${r.file_count} files`}
            style={{ gridColumn: `span ${Math.max(1, Math.min(12, Math.round(r.file_count / total * 12)))}` }}
            onClick={() => setPicked(r.id === picked ? null : r.id)}>
            <span className="t-name">{r.name}</span>
            <span className="t-sub">{r.file_count} files{r.dDirect ? ` Â· ${r.dDirect} direct` : r.dIndirect ? ` Â· ${r.dIndirect} indirect` : ""}</span>
          </button>
        ))}
      </div>
      <div className="controls" style={{ marginTop: 10 }}>
        <span className="chip grey">not affected</span>
        <span className="chip warn">indirect</span>
        <span className="chip bad">direct</span>
        <span className="chip">changed</span>
      </div>
      {selected && (
        <div style={{ marginTop: 12 }}>
          <h3 style={{ fontSize: 13.5, marginBottom: 8 }}>{selected.name} â€” affected files</h3>
          <table className="biz-table">
            <tbody>
              {selected.files.filter((f) => changed.has(f) || direct.has(f) || indirect.has(f)).map((f) => (
                <tr key={f} className="click" onClick={() => onWhatIf(f)}>
                  <td><code style={{ fontSize: 12 }}>{f}</code></td>
                  <td>{changed.has(f) ? "changed" : direct.has(f) ? "direct" : "indirect"}</td>
                  <td>hop {impact.hops[f] ?? 0}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ dependency paths */
export function PathViewer({ impact }: { impact: Impact }) {
  const files = useMemo(
    () => [...impact.direct, ...impact.indirect].filter((f) => impact.paths[f]).slice(0, 40),
    [impact]);
  const [sel, setSel] = useState<string | null>(files[0] || null);
  useEffect(() => { setSel(files[0] || null); }, [impact, files]);

  const chain = sel ? impact.paths[sel] : [];

  return (
    <div>
      <select className="biz-select" value={sel || ""} onChange={(e) => setSel(e.target.value)} aria-label="Choose an affected file">
        {files.map((f) => <option key={f} value={f}>{f}</option>)}
        {files.length === 0 && <option value="">no affected file</option>}
      </select>
      <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap", marginTop: 14 }}>
        {chain.map((node, i) => (
          <span key={i} style={{ display: "contents" }}>
            {i > 0 && <span style={{ color: "var(--neon)", fontSize: 16 }}>â†’</span>}
            <span className="chip" style={i === 0 ? { background: "rgba(248,113,113,.18)", color: "var(--bad)", borderColor: "rgba(248,113,113,.5)" }
              : i === chain.length - 1 ? { background: "rgba(34,211,238,.18)", color: "var(--neon)" } : undefined}>
              {short(node)}
            </span>
          </span>
        ))}
      </div>
      <div className="biz-note" style={{ marginTop: 10 }}>
        Read right to left: {chain.length ? short(chain[chain.length - 1]) : "â€”"} is the changed code; each arrow is a
        resolved import or call. {sel && <>Depth {impact.hops[sel] ?? 0}.</>}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ before / after */
export function BeforeAfter({ arch, impact }: { arch: Architecture; impact: Impact }) {
  const direct = new Set(impact.direct);
  const indirect = new Set(impact.indirect);
  const changed = new Set(impact.changed);

  const card = (d: Architecture["domains"][number]) => {
    const files = d.modules.flatMap((m) => m.files);
    const c = files.filter((f) => changed.has(f)).length;
    const di = files.filter((f) => direct.has(f)).length;
    const ind = files.filter((f) => indirect.has(f)).length;
    const tone = c ? "var(--neon)" : di ? "var(--bad)" : ind ? "var(--warn)" : "var(--line-2)";
    return (
      <div key={d.id} style={{
        border: `1px solid ${tone}`, borderRadius: 10, padding: "9px 11px", marginBottom: 6,
        background: c ? "rgba(34,211,238,.08)" : di ? "rgba(248,113,113,.08)" : ind ? "rgba(251,191,36,.07)" : "rgba(255,255,255,.02)",
      }}>
        <div style={{ fontWeight: 650, fontSize: 13 }}>{d.name}</div>
        <div className="biz-note">{d.file_count} files Â· {d.function_count} functions</div>
      </div>
    );
  };

  return (
    <div className="biz-grid c2">
      <div>
        <h3 style={{ fontSize: 13, marginBottom: 8, color: "var(--ink-2)" }}>BEFORE</h3>
        {arch.domains.map(card)}
      </div>
      <div>
        <h3 style={{ fontSize: 13, marginBottom: 8, color: "var(--ink-2)" }}>AFTER â€” predicted impact</h3>
        {arch.domains.map(card)}
        <div className="biz-note" style={{ marginTop: 8 }}>
          Dependency-based prediction, not proof of runtime failure. Grey = unaffected, amber = indirect, red = direct,
          cyan = the component being changed.
        </div>
      </div>
    </div>
  );
}



