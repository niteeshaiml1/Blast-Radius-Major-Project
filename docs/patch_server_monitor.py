"""Add live-monitoring state, noise filtering and analysis lifecycle events to server/app.py."""
import io

P = r"C:\Users\nitee\Downloads\Blast-Radius-main\Blast-Radius-main\src\blast_radius\server\app.py"
t = io.open(P, encoding="utf-8").read()
edits = []


def sub(old, new, label):
    global t
    if old not in t:
        edits.append("MISS " + label)
        return
    t = t.replace(old, new, 1)
    edits.append("ok   " + label)


sub(
    """        self.last_event: float | None = None
        self.error: str | None = None""",
    """        self.last_event: float | None = None
        self.error: str | None = None
        self.analyzing = False
        self.last_file: str | None = None
        self.last_change_kind: str | None = None
        self.last_analysis: float | None = None
        self.version = 0""",
    "Live state fields",
)

sub(
    """LOCAL_HOSTS = {"localhost", "127.0.0.1", "[::1]", "testserver"}""",
    """LOCAL_HOSTS = {"localhost", "127.0.0.1", "[::1]", "testserver"}

# Never watched, even when a project does not list them in .gitignore.
NOISE_DIRS = (
    ".git", ".hg", ".svn", "node_modules", "__pycache__", ".venv", "venv", "env", ".env",
    "dist", "build", "target", "out", ".next", ".nuxt", ".cache", ".pytest_cache", ".mypy_cache",
    ".ruff_cache", ".idea", ".vscode", "coverage", "htmlcov", "site-packages", ".turbo",
    ".parcel-cache", "eggs", ".eggs", ".tox",
)""",
    "NOISE_DIRS",
)

sub(
    """            rel = os.path.relpath(path, root).replace(os.sep, "/")
            base = rel.rsplit("/", 1)[-1]
            if sources.language_of(base) is None and base not in sources.SUPPORT_FILES and base != config.CONFIG_FILE:
                return False
            return not sources.is_ignored(rel, patterns)""",
    """            rel = os.path.relpath(path, root).replace(os.sep, "/")
            base = rel.rsplit("/", 1)[-1]
            parts = [p.lower() for p in rel.split("/")[:-1]]
            if any(p in NOISE_DIRS for p in parts):
                return False
            if sources.language_of(base) is None and base not in sources.SUPPORT_FILES and base != config.CONFIG_FILE:
                return False
            return not sources.is_ignored(rel, patterns)""",
    "watcher noise filter",
)

sub(
    """                upd = {}
                for _, path in changes:
                    rel = os.path.relpath(path, root).replace(os.sep, "/")
                    upd[rel] = sources.read_text(path) if os.path.isfile(path) else None
                try:
                    rep = await run_in_threadpool(self._apply, lv, upd)
                except Exception as e:  # keep watching whatever happens
                    lv.error = f"{type(e).__name__}: {e}"
                    self.broadcast(lv, {"type": "error", "message": lv.error})
                    continue
                if rep:
                    self.record(lv, rep)""",
    """                upd = {}
                for _, path in changes:
                    rel = os.path.relpath(path, root).replace(os.sep, "/")
                    exists = os.path.isfile(path)
                    upd[rel] = sources.read_text(path) if exists else None
                changed = sorted(upd)
                lv.last_file = changed[-1] if changed else None
                lv.analyzing = True
                self.broadcast(lv, {"type": "analysis", "state": "started", "files": changed})
                try:
                    rep = await run_in_threadpool(self._apply, lv, upd)
                except Exception as e:  # keep watching whatever happens
                    lv.analyzing = False
                    lv.error = f"{type(e).__name__}: {e}"
                    self.broadcast(lv, {"type": "analysis", "state": "failed", "message": lv.error})
                    continue
                lv.analyzing = False
                lv.version += 1
                lv.last_analysis = time.time()
                if rep:
                    self.record(lv, rep)
                    self.broadcast(lv, {"type": "analysis", "state": "completed", "files": changed,
                                        "version": lv.version, "time": lv.last_analysis})""",
    "analysis lifecycle events",
)

io.open(P, "w", encoding="utf-8", newline="\n").write(t)
print("\n".join(edits))
