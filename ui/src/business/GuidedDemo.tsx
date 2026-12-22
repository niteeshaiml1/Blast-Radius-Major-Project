import { useMemo, useState } from "react";
import { api } from "../api";
import type { Report } from "../types";
import type { Architecture } from "./types";

interface Props {
  arch: Architecture;
  projectId: string;
  onReport: (r: Report) => void;
  onExit: () => void;
}

type Step = 1 | 2 | 3;

/** Three-step live demo over the real banking sample and the real engine. */
export default function GuidedDemo({ arch, projectId, onReport, onExit }: Props) {
  const [step, setStep] = useState<Step>(1);
  const [file, setFile] = useState<string>("");
  const [op, setOp] = useState("break_reference");
  const [report, setReport] = useState<Report | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const candidates = useMemo(
    () => arch.files.filter((f) => !f.test && f.path.endsWith(".py")).slice(0, 40),
    [arch]);

  const chosen = file || candidates.find((f) => f.blast_size > 0)?.path || candidates[0]?.path || "";

  const run = async () => {
    if (!chosen) { setError("No Python file available in this sample."); return; }
    setBusy(true); setError(null);
    try {
      const r = await api.simulate(projectId, op, chosen);
      setReport(r); onReport(r); setStep(3);
    } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  };

  const restart = () => { setStep(1); setReport(null); setError(null); };

  return (
    <div className="demo">
      <div className="demo-head">
        <span className="demo-kicker">Guided demo · step {step} of 3</span>
        <button className="demo-exit" onClick={onExit}>Exit demo</button>
      </div>

      <div className="demo-progress">
        {[1, 2, 3].map((n) => (
          <span key={n} className={`dp ${step >= n ? "on" : ""}`} />
        ))}
      </div>

      {step === 1 && (
        <div className="demo-body">
          <h3>1 · Understand the project</h3>
          <p className="demo-text">
            <b>{arch.overview.name}</b> is split into {arch.overview.domains} business areas covering{" "}
            {arch.overview.files} files and {arch.overview.functions} functions. All of it was read statically —
            no code was executed.
          </p>
          <div className="demo-domains">
            {arch.domains.slice(0, 6).map((d) => (
              <div key={d.id} className="dd">
                <b>{d.name}</b>
                <span>{d.file_count} files · {d.modules.length} modules</span>
                <span className="dd-out">{d.dependency_pairs} outgoing</span>
              </div>
            ))}
          </div>
          <div className="demo-nav">
            <button className="biz-btn primary" onClick={() => setStep(2)}>Next: simulate a change →</button>
          </div>
        </div>
      )}

      {step === 2 && (
        <div className="demo-body">
          <h3>2 · Simulate a change</h3>
          <p className="demo-text">
            Pick a real file from the sample and a change to imagine. This happens in memory only — the
            files on disk are never modified.
          </p>
          <div className="demo-form">
            <label>
              File
              <select className="biz-select" value={chosen} onChange={(e) => setFile(e.target.value)}>
                {candidates.map((f) => <option key={f.path} value={f.path}>{f.path}</option>)}
              </select>
            </label>
            <label>
              Change
              <select className="biz-select" value={op} onChange={(e) => setOp(e.target.value)}>
                <option value="break_reference">Rename a function its callers import</option>
                <option value="edit">Modify the file</option>
                <option value="remove_dependency">Remove one of its imports</option>
              </select>
            </label>
            <button className="biz-btn primary" disabled={busy || !chosen} onClick={run}>
              {busy ? "Simulating…" : "Run simulation"}
            </button>
          </div>
          {error && <div className="biz-banner bad" style={{ marginTop: 12 }}>{error}</div>}
          <div className="demo-nav">
            <button className="biz-btn" onClick={() => setStep(1)}>← Back</button>
          </div>
        </div>
      )}

      {step === 3 && report && (
        <div className="demo-body">
          <h3>3 · See what could break</h3>
          <div className={`demo-risk ${report.risk.level.toLowerCase()}`}>
            <b>{report.risk.score}</b>
            <span>{report.risk.level} risk</span>
          </div>
          <p className="demo-text">{report.explanation.headline}</p>
          <div className="demo-impact">
            <div><b>{report.impact.direct.length}</b><span>directly affected</span></div>
            <div><b>{report.impact.indirect.length}</b><span>indirectly affected</span></div>
            <div><b>{report.impact.depth}</b><span>hops deep</span></div>
            <div><b>{report.tests.to_run.length}</b><span>tests to run</span></div>
          </div>
          {report.impact.direct.length > 0 && (
            <p className="demo-text muted">
              Direct: {report.impact.direct.slice(0, 4).map((f) => f.split("/").pop()).join(", ")}
            </p>
          )}
          <div className="demo-nav">
            <button className="biz-btn" onClick={() => setStep(2)}>← Back</button>
            <button className="biz-btn" onClick={restart}>Restart demo</button>
            <button className="biz-btn primary" onClick={onExit}>Finish</button>
          </div>
        </div>
      )}
    </div>
  );
}
