// Browser folder picker (Chrome/Edge). Reads source files in the browser and keeps polling them so saves
// still show up live even when the server cannot see the folder (for example a hosted demo).
const EXT = /\.(py|js|jsx|mjs|cjs|ts|tsx|mts|cts|java|go)$/i;
const SUPPORT = new Set(["tsconfig.json", "jsconfig.json", "go.mod", "package.json", "blast.yml", ".gitignore"]);
const SKIP = new Set(["node_modules", ".git", ".venv", "venv", "env", "__pycache__", "dist", "build", "out", "target", ".next", "coverage", "vendor", ".idea", ".vscode"]);

type Entry = { handle: FileSystemFileHandle; modified: number; size: number };
export const pickerSupported = () => "showDirectoryPicker" in window;

let watched: { projectId: string; entries: Map<string, Entry>; dir: FileSystemDirectoryHandle; timer?: number } | null = null;

async function walk(dir: FileSystemDirectoryHandle, prefix: string, out: Map<string, FileSystemFileHandle>) {
  for await (const h of (dir as any).values()) {
    if (h.kind === "directory") {
      if (!SKIP.has(h.name) && !h.name.startsWith(".")) await walk(h, prefix + h.name + "/", out);
    } else if (EXT.test(h.name) || SUPPORT.has(h.name)) {
      out.set(prefix + h.name, h);
    }
    if (out.size > 5000) throw new Error("More than 5,000 files. Choose a single project folder.");
  }
}

export async function pickFolder(): Promise<{ name: string; files: Record<string, string>; dir: FileSystemDirectoryHandle; entries: Map<string, Entry> }> {
  // @ts-expect-error: not in every TS DOM lib yet
  const dir: FileSystemDirectoryHandle = await window.showDirectoryPicker({ mode: "read" });
  const handles = new Map<string, FileSystemFileHandle>();
  await walk(dir, "", handles);
  const files: Record<string, string> = {};
  const entries = new Map<string, Entry>();
  for (const [p, h] of handles) {
    const f = await h.getFile();
    if (f.size > 1_500_000) continue;
    files[p] = await f.text();
    entries.set(p, { handle: h, modified: f.lastModified, size: f.size });
  }
  return { name: dir.name, files, dir, entries };
}

export function watchPicked(projectId: string, dir: FileSystemDirectoryHandle, entries: Map<string, Entry>,
  send: (changes: Record<string, string | null>) => Promise<void>) {
  stopWatching();
  watched = { projectId, dir, entries };
  let busy = false;
  watched.timer = window.setInterval(async () => {
    if (busy || !watched) return;
    busy = true;
    try {
      const fresh = new Map<string, FileSystemFileHandle>();
      await walk(dir, "", fresh);
      const changes: Record<string, string | null> = {};
      for (const [p, h] of fresh) {
        const f = await h.getFile();
        const old = entries.get(p);
        if (!old || old.modified !== f.lastModified || old.size !== f.size) {
          changes[p] = await f.text();
          entries.set(p, { handle: h, modified: f.lastModified, size: f.size });
        }
      }
      for (const p of [...entries.keys()]) if (!fresh.has(p)) { changes[p] = null; entries.delete(p); }
      if (Object.keys(changes).length) await send(changes);
    } catch { /* permission lost or folder moved: keep trying quietly */ }
    busy = false;
  }, 1500);
}

export function isWatchingPicked(projectId: string) { return watched?.projectId === projectId; }

export function stopWatching() {
  if (watched?.timer) window.clearInterval(watched.timer);
  watched = null;
}
