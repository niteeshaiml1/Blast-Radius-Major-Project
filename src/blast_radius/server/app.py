"""Local server: the REST API (/api/v2), a WebSocket event stream and the dashboard.

It listens on 127.0.0.1 only and refuses requests whose Host header is not local, so other machines
and web pages cannot reach it. Code is read and parsed in memory and never executed.
"""
from __future__ import annotations

import asyncio
import os
import threading
import time
from contextlib import asynccontextmanager
from importlib import resources

from fastapi import FastAPI, File, HTTPException, Query, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from .. import __version__
from ..engine import ai, config, report as report_mod, sources
from ..engine.project import Project
from ..engine.sources import SourceError
from .simulate import KINDS as SIM_KINDS, simulate
from .store import Store

SAMPLES = {
    "bank_demo": ("Sample: bank (Python)", "A small banking app with an authorization module everything depends on."),
    "shop_ts": ("Sample: shop (TypeScript + React)", "A web shop with path aliases, a checkout class and React components."),
    "library_java": ("Sample: library (Java)", "A library loan service with packages and same-package classes."),
    "notes_go": ("Sample: notes API (Go)", "A Go web API with internal packages."),
    "sample_python_project": ("Sample: orders (Python)", "Tiny project with a circular dependency."),
}


def samples_dir() -> str:
    return str(resources.files("blast_radius") / "samples")


def static_dir() -> str:
    return str(resources.files("blast_radius") / "server" / "static")


# ====================================================================================== live projects
class Live:
    """One opened project: the engine object, a lock, a file watcher and connected browser tabs."""

    def __init__(self, pid: str, project: Project, live: bool):
        self.pid = pid
        self.project = project
        self.lock = threading.Lock()
        self.sockets: set[WebSocket] = set()
        self.watch_task: asyncio.Task | None = None
        self.live = live
        self.last_event: float | None = None
        self.error: str | None = None
        self.analyzing = False
        self.last_file: str | None = None
        self.last_change_kind: str | None = None
        self.last_analysis: float | None = None
        self.version = 0


