import { useEffect, useState } from "react";
import { api } from "../api";
import type { FunctionRow, GraphNode, Report } from "../types";

interface Props { projectId: string; node: GraphNode; report: Report | null; onWhatIf: (files: string[], symbols?: string[]) => void; version: number }

export default function FilePanel({ projectId, node, report, onWhatIf, version }: Props) {
  const [fns, setFns] = useState<FunctionRow[]>([]);
  const [code, setCode] = useState<string | null>(null);
  const [showCode, setShowCode] = useState(false);
  useEffect(() => {
    setFns([]); setCode(null);
    api.functions(projectId, node.id).then(setFns).catch(() => setFns([]));
  }, [projectId, node.id, version]);
  useEffect(() => {
    if (showCode) api.source(projectId, node.id).then(setCode).catch(() => setCode("(could not load)"));
  }, [showCode, projectId, node.id, version]);

  const changedLines = new Set<number>();
  const files = (report?.notes?.files as { path: string; hunks?: [number, number][] }[] | undefined) || [];
  for (const f of files) if (f.path === node.id) for (const [a, b] of f.hunks || []) for (let i = a; i <= b; i++) changedLines.add(i);

  return (
    <>
      <div>
        <h3 style={{ wordBreak: "break-all" }}>{node.label}</h3>
        <div className="path">{node.id}</div>
      </div>
      <div className="row" style={{ flexWrap: "wrap" }}>
        <button className="btn primary" onClick={() => onWhatIf([node.id])}>What if this file changes?</button>
        <button className="btn" onClick={() => setShowCode(!showCode)}>{showCode ? "Hide code" : "View code"}</button>
      </div>
      {node.error && <div className="error-box small">This file could not be parsed: {node.error}</div>}
      <table className="t">
        <tbody>
          <tr><td>Files affected if it changes</td><td><strong>{node.blast_size}</strong></td></tr>
          <tr><td>Used by (fan-in)</td><td>{node.fan_in} file(s)</td></tr>
          <tr><td>Uses (fan-out)</td><td>{node.fan_out} file(s)</td></tr>
          <tr><td>Longest dependency chain below it</td><td>{node.dependency_depth}</td></tr>
          <tr><td>Language · lines</td><td>{node.language} · {node.lines}</td></tr>
          {node.critical && <tr><td>Critical area</td><td>yes (matches a critical pattern)</td></tr>}
          {node.test && <tr><td>Test file</td><td>yes</td></tr>}
        </tbody>
      </table>
      <div className="section"><h4>Functions and classes ({fns.length})</h4>
        {fns.length === 0 && <div className="small muted">None found.</div>}
        <ul className="list">
          {fns.map((f) => (
            <li key={f.id} className="row">
              <span className="grow ellipsis" title={`${f.kind}, lines ${f.line}-${f.end}`}><code>{f.name}</code> <span className="tiny muted">{f.kind} · line {f.line}</span></span>
              <span className="tiny muted" title="functions that call it / other files">{f.callers}↩ {f.caller_files}📄</span>
              <button className="btn small" onClick={() => onWhatIf([], [f.id])}>What if?</button>
            </li>
          ))}
        </ul>
      </div>
      {showCode && (
        <div className="code" aria-label="Source code">
          {(code ?? "Loading…").split("\n").map((l, i) => (
            <div key={i} className={changedLines.has(i + 1) ? "hl" : undefined}><span className="ln">{i + 1}</span>{l}</div>
          ))}
        </div>
      )}
    </>
  );
}
