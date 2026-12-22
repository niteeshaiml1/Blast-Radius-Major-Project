import { useEffect, useState } from "react";
import { api } from "./api";
import { Modal, Spinner } from "./ui";

interface Props { projectId: string; onClose: () => void; onSaved: () => void }

const WEIGHT_HELP: Record<string, string> = {
  direct_ratio: "Files that use the changed code directly", transitive_ratio: "All files reached by the ripple",
  fan_in: "How many files import the changed file", fan_out: "How many files the changed file imports",
  depth: "Length of the longest chain", centrality: "How connected the changed file is", cycle: "Changed file is in a circular dependency",
  symbol_ratio: "Share of functions affected", criticality: "Critical code (auth, payment…) changed or affected",
  broken_refs: "Broken imports / syntax errors left behind", untested: "No test reaches the change", churn: "File changed and bug-fixed often lately (git)",
};

type Rule = { name?: string; from: string; to: string };

export default function Settings({ projectId, onClose, onSaved }: Props) {
  const [tab, setTab] = useState<"simple" | "yaml">("simple");
  const [v, setV] = useState<Record<string, any> | null>(null);
  const [yaml, setYaml] = useState("");
  const [meta, setMeta] = useState({ can_save: false, on_disk: false });
  const [toDisk, setToDisk] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.config(projectId).then((c) => { setV(c.values); setYaml(c.yaml); setMeta({ can_save: c.can_save, on_disk: c.on_disk }); setToDisk(c.on_disk); });
  }, [projectId]);

  const set = (path: string[], value: unknown) => setV((old) => {
    const next = structuredClone(old!);
    let cur: any = next;
    for (const k of path.slice(0, -1)) cur = cur[k];
    cur[path[path.length - 1]] = value;
    return next;
  });

  const save = async () => {
    setBusy(true); setError(null);
    try {
      await api.saveConfig(projectId, tab === "yaml" ? { yaml, save_to_disk: toDisk } : { values: v!, save_to_disk: toDisk });
      onSaved(); onClose();
    } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  };

  const footer = (
    <>
      {error && <span className="error-box small grow">{error}</span>}
      {meta.can_save && <label className="row small"><input type="checkbox" checked={toDisk} onChange={(e) => setToDisk(e.target.checked)} />Save to blast.yml in the project</label>}
      <button className="btn" onClick={onClose}>Cancel</button>
      <button className="btn primary" onClick={save} disabled={busy || !v}>{busy ? <Spinner /> : "Apply"}</button>
    </>
  );

  return (
    <Modal title="Settings" onClose={onClose} footer={footer}>
      <div className="tabs" style={{ padding: 0 }}>
        <button className={"tab" + (tab === "simple" ? " on" : "")} onClick={() => setTab("simple")}>Simple</button>
        <button className={"tab" + (tab === "yaml" ? " on" : "")} onClick={() => setTab("yaml")}>blast.yml</button>
      </div>
      {!v && <Spinner />}
      {v && tab === "simple" && (
        <>
          <div className="col">
            <h4>Risk levels</h4>
            <div className="small muted">A score at or above a limit gets that level.</div>
            <div className="row">
              {(["moderate", "high", "critical"] as const).map((k) => (
                <label key={k} className="col grow small" style={{ gap: 4 }}>{k[0].toUpperCase() + k.slice(1)} from
                  <input className="input" type="number" min={0} max={100} value={v.thresholds[k]} onChange={(e) => set(["thresholds", k], Number(e.target.value))} /></label>
              ))}
              <label className="col grow small" style={{ gap: 4 }}>CI fails at
                <select className="input" value={v.fail_on} onChange={(e) => set(["fail_on"], e.target.value)}>
                  {["low", "moderate", "high", "critical", "none"].map((x) => <option key={x}>{x}</option>)}
                </select></label>
            </div>
          </div>
          <div className="col">
            <h4>Critical areas</h4>
            <input className="input" value={(v.critical_patterns || []).join(", ")}
              onChange={(e) => set(["critical_patterns"], e.target.value.split(",").map((s) => s.trim()).filter(Boolean))} />
            <div className="small muted">A file or function whose name contains one of these words raises the risk when it changes.</div>
          </div>
          <div className="col">
            <h4>How much each signal counts</h4>
            {Object.keys(v.weights).map((k) => (
              <div key={k} className="field">
                <span title={k}>{WEIGHT_HELP[k] || k}</span>
                <input type="range" min={0} max={6} step={0.5} value={v.weights[k]} onChange={(e) => set(["weights", k], Number(e.target.value))} aria-label={k} />
                <span className="mono">{v.weights[k]}</span>
              </div>
            ))}
          </div>
          <div className="col">
            <h4>Architecture rules</h4>
            <div className="small muted">Report a problem when code in the first folder depends on code in the second. Patterns like <code>src/ui/**</code>.</div>
            {(v.rules as Rule[]).map((r, i) => (
              <div key={i} className="row">
                <input className="input" placeholder="name (optional)" value={r.name || ""} onChange={(e) => set(["rules", String(i), "name"], e.target.value)} />
                <input className="input" placeholder="from, e.g. src/ui/**" value={r.from} onChange={(e) => set(["rules", String(i), "from"], e.target.value)} />
                <span>must not use</span>
                <input className="input" placeholder="to, e.g. src/db/**" value={r.to} onChange={(e) => set(["rules", String(i), "to"], e.target.value)} />
                <button className="btn ghost" aria-label="Remove rule" onClick={() => set(["rules"], (v.rules as Rule[]).filter((_, j) => j !== i))}>✕</button>
              </div>
            ))}
            <button className="btn small" style={{ alignSelf: "flex-start" }} onClick={() => set(["rules"], [...v.rules, { name: "", from: "", to: "" }])}>+ Add rule</button>
          </div>
          <div className="col">
            <h4>Explanations</h4>
            <div className="row">
              <label className="col grow small" style={{ gap: 4 }}>Writer
                <select className="input" value={v.ai.provider} onChange={(e) => set(["ai", "provider"], e.target.value)}>
                  <option value="none">Built-in (free, offline)</option>
                  <option value="ollama">Ollama on this computer (free)</option>
                  <option value="openai">OpenAI-compatible server</option>
                  <option value="anthropic">Claude (Anthropic API key)</option>
                </select></label>
              {v.ai.provider !== "none" && <>
                <label className="col grow small" style={{ gap: 4 }}>Model
                  <input className="input" value={v.ai.model} placeholder={v.ai.provider === "ollama" ? "llama3.2" : ""} onChange={(e) => set(["ai", "model"], e.target.value)} /></label>
                {v.ai.provider !== "anthropic" && <label className="col grow small" style={{ gap: 4 }}>Server URL
                  <input className="input" value={v.ai.base_url} placeholder={v.ai.provider === "ollama" ? "http://localhost:11434" : "https://…/v1"} onChange={(e) => set(["ai", "base_url"], e.target.value)} /></label>}
                {v.ai.provider !== "ollama" && <label className="col grow small" style={{ gap: 4 }}>Key variable
                  <input className="input" value={v.ai.api_key_env} placeholder={v.ai.provider === "anthropic" ? "ANTHROPIC_API_KEY" : "OPENAI_API_KEY"} onChange={(e) => set(["ai", "api_key_env"], e.target.value)} /></label>}
              </>}
            </div>
            <div className="small muted">Only facts (file names, counts, scores) are sent, never your code. Keys stay in environment variables. If the writer fails, the built-in text is used.</div>
          </div>
        </>
      )}
      {tab === "yaml" && <textarea className="input" value={yaml} onChange={(e) => setYaml(e.target.value)} spellCheck={false} aria-label="blast.yml" />}
    </Modal>
  );
}