class Hub:
    def __init__(self, store: Store):
        self.store = store
        self.open: dict[str, Live] = {}
        self.loop: asyncio.AbstractEventLoop | None = None
        self._open_lock = threading.Lock()

    # ---- loading
    def _build(self, row: dict) -> Project:
        kind = row["kind"]
        if kind == "folder":
            if not row["root"] or not os.path.isdir(row["root"]):
                raise HTTPException(410, f"The folder {row['root']} no longer exists. Remove this project or open the folder again.")
            return Project.from_folder(row["root"])
        if kind == "sample":
            p = Project.from_files(row["name"], sources.load_folder(os.path.join(samples_dir(), row["source_ref"]), config.load(None)), kind="sample", cfg=config.load(os.path.join(samples_dir(), row["source_ref"])))
            return p
        files = row.get("files") or {}
        if not files:
            raise HTTPException(410, "This project's files are no longer stored. Add it again.")
        return Project.from_files(row["name"], files, kind=kind)

    def get(self, pid: str) -> Live:
        if pid in self.open:
            return self.open[pid]
        row = self.store.project(pid)
        if row is None:
            raise HTTPException(404, "Project not found")
        with self._open_lock:
            if pid in self.open:
                return self.open[pid]
            try:
                proj = self._build(row)
            except SourceError as e:
                raise HTTPException(400, str(e)) from e
            lv = Live(pid, proj, bool(row["live"]) and row["kind"] == "folder")
            self.open[pid] = lv
        if not self.store.events(pid, 1):
            self.record(lv, {**proj.what_if(files=[], use_ai=False), "kind": "initial", "label": "Project opened"}, broadcast=False)
        if lv.live and self.loop:
            self.loop.call_soon_threadsafe(self.start_watch, lv)
        self.store.touch(pid)
        return lv

    def record(self, lv: Live, report: dict, broadcast=True) -> dict:
        seq = self.store.add_event(lv.pid, report)
        report["seq"] = seq
        lv.last_event = time.time()
        if broadcast:
            self.broadcast(lv, {"type": "event", "report": report})
        return report

    def broadcast(self, lv: Live, msg: dict):
        if not self.loop:
            return

        async def send():
            dead = []
            for ws in list(lv.sockets):
                try:
                    await ws.send_json(msg)
                except Exception:
                    dead.append(ws)
            for ws in dead:
                lv.sockets.discard(ws)
        asyncio.run_coroutine_threadsafe(send(), self.loop)

    # ---- watching
    def start_watch(self, lv: Live):
        if lv.watch_task and not lv.watch_task.done():
            return
        if lv.project.kind != "folder" or not lv.project.root:
            return
        lv.watch_task = asyncio.ensure_future(self._watch(lv))

    def stop_watch(self, lv: Live):
        if lv.watch_task:
            lv.watch_task.cancel()
            lv.watch_task = None

    def status(self, lv: Live) -> dict:
        """Everything the header indicator needs, from live state only."""
        return {
            "pid": lv.pid,
            "watching": bool(lv.live and lv.watch_task and not lv.watch_task.done()),
            "analyzing": lv.analyzing,
            "version": lv.version,
            "last_file": lv.last_file,
            "last_analysis": lv.last_analysis or lv.last_event,
            "error": lv.error,
            "root": lv.project.root,
        }

    async def _watch(self, lv: Live):
        try:
            from watchfiles import awatch
        except ImportError:  # pragma: no cover
            lv.error = "watchfiles is not installed; live updates are off (pip install watchfiles)."
            return
        root = lv.project.root
        cfg = lv.project.cfg
        patterns = list(cfg.get("ignore", [])) + sources.read_ignore_files(root)

        def wanted(change, path: str) -> bool:
            rel = os.path.relpath(path, root).replace(os.sep, "/")
            base = rel.rsplit("/", 1)[-1]
            parts = [p.lower() for p in rel.split("/")[:-1]]
            if any(p in NOISE_DIRS for p in parts):
                return False
            if sources.language_of(base) is None and base not in sources.SUPPORT_FILES and base != config.CONFIG_FILE:
                return False
            return not sources.is_ignored(rel, patterns)

        lv.live = True
        self.broadcast(lv, {"type": "status", "live": True, "status": self.status(lv)})
        try:
            async for changes in awatch(root, watch_filter=wanted, debounce=250, step=50, recursive=True):
                upd = {}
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
                                        "version": lv.version, "time": lv.last_analysis})
        except asyncio.CancelledError:
            pass
        except Exception as e:
            lv.error = f"Live updates stopped: {e}"
            self.broadcast(lv, {"type": "error", "message": lv.error})

    def _apply(self, lv: Live, changes: dict, kind="save", label=None):
        with lv.lock:
            return lv.project.apply_changes(changes, kind=kind, label=label)


store: Store | None = None
hub: Hub | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global store, hub
    store = Store()
    hub = Hub(store)
    hub.loop = asyncio.get_running_loop()
    yield
    for lv in list(hub.open.values()):
        hub.stop_watch(lv)


app = FastAPI(title="Blast Radius", version=__version__, lifespan=lifespan,
              description="See what your change will break before you push it. Local API; code is never executed.")
app.add_middleware(CORSMiddleware, allow_origin_regex=r"^(https?://(localhost|127\.0\.0\.1)(:\d+)?|vscode-webview://.*)$",
                   allow_methods=["*"], allow_headers=["*"])

LOCAL_HOSTS = {"localhost", "127.0.0.1", "[::1]", "testserver"}

# Never watched, even when a project does not list them in .gitignore.
NOISE_DIRS = (
    ".git", ".hg", ".svn", "node_modules", "__pycache__", ".venv", "venv", "env", ".env",
    "dist", "build", "target", "out", ".next", ".nuxt", ".cache", ".pytest_cache", ".mypy_cache",
    ".ruff_cache", ".idea", ".vscode", "coverage", "htmlcov", "site-packages", ".turbo",
    ".parcel-cache", "eggs", ".eggs", ".tox",
)


@app.middleware("http")
async def local_only(request: Request, call_next):
    host = (request.headers.get("host") or "").rsplit(":", 1)[0] if not (request.headers.get("host") or "").startswith("[") \
        else (request.headers.get("host") or "").split("]")[0] + "]"
    if os.environ.get("BLAST_ALLOW_REMOTE") != "1" and host not in LOCAL_HOSTS:
        return JSONResponse({"detail": "Blast Radius only answers requests to localhost."}, status_code=403)
    return await call_next(request)


