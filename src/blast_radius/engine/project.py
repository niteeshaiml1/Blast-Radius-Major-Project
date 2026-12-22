"""The engine's front door. One Project = one codebase in memory + its graphs.

    p = Project.from_folder("my-repo")
    p.what_if(files=["app/auth.py"])        # "what if this file changes?"
    p.diff("origin/main")                   # impact of everything changed since main (function level)
    p.apply_changes({"app/x.py": new_text})  # a live save: re-parse that file, report the ripple
"""
from __future__ import annotations

import difflib
import os
import time

from . import ai, analysis as analysis_mod, architecture as architecture_mod, config, delta, explain, rules, sources, tests_map, tiers as tiers_mod
from .graph import build_file_graph, build_symbol_graph, compute_metrics, folder_of, hotspots
from .impact import classify_changes, file_impact, symbol_impact
from .risk import assess


def changed_line_ranges(old: str, new: str) -> list[tuple[int, int]]:
    """Line ranges (1-based, in the new text) that differ, like `git diff -U0`."""
    sm = difflib.SequenceMatcher(a=old.splitlines(), b=new.splitlines(), autojunk=False)
    out = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        if j2 > j1:
            out.append((j1 + 1, j2))
        else:  # pure deletion: blame the line where the text used to be
            out.append((max(j1, 1), max(j1, 1)))
    return out


