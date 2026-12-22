"""SQLite storage (standard library only): projects and their event history survive restarts."""
from __future__ import annotations

import gzip
import json
import os
import sqlite3
import threading
import time
import uuid


def data_dir() -> str:
    d = os.environ.get("BLAST_DATA_DIR") or os.path.join(os.path.expanduser("~"), ".blast-radius")
    os.makedirs(d, exist_ok=True)
    return d


SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL, root TEXT, source_ref TEXT,
    created REAL NOT NULL, opened REAL NOT NULL, live INTEGER NOT NULL DEFAULT 1, files BLOB
);
CREATE TABLE IF NOT EXISTS events (
    project_id TEXT NOT NULL, seq INTEGER NOT NULL, time REAL NOT NULL, kind TEXT NOT NULL, label TEXT,
    level TEXT, score REAL, affected INTEGER, verdict TEXT, report BLOB,
    PRIMARY KEY (project_id, seq)
);
"""

MAX_EVENTS = 300


def _pack(obj) -> bytes:
    return gzip.compress(json.dumps(obj, default=str, separators=(",", ":")).encode("utf-8"))


def _unpack(blob):
    return json.loads(gzip.decompress(blob).decode("utf-8")) if blob else None


class Store:
    def __init__(self, path: str | None = None):
        self.path = path or os.path.join(data_dir(), "blast.db")
        self._lock = threading.Lock()
        self._db = sqlite3.connect(self.path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        with self._lock:
            self._db.executescript(SCHEMA)
            self._db.commit()

    def _q(self, sql, args=(), commit=False):
        with self._lock:
            cur = self._db.execute(sql, args)
            rows = cur.fetchall()
            if commit:
                self._db.commit()
            return rows

    # ---------------------------------------------------------------- projects
    def add_project(self, name, kind, root=None, source_ref=None, files: dict | None = None) -> str:
        if root:
            row = self._q("SELECT id FROM projects WHERE root=? AND kind='folder'", (root,))
            if row:
                self._q("UPDATE projects SET opened=? WHERE id=?", (time.time(), row[0]["id"]), commit=True)
                return row[0]["id"]
        pid = uuid.uuid4().hex[:12]
        now = time.time()
        self._q("INSERT INTO projects (id,name,kind,root,source_ref,created,opened,live,files) VALUES (?,?,?,?,?,?,?,?,?)",
                (pid, name, kind, root, source_ref, now, now, 1, _pack(files) if files is not None else None), commit=True)
        return pid

    def projects(self) -> list[dict]:
        rows = self._q("SELECT p.id,p.name,p.kind,p.root,p.source_ref,p.created,p.opened,p.live,"
                       "(SELECT COUNT(*) FROM events e WHERE e.project_id=p.id) AS n_events,"
                       "(SELECT level FROM events e WHERE e.project_id=p.id AND e.kind!='initial' ORDER BY seq DESC LIMIT 1) AS last_level "
                       "FROM projects p ORDER BY p.opened DESC")
        return [dict(r) for r in rows]

    def project(self, pid) -> dict | None:
        rows = self._q("SELECT * FROM projects WHERE id=?", (pid,))
        if not rows:
            return None
        d = dict(rows[0])
        d["files"] = _unpack(d["files"])
        return d

    def touch(self, pid):
        self._q("UPDATE projects SET opened=? WHERE id=?", (time.time(), pid), commit=True)

    def set_live(self, pid, live: bool):
        self._q("UPDATE projects SET live=? WHERE id=?", (int(live), pid), commit=True)

    def save_files(self, pid, files: dict):
        self._q("UPDATE projects SET files=? WHERE id=?", (_pack(files), pid), commit=True)

    def delete_project(self, pid):
        self._q("DELETE FROM events WHERE project_id=?", (pid,), commit=True)
        self._q("DELETE FROM projects WHERE id=?", (pid,), commit=True)

    # ---------------------------------------------------------------- events
    def add_event(self, pid, report: dict) -> int:
        rows = self._q("SELECT COALESCE(MAX(seq),0)+1 AS n FROM events WHERE project_id=?", (pid,))
        seq = rows[0]["n"]
        report = {**report, "seq": seq}
        self._q("INSERT INTO events (project_id,seq,time,kind,label,level,score,affected,verdict,report) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (pid, seq, report.get("time", time.time()), report["kind"], report.get("label"), report["risk"]["level"],
                 report["risk"]["score"], report["impact"]["affected_count"], (report.get("delta") or {}).get("verdict"),
                 _pack(report)), commit=True)
        self._q("DELETE FROM events WHERE project_id=? AND seq<=?", (pid, seq - MAX_EVENTS), commit=True)
        return seq

    def events(self, pid, limit=100) -> list[dict]:
        rows = self._q("SELECT seq,time,kind,label,level,score,affected,verdict FROM events WHERE project_id=? "
                       "ORDER BY seq DESC LIMIT ?", (pid, limit))
        return [dict(r) for r in rows]

    def event(self, pid, seq) -> dict | None:
        rows = self._q("SELECT report FROM events WHERE project_id=? AND seq=?", (pid, seq))
        return _unpack(rows[0]["report"]) if rows else None

    def latest_event(self, pid) -> dict | None:
        rows = self._q("SELECT report FROM events WHERE project_id=? ORDER BY seq DESC LIMIT 1", (pid,))
        return _unpack(rows[0]["report"]) if rows else None

    def clear_events(self, pid):
        self._q("DELETE FROM events WHERE project_id=?", (pid,), commit=True)