@app.exception_handler(SourceError)
async def source_error(_, exc: SourceError):
    return JSONResponse({"detail": str(exc)}, status_code=400)


# ====================================================================================== API models
class NewProject(BaseModel):
    source: str = Field(description="folder | sample | github | files")
    path: str | None = None
    sample: str | None = None
    url: str | None = None
    name: str | None = None
    files: dict[str, str] | None = None


class ImpactRequest(BaseModel):
    files: list[str] = []
    symbols: list[str] = []
    max_depth: int | None = None
    record: bool = False


class DiffRequest(BaseModel):
    base: str | None = None


class ChangesRequest(BaseModel):
    changes: dict[str, str | None]
    label: str | None = None


class SimRequest(BaseModel):
    kind: str = "edit"
    file: str | None = None
    other: str | None = None


class LiveRequest(BaseModel):
    enabled: bool


class ConfigRequest(BaseModel):
    yaml: str | None = None
    values: dict | None = None
    save_to_disk: bool = False


api = "/api/v2"


def _proj_info(pid: str, lv: Live | None) -> dict:
    row = store.project(pid)
    info = {k: row[k] for k in ("id", "name", "kind", "root", "source_ref", "created", "opened")}
    info["live_enabled"] = bool(row["live"])
    if lv:
        info.update(lv.project.summary())
        info["id"] = pid
        info["kind"] = row["kind"]
        info["watching"] = bool(lv.watch_task and not lv.watch_task.done())
        info["error"] = lv.error
        info["ai"] = ai.status(lv.project.cfg)
        info["simulations"] = SIM_KINDS
    return info


# ====================================================================================== routes
@app.get(f"{api}/health")
def health():
    from ..engine.lang.generic import tree_sitter_available
    return {"ok": True, "version": __version__, "tree_sitter": tree_sitter_available(), "data_dir": os.path.dirname(store.path)}


@app.get(f"{api}/samples")
def list_samples():
    return [{"id": k, "name": v[0], "description": v[1]} for k, v in SAMPLES.items()
            if os.path.isdir(os.path.join(samples_dir(), k))]


@app.get(f"{api}/projects")
def list_projects():
    return store.projects()


@app.post(f"{api}/projects")
async def create_project(body: NewProject):
    def build():
        if body.source == "folder":
            if not body.path:
                raise HTTPException(400, "Give the folder path.")
            p = Project.from_folder(body.path)
            pid = store.add_project(p.name, "folder", root=p.root)
        elif body.source == "sample":
            if body.sample not in SAMPLES:
                raise HTTPException(400, "Unknown sample.")
            p = Project.from_files(SAMPLES[body.sample][0], sources.load_folder(os.path.join(samples_dir(), body.sample), config.load(None)), kind="sample", cfg=config.load(os.path.join(samples_dir(), body.sample)))
            pid = store.add_project(p.name, "sample", source_ref=body.sample)
        elif body.source == "github":
            name, files = sources.download_github(body.url or "", config.load(None))
            p = Project.from_files(name, files, kind="github")
            pid = store.add_project(name, "github", source_ref=body.url, files=files)
        elif body.source == "files":
            if not body.files:
                raise HTTPException(400, "No files received.")
            p = Project.from_files(body.name or "Uploaded project", body.files, kind="upload")
            pid = store.add_project(p.name, "upload", files=p.sources)
        else:
            raise HTTPException(400, "source must be folder, sample, github or files")
        return pid, p

    pid, p = await run_in_threadpool(build)
    if pid in hub.open:  # same folder opened again: refresh it
        old = hub.open[pid]
        with old.lock:
            old.project = p
    else:
        lv = Live(pid, p, p.kind == "folder")
        hub.open[pid] = lv
        if not store.events(pid, 1):
            hub.record(lv, {**p.what_if(files=[], use_ai=False), "kind": "initial", "label": "Project opened"}, broadcast=False)
        if lv.live:
            hub.start_watch(lv)
    return _proj_info(pid, hub.open[pid])


@app.post(f"{api}/projects/upload")
async def upload_zip(file: UploadFile = File(...)):
    data = await file.read()
    name = (file.filename or "upload.zip").rsplit(".", 1)[0]
    files = await run_in_threadpool(sources.load_zip, data, config.load(None))
    return await create_project(NewProject(source="files", name=name, files=files))


