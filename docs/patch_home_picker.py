"""Rewrite the local-folder path in Home.tsx to use the real browser picker + live polling."""
import io

P = r"C:\Users\nitee\Downloads\Blast-Radius-main\Blast-Radius-main\ui\src\Home.tsx"
t = io.open(P, encoding="utf-8").read()

old_pick = """  const pickFolder = async () => {
    // browsers cannot read arbitrary paths; the backend serves a validated picker
    try {
      const { pickFolder: pick } = await import("./picker");
      const p = await pick();
      if (p) await openFolder(p);
    } catch {
      setShowFolder(true);
    }
  };"""

new_pick = """  const pickFolder = async () => {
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
  };"""

assert old_pick in t
t = t.replace(old_pick, new_pick, 1)

t = t.replace(
    'import type { ProjectInfo } from "./types";',
    'import type { ProjectInfo } from "./types";\nimport { pickFolder as pickLocalFolder, pickerSupported, watchPicked } from "./picker";',
    1,
)

# the absolute-path fallback stays available
t = t.replace(
    '        <button className="alt" onClick={pickFolder} disabled={!!busy}>',
    '        <button className="alt" onClick={pickFolder} disabled={!!busy}>',
)

io.open(P, "w", encoding="utf-8", newline="\n").write(t)
print("home patched")