class Project:
    def __init__(self, name: str, files: dict[str, str], root: str | None = None, kind: str = "folder",
                 cfg: dict | None = None):
        self.name = name
        self.root = root
        self.kind = kind
        self.sources: dict[str, str] = dict(files)
        self.cfg = cfg or config.load(root)
        self.is_git = bool(root) and sources.is_git_repo(root)
        self._churn: dict | None = None
        self.rebuild()

    # ------------------------------------------------------------------ construction
    @classmethod
    def from_folder(cls, path: str, overrides: dict | None = None) -> "Project":
        root = sources.check_root(path)
        cfg = config.load(root, overrides)
        files = sources.load_folder(root, cfg)
        if not any(sources.language_of(p) for p in files):
            raise sources.SourceError("No Python, JavaScript, TypeScript, Java or Go files were found in that folder.")
        return cls(os.path.basename(root.rstrip("/\\")) or root, files, root=root, kind="folder", cfg=cfg)

    @classmethod
    def from_files(cls, name: str, files: dict[str, str], kind: str = "upload", cfg: dict | None = None) -> "Project":
        files = {sources.safe_rel(p): t for p, t in files.items()}
        cfg = cfg or config.load(None)
        if "blast.yml" in files and config.yaml is not None:
            try:
                cfg = config._merge(cfg, config.yaml.safe_load(files["blast.yml"]) or {})
            except Exception:
                pass
        return cls(name, files, root=None, kind=kind, cfg=cfg)

    # ------------------------------------------------------------------ state
    def rebuild(self):
        self.analysis = analysis_mod.analyze(self.sources, self.cfg)
        self.fg = build_file_graph(self.analysis)
        self.sg = build_symbol_graph(self.analysis)
        self.metrics = compute_metrics(self.fg)
        self.violations = rules.check(self.fg.edges, self.cfg.get("rules"))
        self._arch = None
        self.updated = time.time()

    def snapshot(self) -> dict:
        return {"graph": self.fg, "metrics": self.metrics, "analysis": self.analysis, "violations": self.violations}

    def reload_config(self, overrides: dict | None = None):
        self.cfg = config.load(self.root, overrides) if self.root else config._merge(self.cfg, overrides or {})
        self.rebuild()

    def churn(self) -> dict:
        if self._churn is None:
            self._churn = sources.churn(self.root) if self.is_git else {}
        return self._churn

    # ------------------------------------------------------------------ views
    def graph_payload(self) -> dict:
        m = self.metrics["nodes"]
        pats = self.cfg.get("test_patterns", [])
        crit = self.cfg.get("critical_patterns", [])
        nodes = []
        for p, f in self.analysis["files"].items():
            nodes.append({"id": p, "label": p.rsplit("/", 1)[-1], "folder": folder_of(p), "language": f.get("language"),
                          "lines": f.get("lines", 0), "functions": len(f.get("functions", [])), "classes": len(f.get("classes", [])),
                          "error": f.get("error"), "test": tests_map.is_test(p, pats),
                          "critical": any(c.lower() in p.lower() for c in crit), **m.get(p, {})})
        edges = [{"source": u, "target": v, "types": d["types"], "status": d["status"], "symbols": d.get("symbols", [])}
                 for u, v, d in self.fg.edges(data=True)]
        return {"nodes": nodes, "edges": edges, "stats": self.metrics["stats"],
                "cycles": self.metrics["circular_dependencies"][:50], "hotspots": hotspots(self.metrics, 10),
                "rule_violations": self.violations[:200], "broken_references": self.analysis["broken_references"][:200],
                "errors": self.analysis["errors"][:200], "languages": self.analysis["languages"],
                "engines": self.analysis["engines"], "limitations": self.analysis["limitations"],
                "analysis_ms": self.analysis["duration_ms"], "tiers": tiers_mod.infer_tiers(self.metrics["nodes"])}

    def architecture(self) -> dict:
        """Business-domain view of the dependency graph (cached until the project is rebuilt)."""
        if getattr(self, "_arch", None) is None:
            self._arch = architecture_mod.build(self)
        return self._arch

    def function_graph(self, file: str, limit: int = 16) -> dict:
        """Functions of one file with their call edges; functions in other files appear as context."""
        syms = self.analysis["symbols"]
        inside = [s for s in self.sg.nodes if syms[s]["file"] == file]
        inner = set(inside)
        nodes, seen_ctx = [], set()
        for sid in sorted(inside, key=lambda s: syms[s]["start"]):
            s = syms[sid]
            nodes.append({"id": sid, "name": s["qualname"], "kind": s["kind"], "line": s["start"],
                          "file": file, "context": False})
        edges = []
        for u, v, d in self.sg.edges(data=True):
            if u in inner and v in inner:
                edges.append({"source": u, "target": v, "status": d.get("status", "confirmed"),
                              "types": d.get("types", [])})
                continue
            for a, b in ((u, v), (v, u)):
                if a in inner and b not in inner and len(seen_ctx) < limit:
                    if b not in seen_ctx:
                        seen_ctx.add(b)
                        s = syms[b]
                        nodes.append({"id": b, "name": s["qualname"], "kind": s["kind"], "line": s["start"],
                                      "file": s["file"], "context": True})
                    edges.append({"source": a, "target": b, "status": d.get("status", "confirmed"),
                                  "types": d.get("types", [])})
                    break
        return {"file": file, "nodes": nodes, "edges": edges}

    def search_index(self) -> list[dict]:
        """Files and functions/classes, for the "Find & Blast" global search (no new parsing: reuses the
        symbol table already built by analysis_mod.analyze)."""
        out = []
        for path, f in self.analysis["files"].items():
            out.append({"id": path, "kind": "file", "label": path.rsplit("/", 1)[-1], "qualname": None,
                        "file": path, "line": 0, "language": f.get("language")})
        for sid, s in self.analysis["symbols"].items():
            if s["kind"] == "module":
                continue
            out.append({"id": sid, "kind": s["kind"], "label": s["name"], "qualname": s["qualname"],
                        "file": s["file"], "line": s["start"], "language": self.analysis["files"].get(s["file"], {}).get("language")})
        return out

    def call_graph(self, file: str | None = None, symbol: str | None = None) -> dict:
        """Direct (depth-1) upstream callers / downstream callees of a file or function -- a plain graph
        lookup, not a BFS, so it is independent of any impact/what-if run."""
        if symbol is not None:
            syms = self.analysis["symbols"]
            def disp(sid):
                s = syms[sid]
                return {"id": sid, "kind": "function", "label": s["qualname"], "file": s["file"], "line": s["start"]}
            upstream = sorted((disp(u) for u in self.sg.predecessors(symbol)), key=lambda d: d["id"])
            downstream = sorted((disp(v) for v in self.sg.successors(symbol)), key=lambda d: d["id"])
            return {"target": symbol, "kind": "function", "upstream": upstream, "downstream": downstream}
        def disp_f(p):
            return {"id": p, "kind": "file", "label": p.rsplit("/", 1)[-1], "file": p, "line": 0}
        upstream = sorted((disp_f(u) for u in self.fg.predecessors(file)), key=lambda d: d["id"])
        downstream = sorted((disp_f(v) for v in self.fg.successors(file)), key=lambda d: d["id"])
        return {"target": file, "kind": "file", "upstream": upstream, "downstream": downstream}

    def functions_of(self, path: str) -> list[dict]:
        out = []
        for sid in self.analysis["files"].get(path, {}).get("symbols", []):
            s = self.analysis["symbols"][sid]
            if s["kind"] == "module":
                continue
            callers = [u for u in self.sg.predecessors(sid)] if sid in self.sg else []
            out.append({"id": sid, "name": s["qualname"], "kind": s["kind"], "line": s["start"], "end": s["end"],
                        "callers": len(callers),
                        "caller_files": len({self.analysis["symbols"][c]["file"] for c in callers} - {path})})
        return out

    def summary(self) -> dict:
        st = self.metrics["stats"]
        return {"name": self.name, "root": self.root, "kind": self.kind, "files": st["files"], "links": st["edges"],
                "cycles": st["cycles"], "languages": self.analysis["languages"], "is_git": self.is_git,
                "updated": self.updated, "config_errors": self.cfg.get("config_errors", [])}

    # ------------------------------------------------------------------ reports
    def _report(self, impact: dict, *, kind: str, label: str, broken=(), info=None, before=None,
                use_ai: bool = True) -> dict:
        for b in broken:  # a file left with a broken import is certainly affected
            f = b["file"]
            if f not in impact["changed"] and f not in impact["hops"] and f in self.fg:
                impact["hops"][f] = 1
                impact["direct"] = sorted(set(impact["direct"]) | {f})
                impact["paths"][f] = [f, b.get("target") or b.get("module") or "?"]
                impact["affected_count"] += 1
                impact["possible"] = [x for x in impact.get("possible", []) if x != f]
        if broken:
            n = max(self.fg.number_of_nodes() - len(impact["changed"]), 1)
            impact["affected_percentage"] = round(100 * impact["affected_count"] / n, 1)
            impact["depth"] = max(impact["hops"].values(), default=0)
        tests = tests_map.suggest(impact, self.analysis["files"].keys(), self.cfg)
        risk = assess(self.metrics, impact, self.cfg, broken=len(broken), tests=tests if impact["changed"] else None,
                      churn=self.churn() if self.is_git else None)
        involved = set(impact["changed"])
        if before is not None:
            old = {(v["source"], v["target"]) for v in before.get("violations", [])}
            viol = [v for v in self.violations if (v["source"], v["target"]) not in old]
        else:
            viol = [v for v in self.violations if v["source"] in involved or v["target"] in involved]
        syms = self.analysis["symbols"]
        report = {
            "kind": kind, "label": label, "time": time.time(),
            "impact": impact, "risk": risk, "tests": tests, "broken": list(broken), "rule_violations": viol,
            "changed_symbols_display": [f"{syms[s]['file']}::{syms[s]['qualname']}" for s in impact.get("changed_symbols", [])
                                        if s in syms and syms[s]["kind"] != "module"],
            "notes": info or {}, "analysis_ms": self.analysis["duration_ms"],
        }
        expl = explain.explain(report)
        report["explanation"] = ai.rewrite(report, expl, self.cfg) if use_ai else expl
        if before is not None:
            focus = list(impact["changed"])
            report["delta"] = delta.compare(before, {"graph": self.fg, "metrics": self.metrics}, focus)
        return report

    def what_if(self, files=None, symbols=None, max_depth=None, use_ai=True) -> dict:
        files = [f for f in (files or []) if f in self.fg]
        symbols = [s for s in (symbols or []) if s in self.sg]
        if symbols:
            label = "What if " + ", ".join(self.analysis["symbols"][s]["qualname"] for s in symbols[:3]) + " changes?"
        else:
            label = "What if " + ", ".join(f.rsplit("/", 1)[-1] for f in files[:3]) + " changes?"
        # a whole file: every function in it counts as changed, and everything importing the file is reached
        all_syms = set(symbols) | {s for f in files for s in self.analysis["files"][f]["symbols"] if not s.endswith("::<module>")}
        imp = symbol_impact(self.analysis, self.fg, self.sg, all_syms, set(files), self.cfg["critical_patterns"], max_depth)
        return self._report(imp, kind="whatif", label=label, use_ai=use_ai)

    def _broken_new(self, before_analysis: dict | None, touched) -> list[dict]:
        key = lambda b: (b["file"], b.get("detail"))
        old = {key(b) for b in (before_analysis or {}).get("broken_references", [])}
        out = [b for b in self.analysis["broken_references"] if key(b) not in old]
        old_err = {e["file"] for e in (before_analysis or {}).get("errors", [])}
        for e in self.analysis["errors"]:
            if e["file"] not in old_err and e["file"] in touched:
                out.append({"file": e["file"], "line": 0, "kind": "syntax_error", "detail": f"cannot be parsed ({e['error']})"})
        return out

    def apply_changes(self, changes: dict[str, str | None], kind: str = "save", label: str | None = None,
                      use_ai: bool = True) -> dict | None:
        """Live mode: {path: new text, or None if deleted}. Returns a report, or None when nothing relevant changed."""
        diffs = []
        for p, text in changes.items():
            p = sources.safe_rel(p)
            base = p.rsplit("/", 1)[-1]
            if sources.language_of(p) is None and base not in sources.SUPPORT_FILES and base != config.CONFIG_FILE:
                continue
            old = self.sources.get(p)
            if text == old:
                continue
            if text is None:
                diffs.append({"path": p, "status": "D"})
            elif old is None:
                diffs.append({"path": p, "status": "A"})
            else:
                diffs.append({"path": p, "status": "M", "hunks": changed_line_ranges(old, text)})
        if not diffs:
            return None
        before = self.snapshot()
        for d in diffs:
            if d["status"] == "D":
                self.sources.pop(d["path"], None)
            else:
                self.sources[d["path"]] = changes[d["path"]]
        if any(d["path"] == config.CONFIG_FILE for d in diffs) and self.root:
            self.cfg = config.load(self.root)
        self.rebuild()
        # files that were deleted: whoever depended on them before is affected now
        deleted = [d["path"] for d in diffs if d["status"] == "D" and d["path"] in before["graph"]]
        changed_syms, seeds, info = classify_changes(self.analysis, [d for d in diffs if d["status"] != "D"])
        dependents_of_deleted = {u for f in deleted for u in before["graph"].predecessors(f) if u in self.fg}
        seeds |= dependents_of_deleted
        if not changed_syms and not seeds and not deleted:
            imp = file_impact(self.fg, [], None)
            imp.update({"level": "function", "changed": sorted(d["path"] for d in diffs if d["path"] in self.fg),
                        "functions": [], "changed_symbols": [], "affected_function_count": 0, "possible_function_count": 0,
                        "function_total": len(self.analysis["symbols"])})
        else:
            imp = symbol_impact(self.analysis, self.fg, self.sg, changed_syms, seeds, self.cfg["critical_patterns"])
        if deleted:
            imp["deleted"] = deleted
        touched = {d["path"] for d in diffs}
        broken = self._broken_new(before["analysis"], touched)
        if label is None:
            names = [d["path"].rsplit("/", 1)[-1] for d in diffs]
            verb = {"A": "Added", "D": "Deleted", "M": "Saved"}[diffs[0]["status"]] if len(diffs) == 1 else "Changed"
            label = f"{verb} {', '.join(names[:3])}" + (f" and {len(names) - 3} more" if len(names) > 3 else "")
        info["files"] = diffs
        return self._report(imp, kind=kind, label=label, broken=broken, info=info, before=before, use_ai=use_ai)

    def diff(self, base: str | None = None, use_ai: bool = True) -> dict:
        """Impact of every change between `base` (a branch, tag or commit) and the working tree."""
        if not self.root or not self.is_git:
            raise sources.SourceError("Change analysis needs a git repository opened from a folder.")
        base = base or sources.default_base(self.root)
        sources.git(self.root, "rev-parse", "--verify", base + "^{commit}")
        base_proj = Project(f"{self.name}@{base}", sources.load_git_revision(self.root, base, self.cfg), cfg=self.cfg, kind="git")
        changes = sources.changed_files_vs(self.root, base)
        for ch in changes:
            if ch["status"] in ("M", "R") and sources.language_of(ch["path"]):
                ch["hunks"] = sources.diff_hunks(self.root, base, ch["path"])
        # make sure the working tree in memory is current
        self.sources = sources.load_folder(self.root, self.cfg)
        self._churn = None
        self.rebuild()
        changed_syms, seeds, info = classify_changes(self.analysis, changes)
        for d in info["deleted"]:
            if d in base_proj.fg:
                seeds |= {u for u in base_proj.fg.predecessors(d) if u in self.fg}
        imp = symbol_impact(self.analysis, self.fg, self.sg, changed_syms, seeds, self.cfg["critical_patterns"])
        touched = {c["path"] for c in changes}
        broken = self._broken_new(base_proj.analysis, touched)
        info["files"] = changes
        info["base"] = base
        report = self._report(imp, kind="diff", label=f"Changes since {base[:12]}", broken=broken, info=info,
                              before=base_proj.snapshot(), use_ai=use_ai)
        return report



