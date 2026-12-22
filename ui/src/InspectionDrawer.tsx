import { useEffect, useState } from "react";
import { api } from "./api";
import type { CallGraphResult, FunctionRow, GraphNode, SearchItem } from "./types";
import { short } from "./ui";

interface Props {
  projectId: string; target: SearchItem; node?: GraphNode; onClose: () => void;
  onWhatIf: (files: string[], symbols?: string[]) => void; onNavigate: (item: SearchItem) => void;
}

export default function InspectionDrawer({ projectId, target, node, onClose, onWhatIf, onNavigate }: Props) {
  const [fns, setFns] = useState<FunctionRow[]>([]);
  const [cg, setCg] = useState<CallGraphResult | null>(null);

  useEffect(() => {
    setFns([]); setCg(null);
    api.functions(projectId, target.file).then(setFns).catch(() => setFns([]));
    const call = target.kind === "file" ? { file: target.file } : { symbol: target.id };
    api.callGraph(projectId, call).then(setCg).catch(() => setCg(null));
  }, [projectId, target]);

  const goTo = (id: string, kind: "file" | "function") => onNavigate({ id, kind, label: short(id), qualname: kind === "function" ? id.split("::").pop()! : null, file: id.includes("::") ? id.split("::")[0] : id, line: 0 });

  return (
    <div className="drawer card" role="complementary" aria-label="Inspection drawer">
      <div className="drawer-head">
        <div className="grow" style={{ minWidth: 0 }}>
          <div className="row"><span className="tiny muted">{target.kind}</span></div>
          <strong className="ellipsis" style={{ display: "block" }}>{target.qualname || target.label}</strong>
          <div className="path ellipsis">{target.file}</div>
        </div>
        <button className="btn ghost" onClick={onClose} aria-label="Close">✕</button>
      </div>
      <div className="drawer-body">
        <button className="btn primary" onClick={() => (target.kind === "file" ? onWhatIf([target.file]) : onWhatIf([], [target.id]))}>
          What if this changes?
        </button>

        {node && (
          <table className="t">
            <tbody>
              <tr><td>Files affected if it changes</td><td><strong>{node.blast_size}</strong></td></tr>
              <tr><td>Used by (fan-in)</td><td>{node.fan_in} file(s)</td></tr>
              <tr><td>Uses (fan-out)</td><td>{node.fan_out} file(s)</td></tr>
              <tr><td>Dependency depth</td><td>{node.dependency_depth}</td></tr>
              <tr><td>Language · lines</td><td>{node.language} · {node.lines}</td></tr>
              {node.critical && <tr><td>Critical area</td><td>yes</td></tr>}
            </tbody>
          </table>
        )}

        <div className="section">
          <h4>Call graph — direct only</h4>
          {!cg && <div className="small muted">Loading…</div>}
          {cg && (
            <>
              <div className="tiny muted" style={{ marginBottom: 4 }}>Upstream callers (fan-in) · {cg.upstream.length}</div>
              <ul className="list">
                {cg.upstream.map((u) => (
                  <li key={u.id} className="row click" onClick={() => goTo(u.id, u.kind)} title={u.file}>
                    <span className="ellipsis grow">{u.label}</span>
                  </li>
                ))}
                {!cg.upstream.length && <li className="small muted">Nothing calls into this.</li>}
              </ul>
              <div className="tiny muted" style={{ margin: "8px 0 4px" }}>Downstream callees (fan-out) · {cg.downstream.length}</div>
              <ul className="list">
                {cg.downstream.map((d) => (
                  <li key={d.id} className="row click" onClick={() => goTo(d.id, d.kind)} title={d.file}>
                    <span className="ellipsis grow">{d.label}</span>
                  </li>
                ))}
                {!cg.downstream.length && <li className="small muted">Depends on nothing else in this project.</li>}
              </ul>
            </>
          )}
        </div>

        <div className="section">
          <h4>Functions and classes ({fns.length})</h4>
          <ul className="list">
            {fns.map((f) => (
              <li key={f.id} className="row">
                <span className="grow ellipsis" title={`${f.kind}, lines ${f.line}-${f.end}`}><code>{f.name}</code> <span className="tiny muted">{f.kind} · line {f.line}</span></span>
                <button className="btn small" onClick={() => onWhatIf([], [f.id])}>What if?</button>
              </li>
            ))}
            {!fns.length && <li className="small muted">None found.</li>}
          </ul>
        </div>
      </div>
    </div>
  );
}
