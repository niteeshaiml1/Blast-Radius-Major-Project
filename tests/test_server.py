"""REST API, WebSocket live updates, persistence and the localhost-only guard."""
import io
import os
import time
import zipfile

import pytest
from fastapi.testclient import TestClient

from blast_radius.server.app import app
from blast_radius.server.store import Store


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def test_health_and_samples(client):
    assert client.get("/api/v2/health").json()["ok"]
    ids = {s["id"] for s in client.get("/api/v2/samples").json()}
    assert {"bank_demo", "shop_ts", "library_java", "notes_go"} <= ids


def test_sample_flow(client):
    pid = client.post("/api/v2/projects", json={"source": "sample", "sample": "bank_demo"}).json()["id"]
    g = client.get(f"/api/v2/projects/{pid}/graph").json()
    assert g["stats"]["files"] == 18 and g["hotspots"]
    r = client.post(f"/api/v2/projects/{pid}/impact", json={"files": ["bank/utils.py"]}).json()
    assert r["impact"]["direct"]
    fns = client.get(f"/api/v2/projects/{pid}/functions", params={"path": "bank/utils.py"}).json()
    assert fns and fns[0]["callers"] >= 1
    sim = client.post(f"/api/v2/projects/{pid}/simulate", json={"kind": "edit"}).json()
    assert sim["seq"] >= 2
    events = client.get(f"/api/v2/projects/{pid}/events").json()
    assert events[0]["seq"] == sim["seq"]
    assert client.get(f"/api/v2/projects/{pid}/report", params={"format": "md"}).status_code == 200
    assert client.get(f"/api/v2/projects/{pid}/report", params={"format": "pdf"}).status_code == 400
    assert client.delete(f"/api/v2/projects/{pid}").status_code == 200
    assert client.get(f"/api/v2/projects/{pid}").status_code == 404


def test_upload_zip_and_changes(client):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("proj/a.py", "def f():\n    return 1\n")
        z.writestr("proj/b.py", "from a import f\n\ndef g():\n    return f()\n")
    info = client.post("/api/v2/projects/upload", files={"file": ("proj.zip", buf.getvalue())}).json()
    pid = info["id"]
    assert info["files"] == 2
    r = client.post(f"/api/v2/projects/{pid}/changes", json={"changes": {"a.py": "def f():\n    return 2\n"}}).json()
    assert r["impact"]["direct"] == ["b.py"]


def test_config_validation(client):
    pid = client.post("/api/v2/projects", json={"source": "sample", "sample": "shop_ts"}).json()["id"]
    bad = client.put(f"/api/v2/projects/{pid}/config", json={"values": {"thresholds": {"moderate": 90, "high": 10, "critical": 5}}})
    assert bad.status_code == 400
    ok = client.put(f"/api/v2/projects/{pid}/config", json={"yaml": "critical_patterns: [money]\n"})
    assert ok.status_code == 200
    assert client.get(f"/api/v2/projects/{pid}/config").json()["values"]["critical_patterns"] == ["money"]


def test_folder_live_updates(client, copy_sample):
    root = copy_sample("bank_demo")
    pid = client.post("/api/v2/projects", json={"source": "folder", "path": root}).json()["id"]
    with client.websocket_connect(f"/api/v2/projects/{pid}/ws") as ws:
        assert ws.receive_json()["type"] == "status"
        time.sleep(0.4)
        with open(os.path.join(root, "bank", "utils.py"), "a") as fh:
            fh.write("\n\ndef extra():\n    return 1\n")
        msg = ws.receive_json()
        while msg["type"] != "event":
            msg = ws.receive_json()
        assert msg["report"]["label"] == "Saved utils.py"


def test_bad_folder_and_unknown_project(client):
    assert client.post("/api/v2/projects", json={"source": "folder", "path": "/definitely/not/here"}).status_code == 400
    assert client.get("/api/v2/projects/nope").status_code == 404


def test_only_localhost(client):
    assert client.get("/api/v2/health", headers={"host": "attacker.example"}).status_code == 403


def test_search_index_and_callgraph(client):
    pid = client.post("/api/v2/projects", json={"source": "sample", "sample": "bank_demo"}).json()["id"]
    idx = client.get(f"/api/v2/projects/{pid}/search-index").json()
    assert any(i["id"] == "bank/security/authorization.py" for i in idx)
    fn = next(i for i in idx if i["file"] == "bank/security/authorization.py" and i["kind"] != "file")

    by_file = client.get(f"/api/v2/projects/{pid}/callgraph", params={"file": "bank/security/authorization.py"}).json()
    assert by_file["kind"] == "file" and by_file["upstream"]

    by_symbol = client.get(f"/api/v2/projects/{pid}/callgraph", params={"symbol": fn["id"]}).json()
    assert by_symbol["kind"] == "function" and by_symbol["target"] == fn["id"]

    assert client.get(f"/api/v2/projects/{pid}/callgraph", params={"file": "nope.py"}).status_code == 404
    assert client.get(f"/api/v2/projects/{pid}/callgraph", params={"symbol": "nope::nope"}).status_code == 404
    assert client.get(f"/api/v2/projects/{pid}/callgraph").status_code == 404


def test_store_survives_restart(tmp_path):
    s = Store(str(tmp_path / "x.db"))
    pid = s.add_project("p", "upload", files={"a.py": "x=1"})
    s.add_event(pid, {"kind": "save", "label": "l", "time": 1, "risk": {"level": "Low", "score": 1}, "impact": {"affected_count": 0}})
    s2 = Store(str(tmp_path / "x.db"))
    assert s2.project(pid)["files"] == {"a.py": "x=1"} and s2.events(pid)[0]["label"] == "l"
