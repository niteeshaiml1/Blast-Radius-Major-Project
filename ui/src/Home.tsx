import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "./api";
import type { ProjectInfo } from "./types";
import { pickFolder as pickLocalFolder, pickerSupported, watchPicked } from "./picker";

interface Props {
  health: { version: string; tree_sitter: boolean } | null;
  onOpen: (id: string) => void;
}

type Busy = null | { step: string; detail?: string };

const GITHUB_RE = /^https?:\/\/github\.com\/[\w.-]+\/[\w.-]+\/?(?:\.git)?(?:\/tree\/[\w./-]+)?$/i;

function relative(ts?: number) {
  if (!ts) return "";
  const s = Math.max(0, Date.now() / 1000 - ts);
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  return new Date(ts * 1000).toLocaleDateString();
}

export default function Home({ health, onOpen }: Props) {
  const [url, setUrl] = useState("");
  const [busy, setBusy] = useState<Busy>(null);
  const [error, setError] = useState<string | null>(null);
  const [projects, setProjects] = useState<ProjectInfo[]>([]);
  const [folder, setFolder] = useState("");
  const [showFolder, setShowFolder] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  const loadRecent = () => api.projects().then((p) => setProjects(p.slice(0, 6))).catch(() => {});
  useEffect(() => { loadRecent(); }, []);

  const canSubmit = GITHUB_RE.test(url.trim());

  const analyse = async () => {
    const clean = url.trim();
    if (!clean) { setError("Paste a GitHub repository URL first."); return; }
    if (!GITHUB_RE.test(clean)) {
      setError("That does not look like a GitHub repository. Use https://github.com/owner/repo");
      return;
    }
    setError(null);
    setBusy({ step: "Connecting to GitHub…" });
    try {
      setBusy({ step: "Downloading repository…", detail: "Public repositories are fetched as an archive." });
      const p = await api.create({ source: "github", url: clean });
      setBusy({ step: "Analysing code…", detail: `${p.files ?? 0} files` });
      onOpen(p.id);
    } catch (e) {
      setError((e as Error).message);
      setBusy(null);
    }
  };

  const openFolder = async (path: string) => {
    const clean = path.trim();
    if (!clean) { setError("Enter the full path of the project folder."); return; }
    setError(null);
    setBusy({ step: "Analysing folder…", detail: clean });
    try {
      const p = await api.create({ source: "folder", path: clean });
      onOpen(p.id);
    } catch (e) {
      setError((e as Error).message);
      setBusy(null);
    }
  };

  const pickFolder = async () => {
    setError(null);
    if (!pickerSupported()) {
      setShowFolder(true);
      setError("This browser cannot open a folder directly. Paste the absolute path instead.");
      return;
    }
    setBusy({ step: "Reading folder…", detail: "Nothing leaves your computer." });
    try {
      const picked = await pickLocalFolder();
      setBusy({ step: "Analysing folder…", detail: picked.name });
      const p = await api.create({ source: "files", name: picked.name, files: picked.files });
      // keep the folder live: poll for saves in the browser and push them to the existing endpoint
      watchPicked(p.id, picked.dir, picked.entries, (changes) => api.changes(p.id, changes).then(() => {}));
      onOpen(p.id);
    } catch (e) {
      const msg = (e as Error).message || String(e);
      setBusy(null);
      if (/abort/i.test(msg)) return; // user cancelled the picker
      setError(msg);
    }
  };

  const uploadZip = async (file: File) => {
    setError(null);
    setBusy({ step: "Uploading archive…", detail: file.name });
    try {
      const p = await api.uploadZip(file);
      onOpen(p.id);
    } catch (e) {
      setError((e as Error).message);
      setBusy(null);
    }
  };

  const demo = async () => {
    setError(null);
    setBusy({ step: "Loading the banking demo…" });
    try {
      const p = await api.create({ source: "sample", sample: "bank_demo" });
      onOpen(p.id);
    } catch (e) {
      setError((e as Error).message);
      setBusy(null);
    }
  };

  const recent = useMemo(() => projects.filter((p) => p.kind !== "sample"), [projects]);

  return (
    <div className="home-wrap">
      <section className="hero">
        <p className="eyebrow">Blast Radius</p>
        <h1>Understand your code before you change it.</h1>
        <p className="lede">Connect your repository. Discover its architecture. See what a code change could affect.</p>

        <div className="connect">
          <div className={`url-field${error ? " has-error" : ""}`}>
            <svg viewBox="0 0 16 16" className="gh" aria-hidden="true">
              <path fill="currentColor" d="M8 0C3.58 0 0 3.58 0 8a8 8 0 0 0 5.47 7.59c.4.07.55-.17.55-.38v-1.34c-2.23.48-2.7-1.07-2.7-1.07-.36-.93-.89-1.18-.89-1.18-.73-.5.05-.49.05-.49.8.06 1.23.83 1.23.83.72 1.23 1.88.87 2.34.67.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82a7.6 7.6 0 0 1 4 0c1.53-1.03 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.28.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48v2.2c0 .21.15.46.55.38A8 8 0 0 0 16 8c0-4.42-3.58-8-8-8Z" />
            </svg>
            <input value={url} placeholder="https://github.com/username/repository" spellCheck={false}
              onChange={(e) => { setUrl(e.target.value); setError(null); }}
              onKeyDown={(e) => e.key === "Enter" && analyse()}
              aria-label="GitHub repository URL" disabled={!!busy} />
          </div>
          <button className="connect-btn" onClick={analyse} disabled={!!busy || !canSubmit}>
            {busy ? "Working…" : "Analyze repository"}
          </button>
        </div>

        {error && <div className="alert"><span>{error}</span><button onClick={() => setError(null)}>dismiss</button></div>}
        {busy && (
          <div className="progress">
            <span className="spinner-line" />
            <div>
              <b>{busy.step}</b>
              {busy.detail && <span className="muted"> · {busy.detail}</span>}
            </div>
          </div>
        )}

        <p className="privacy">Runs on your computer. Source code is never uploaded or executed.</p>
      </section>

      <section className="alternatives">
        <button className="alt" onClick={pickFolder} disabled={!!busy}>
          <span className="alt-title">Open local folder</span>
          <span className="alt-sub">Analyse a project on this computer and monitor it while you code</span>
        </button>
        <button className="alt" onClick={() => fileRef.current?.click()} disabled={!!busy}>
          <span className="alt-title">Upload ZIP</span>
          <span className="alt-sub">Snapshot a repository without connecting anything</span>
        </button>
        <input ref={fileRef} type="file" accept=".zip" hidden
          onChange={(e) => { const f = e.target.files?.[0]; if (f) uploadZip(f); e.target.value = ""; }} />
      </section>

      {showFolder && (
        <section className="folder-row">
          <input className="biz-input" placeholder="C:\path\to\your\project" value={folder}
            onChange={(e) => setFolder(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && openFolder(folder)} autoFocus />
          <button className="biz-btn primary" onClick={() => openFolder(folder)}>Analyse</button>
        </section>
      )}

      <section className="demo-row">
        <button className="demo-btn" onClick={demo} disabled={!!busy}>Try interactive demo</button>
        <span className="muted">A banking sample analysed by the real engine — 18 files, no setup.</span>
      </section>

      {recent.length > 0 && (
        <section className="recent">
          <h2>Recent projects</h2>
          <ul>
            {recent.map((p) => (
              <li key={p.id}>
                <button onClick={() => onOpen(p.id)}>
                  <span className="r-name">{p.name}</span>
                  <span className="r-meta">{p.kind} · {p.files ?? "?"} files · {relative(p.opened)}</span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}

      <footer className="home-foot">
        {health ? `Blast Radius ${health.version}` : "Blast Radius"} · {health?.tree_sitter ? "tree-sitter available" : "regex fallback"}
        · local-only server
      </footer>
    </div>
  );
}