@app.get(f"{api}/projects/{{pid}}")
async def get_project(pid: str):
    lv = await run_in_threadpool(hub.get, pid)
    return _proj_info(pid, lv)


@app.delete(f"{api}/projects/{{pid}}")
def delete_project(pid: str):
    lv = hub.open.pop(pid, None)
    if lv:
        hub.stop_watch(lv)
    store.delete_project(pid)
    return {"deleted": pid}


@app.post(f"{api}/projects/{{pid}}/refresh")
async def refresh(pid: str):
    lv = await run_in_threadpool(hub.get, pid)
    row = store.project(pid)

    def work():
        with lv.lock:
            lv.project = hub._build(row)
    await run_in_threadpool(work)
    rep = hub.record(lv, {**lv.project.what_if(files=[], use_ai=False), "kind": "initial", "label": "Reloaded from disk"})
    return {"ok": True, "seq": rep["seq"]}


@app.get(f"{api}/projects/{{pid}}/graph")
async def graph(pid: str):
    lv = await run_in_threadpool(hub.get, pid)
    with lv.lock:
        return lv.project.graph_payload()


@app.get(f"{api}/projects/{{pid}}/architecture")
async def architecture(pid: str):
    """Business-domain view: domains, modules, files, capabilities and architecture health."""
    lv = await run_in_threadpool(hub.get, pid)
    with lv.lock:
        return lv.project.architecture()


@app.get(f"{api}/projects/{{pid}}/function-graph")
async def function_graph(pid: str, file: str):
    lv = await run_in_threadpool(hub.get, pid)
    with lv.lock:
        if file not in lv.project.analysis["files"]:
            raise HTTPException(404, "File not in project")
        return lv.project.function_graph(file)


@app.get(f"{api}/projects/{{pid}}/functions")
async def functions(pid: str, path: str):
    lv = await run_in_threadpool(hub.get, pid)
    if path not in lv.project.analysis["files"]:
        raise HTTPException(404, "File not in project")
    return lv.project.functions_of(path)


@app.get(f"{api}/projects/{{pid}}/source")
async def source(pid: str, path: str):
    lv = await run_in_threadpool(hub.get, pid)
    text = lv.project.sources.get(path)
    if text is None:
        raise HTTPException(404, "File not in project")
    return PlainTextResponse(text)


@app.get(f"{api}/projects/{{pid}}/search-index")
async def search_index(pid: str):
    lv = await run_in_threadpool(hub.get, pid)
    with lv.lock:
        return lv.project.search_index()


@app.get(f"{api}/projects/{{pid}}/callgraph")
async def callgraph(pid: str, file: str | None = None, symbol: str | None = None):
    lv = await run_in_threadpool(hub.get, pid)
    with lv.lock:
        if symbol is not None:
            if symbol not in lv.project.sg:
                raise HTTPException(404, "Function not in project")
            return lv.project.call_graph(symbol=symbol)
        if file is None or file not in lv.project.fg:
            raise HTTPException(404, "File not in project")
        return lv.project.call_graph(file=file)


@app.post(f"{api}/projects/{{pid}}/impact")
async def impact(pid: str, body: ImpactRequest):
    lv = await run_in_threadpool(hub.get, pid)

    def work():
        with lv.lock:
            return lv.project.what_if(files=body.files, symbols=body.symbols, max_depth=body.max_depth)
    rep = await run_in_threadpool(work)
    if body.record:
        hub.record(lv, rep)
    return rep


@app.get(f"{api}/projects/{{pid}}/git")
async def git_info(pid: str):
    lv = await run_in_threadpool(hub.get, pid)
    p = lv.project
    if not p.is_git:
        return {"is_git": False}

    def work():
        branches = [b.strip().lstrip("* ") for b in sources.git(p.root, "branch", "-a", "--format=%(refname:short)", check=False).splitlines() if b.strip()]
        changed = sources.changed_files_vs(p.root, "HEAD")
        return {"is_git": True, "branch": sources.git(p.root, "rev-parse", "--abbrev-ref", "HEAD", check=False).strip(),
                "default_base": sources.default_base(p.root), "branches": branches[:200],
                "uncommitted": [c for c in changed if sources.language_of(c["path"])][:200]}
    return await run_in_threadpool(work)


