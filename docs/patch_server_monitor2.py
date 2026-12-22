"""Add a monitoring status endpoint + richer status broadcasts to server/app.py."""
import io

P = r"C:\Users\nitee\Downloads\Blast-Radius-main\Blast-Radius-main\src\blast_radius\server\app.py"
t = io.open(P, encoding="utf-8").read()
out = []


def sub(old, new, label):
    global t
    if old not in t:
        out.append("MISS " + label)
        return
    t = t.replace(old, new, 1)
    out.append("ok   " + label)


# broadcast a status snapshot helper on Hub
sub(
    """    def stop_watch(self, lv: Live):
        if lv.watch_task:
            lv.watch_task.cancel()
            lv.watch_task = None""",
    """    def stop_watch(self, lv: Live):
        if lv.watch_task:
            lv.watch_task.cancel()
            lv.watch_task = None

    def status(self, lv: Live) -> dict:
        \"\"\"Everything the header indicator needs, from live state only.\"\"\"
        return {
            "pid": lv.pid,
            "watching": bool(lv.live and lv.watch_task and not lv.watch_task.done()),
            "analyzing": lv.analyzing,
            "version": lv.version,
            "last_file": lv.last_file,
            "last_analysis": lv.last_analysis or lv.last_event,
            "error": lv.error,
            "root": lv.project.root,
        }""",
    "Hub.status",
)

# announce watching state with the snapshot
sub(
    """        self.broadcast(lv, {"type": "status", "live": True})""",
    """        lv.live = True
        self.broadcast(lv, {"type": "status", "live": True, "status": self.status(lv)})""",
    "watch start broadcast",
)

# monitoring status endpoint, placed just before the live endpoint
sub(
    """@app.post(f"{api}/projects/{{pid}}/live")""",
    """@app.get(f"{api}/projects/{{pid}}/monitor")
async def monitor_status(pid: str):
    lv = await run_in_threadpool(hub.get, pid)
    return hub.status(lv)


@app.post(f"{api}/projects/{{pid}}/monitor")
async def monitor_control(pid: str, body: SimRequest):
    \"\"\"pause | resume | reanalyze. Keeps /live working for existing clients.\"\"\"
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


@app.post(f"{api}/projects/{{pid}}/live")""",
    "monitor endpoints",
)

io.open(P, "w", encoding="utf-8", newline="\n").write(t)
print("\n".join(out))