@app.post(f"{api}/projects/{{pid}}/diff")
async def diff(pid: str, body: DiffRequest):
    lv = await run_in_threadpool(hub.get, pid)

    def work():
        with lv.lock:
            return lv.project.diff(body.base)
    rep = await run_in_threadpool(work)
    return hub.record(lv, rep)


@app.post(f"{api}/projects/{{pid}}/changes")
async def changes(pid: str, body: ChangesRequest):
    lv = await run_in_threadpool(hub.get, pid)
    rep = await run_in_threadpool(hub._apply, lv, body.changes, "save", body.label)
    if rep is None:
        return {"changed": False}
    if lv.project.kind in ("upload", "github"):
        store.save_files(pid, lv.project.sources)
    return hub.record(lv, rep)


@app.post(f"{api}/projects/{{pid}}/simulate")
async def simulate_save(pid: str, body: SimRequest):
    lv = await run_in_threadpool(hub.get, pid)

    def work():
        with lv.lock:
            before_sources = dict(lv.project.sources)
            ch, label = simulate(lv.project, body.kind, body.file, body.other)
            if not ch:
                raise HTTPException(400, "Nothing suitable to simulate in this project.")
            rep = lv.project.apply_changes(ch, kind="simulated", label=label)
            if body.kind in ("add_dependency", "remove_dependency") and body.other in lv.project.fg:
                # an import change is about the edge: show what now reaches *the imported module*
                extra = lv.project.what_if(files=[body.other])
                extra["label"] = f"{label} · impact of a change in {body.other.rsplit('/', 1)[-1]}"
                rep = extra
            # a simulation is a what-if: put the in-memory project back exactly as it was
            lv.project.sources = before_sources
            lv.project.rebuild()
            return rep
    rep = await run_in_threadpool(work)
    if rep is None:
        raise HTTPException(400, "The simulated edit did not change anything.")
    return hub.record(lv, rep)


@app.get(f"{api}/projects/{{pid}}/monitor")
async def monitor_status(pid: str):
    lv = await run_in_threadpool(hub.get, pid)
    return hub.status(lv)


@app.post(f"{api}/projects/{{pid}}/monitor")
async def monitor_control(pid: str, body: SimRequest):
    """pause | resume | reanalyze. Keeps /live working for existing clients."""
    lv = await run_in_threadpool(hub.get, pid)
    action = (body.kind or "").lower()
    if action == "pause":
        hub.stop_watch(lv)
        lv.live = False
        store.set_live(pid, False)
        hub.broadcast(lv, {"type": "status", "live": False, "status": hub.status(lv)})
        return hub.status(lv)
    if action == "resume":
        lv.live = lv.project.kind == "folder"
        store.set_live(pid, lv.live)
        if lv.live and hub.loop:
            hub.start_watch(lv)
        hub.broadcast(lv, {"type": "status", "live": lv.live, "status": hub.status(lv)})
        return hub.status(lv)
    if action == "reanalyze":
        def work():
            with lv.lock:
                lv.project = hub._build(store.project(pid))
        await run_in_threadpool(work)
        rep = hub.record(lv, {**lv.project.what_if(files=[], use_ai=False), "kind": "initial",
                              "label": "Project reanalysed"})
        lv.version += 1
        lv.last_analysis = time.time()
        hub.broadcast(lv, {"type": "status", "live": lv.live, "status": hub.status(lv)})
        return {**hub.status(lv), "seq": rep.get("seq")}
    raise HTTPException(400, "kind must be pause, resume or reanalyze")


@app.post(f"{api}/projects/{{pid}}/live")
async def set_live(pid: str, body: LiveRequest):
    lv = await run_in_threadpool(hub.get, pid)
    store.set_live(pid, body.enabled)
    lv.live = body.enabled
    if body.enabled:
        hub.start_watch(lv)
    else:
        hub.stop_watch(lv)
    hub.broadcast(lv, {"type": "status", "live": body.enabled})
    return {"live": body.enabled}


@app.get(f"{api}/projects/{{pid}}/events")
def events(pid: str, limit: int = Query(100, le=300)):
    return store.events(pid, limit)


@app.get(f"{api}/projects/{{pid}}/events/{{seq}}")
def event(pid: str, seq: int):
    ev = store.event(pid, seq)
    if ev is None:
        raise HTTPException(404, "Event not found")
    return ev


@app.delete(f"{api}/projects/{{pid}}/events")
def clear_events(pid: str):
    store.clear_events(pid)
    return {"cleared": True}


@app.get(f"{api}/projects/{{pid}}/report")
def report(pid: str, seq: int | None = None, format: str = "md"):
    ev = store.event(pid, seq) if seq else store.latest_event(pid)
    if ev is None:
        raise HTTPException(404, "No report yet")
    if format not in ("md", "json", "sarif"):
        raise HTTPException(400, "format must be md, json or sarif")
    body = report_mod.render(ev, format)
    ext = {"md": "md", "json": "json", "sarif": "sarif"}[format]
    return PlainTextResponse(body, media_type="text/markdown" if format == "md" else "application/json",
                             headers={"Content-Disposition": f'attachment; filename="blast-radius-{pid}-{ev.get("seq", 0)}.{ext}"'})


@app.get(f"{api}/projects/{{pid}}/config")
async def get_config(pid: str):
    lv = await run_in_threadpool(hub.get, pid)
    cfg = lv.project.cfg
    on_disk = bool(lv.project.root and os.path.isfile(os.path.join(lv.project.root, config.CONFIG_FILE)))
    return {"values": {k: cfg[k] for k in config.DEFAULTS}, "yaml": config.dump(cfg), "defaults": config.DEFAULTS,
            "on_disk": on_disk, "can_save": bool(lv.project.root), "errors": cfg.get("config_errors", [])}


@app.put(f"{api}/projects/{{pid}}/config")
async def put_config(pid: str, body: ConfigRequest):
    lv = await run_in_threadpool(hub.get, pid)
    values = body.values
    if body.yaml is not None:
        try:
            values = config.yaml.safe_load(body.yaml) or {}
        except Exception as e:
            raise HTTPException(400, f"That is not valid YAML: {e}") from e
    if not isinstance(values, dict):
        raise HTTPException(400, "Settings must be a mapping.")
    merged = config._merge(config.DEFAULTS, values)
    problems = config.validate(merged)
    if problems:
        raise HTTPException(400, "; ".join(problems))
    p = lv.project
    if body.save_to_disk:
        if not p.root:
            raise HTTPException(400, "Only projects opened from a folder can save blast.yml.")
        with open(os.path.join(p.root, config.CONFIG_FILE), "w", encoding="utf-8") as fh:
            fh.write("# Blast Radius settings. Every key is optional. See docs/configuration.md\n" + config.dump(merged))

    def work():
        with lv.lock:
            p.cfg = merged
            p.rebuild()
    await run_in_threadpool(work)
    rep = hub.record(lv, {**p.what_if(files=[], use_ai=False), "kind": "initial", "label": "Settings changed"})
    return {"ok": True, "seq": rep["seq"]}


@app.websocket(f"{api}/projects/{{pid}}/ws")
async def ws(websocket: WebSocket, pid: str):
    host = (websocket.headers.get("host") or "").rsplit(":", 1)[0]
    if os.environ.get("BLAST_ALLOW_REMOTE") != "1" and host not in LOCAL_HOSTS:
        await websocket.close(code=4403)
        return
    try:
        lv = await run_in_threadpool(hub.get, pid)
    except HTTPException as e:
        await websocket.accept()
        await websocket.send_json({"type": "error", "message": e.detail})
        await websocket.close()
        return
    await websocket.accept()
    lv.sockets.add(websocket)
    await websocket.send_json({"type": "status", "live": bool(lv.watch_task and not lv.watch_task.done())})
    try:
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        pass
    finally:
        lv.sockets.discard(websocket)


# ====================================================================================== dashboard
@app.get("/{full_path:path}", include_in_schema=False)
def spa(full_path: str):
    root = static_dir()
    if full_path.startswith("api/"):
        raise HTTPException(404)
    target = os.path.realpath(os.path.join(root, full_path))
    if full_path and target.startswith(os.path.realpath(root)) and os.path.isfile(target):
        return FileResponse(target)
    index = os.path.join(root, "index.html")
    if os.path.isfile(index):
        return FileResponse(index, headers={"Cache-Control": "no-cache"})
    return PlainTextResponse("The dashboard has not been built. Run `npm run build` in ui/, or use the API at /docs.", 503)







