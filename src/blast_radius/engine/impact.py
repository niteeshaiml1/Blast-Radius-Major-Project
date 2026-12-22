"""Blast radius: reverse breadth-first search from the changed code.

If B changes, everything that depends on B (its predecessors) may break; then everything that depends on
those, and so on. Two tiers are kept apart for honesty:
  * certain  - reached through resolved imports and calls
  * possible - reached only through calls matched by method name (object type unknown)
"""
from __future__ import annotations

from collections import deque

import networkx as nx

from .graph import folder_of, strong_only
from .sources import language_of


def reverse_bfs(g: nx.DiGraph, changed: list[str], max_depth: int | None = None) -> dict:
    changed = [c for c in dict.fromkeys(changed) if c in g]
    dist = {c: 0 for c in changed}
    parent: dict[str, str | None] = {c: None for c in changed}
    q = deque(changed)
    while q:
        cur = q.popleft()
        if max_depth is not None and dist[cur] >= max_depth:
            continue
        for dep in sorted(g.predecessors(cur)):
            if dep not in dist:
                dist[dep] = dist[cur] + 1
                parent[dep] = cur
                q.append(dep)

    def path(n):
        chain = [n]
        while parent[chain[-1]] is not None:
            chain.append(parent[chain[-1]])
        return chain  # affected -> ... -> changed  (reads "depends on")

    return {"changed": changed, "hops": {n: d for n, d in dist.items() if d > 0},
            "paths": {n: path(n) for n in dist if dist[n] > 0}}


def is_critical(text: str, patterns) -> bool:
    t = text.lower()
    return any(p.lower() in t for p in patterns or [])


def symbol_at(analysis: dict, path: str, line: int) -> str | None:
    best = None
    for sid in analysis["files"][path]["symbols"]:
        s = analysis["symbols"][sid]
        if s["kind"] != "module" and s["start"] <= line <= s["end"]:
            if best is None or (s["end"] - s["start"]) < (best["end"] - best["start"]):
                best = s
    return best["id"] if best else None


def classify_changes(analysis: dict, changes: list[dict]) -> tuple[set, set, dict]:
    """changes: [{path, status A|M|D|R, hunks:[(a,b)]}] -> (changed symbol ids, file seeds, notes)."""
    files = analysis["files"]
    changed, seeds = set(), set()
    info = {"syntax_errors": [], "benign": [], "deleted": [], "other": [], "renamed": [], "touched_files": []}
    for ch in changes:
        p, st = ch["path"], ch.get("status", "M")
        if language_of(p) is None:
            info["other"].append(p)
            continue
        if st == "D":
            info["deleted"].append(p)
            continue
        f = files.get(p)
        if f is None:
            continue
        info["touched_files"].append(p)
        if f.get("error"):
            info["syntax_errors"].append({"file": p, "error": f["error"]})
            seeds.add(p)
            continue
        if st == "R":
            info["renamed"].append({"from": ch.get("old_path"), "to": p})
        if st == "A" or ch.get("hunks") is None:
            # new file or no line information: every symbol in it counts as changed
            syms = [s for s in f["symbols"] if not s.endswith("::<module>")]
            changed.update(syms)
            if not syms or st != "A":
                seeds.add(p)
            continue
        lines = set()
        for a, b in ch.get("hunks", []):
            lines.update(range(a, b + 1))
        for ln in sorted(lines):
            sid = symbol_at(analysis, p, ln)
            if sid:
                changed.add(sid)
                continue
            ms = next((m for m in f.get("module_stmts", []) if m["start"] <= ln <= m["end"]), None)
            if ms is None:
                continue
            if ms["benign"]:
                info["benign"].append({"file": p, "line": ln})
            else:
                seeds.add(p)
    return changed, seeds, info


def file_impact(fg: nx.DiGraph, files: list[str], max_depth: int | None = None) -> dict:
    """File-level blast radius (used for live saves and 'what if this file changes')."""
    b = reverse_bfs(fg, files, max_depth)
    return _shape(fg, b["changed"], b["hops"], b["paths"], {}, max_depth)


def _shape(fg, changed_files, hops, paths, possible_hops, max_depth, missing=()):
    aff = {f: h for f, h in hops.items() if f not in changed_files}
    possible = sorted(f for f in possible_hops if f not in changed_files and f not in aff)
    total = fg.number_of_nodes()
    groups: dict[str, list[str]] = {}
    for f in sorted(aff):
        groups.setdefault(folder_of(f), []).append(f)
    return {
        "changed": sorted(changed_files), "missing": list(missing),
        "direct": sorted(f for f, h in aff.items() if h <= 1),
        "indirect": sorted(f for f, h in aff.items() if h > 1),
        "possible": possible,
        "hops": dict(sorted(aff.items())),
        "possible_hops": {f: possible_hops[f] for f in possible},
        "paths": {f: paths[f] for f in sorted(aff) if f in paths},
        "depth": max(aff.values(), default=0),
        "affected_count": len(aff),
        "affected_percentage": round(100 * len(aff) / max(total - len(changed_files), 1), 1) if total else 0.0,
        "by_folder": groups,
        "max_depth": max_depth,
    }


def symbol_impact(analysis: dict, fg: nx.DiGraph, sg: nx.DiGraph, changed_syms, seeds, patterns=(), max_depth=None) -> dict:
    """Function-level impact projected back onto files."""
    symbols = analysis["symbols"]
    changed_syms = sorted(s for s in changed_syms if s in sg)
    ss = strong_only(sg)
    sb = reverse_bfs(ss, changed_syms, max_depth)
    sb_all = reverse_bfs(sg, changed_syms, max_depth)
    certain = set(sb["hops"])
    possible = set(sb_all["hops"]) - certain
    seed_files = set(seeds)
    for sid in certain:  # module-level code reached -> whoever imports that file is affected too
        if symbols[sid]["kind"] == "module":
            seed_files.add(symbols[sid]["file"])
    fb = reverse_bfs(fg, sorted(seed_files), max_depth) if seed_files else {"hops": {}, "paths": {}}

    changed_files = {symbols[s]["file"] for s in changed_syms} | set(seeds)
    file_hops, best_sym = {}, {}
    for sid in certain:
        fl, h = symbols[sid]["file"], sb["hops"][sid]
        if h < file_hops.get(fl, 1 << 30):
            file_hops[fl], best_sym[fl] = h, sid
    for fl, h in fb["hops"].items():
        if h < file_hops.get(fl, 1 << 30):
            file_hops[fl] = h
            best_sym.pop(fl, None)
    poss_hops = {}
    for sid in possible:
        fl, h = symbols[sid]["file"], sb_all["hops"][sid]
        if symbols[sid]["kind"] != "module" and h < poss_hops.get(fl, 1 << 30):
            poss_hops[fl] = h

    def disp(sid):
        s = symbols[sid]
        return f"{s['file']}::{s['qualname']}" if s["kind"] != "module" else s["file"]

    paths = {}
    for fl in file_hops:
        if fl in best_sym:
            paths[fl] = [disp(x) for x in sb["paths"][best_sym[fl]]]
        elif fl in fb["paths"]:
            paths[fl] = fb["paths"][fl]
    out = _shape(fg, changed_files, file_hops, paths, poss_hops, max_depth)

    nsym = max(len([s for s in symbols.values() if s["kind"] != "module"]) - 1, 1)
    functions = []
    for sid in changed_syms[:80]:
        s = symbols[sid]
        if s["kind"] == "module":
            continue
        b1, b2 = reverse_bfs(ss, [sid], max_depth), reverse_bfs(sg, [sid], max_depth)
        c = sorted((x for x in b1["hops"] if symbols[x]["kind"] != "module"), key=lambda x: (b1["hops"][x], x))
        pz = sorted((x for x in b2["hops"] if x not in b1["hops"] and symbols[x]["kind"] != "module"), key=lambda x: (b2["hops"][x], x))
        functions.append({
            "id": sid, "name": s["qualname"], "kind": s["kind"], "file": s["file"], "line": s["start"],
            "affected_functions": len(c), "possible_functions": len(pz),
            "affected_files": len({symbols[x]["file"] for x in c} - {s["file"]}),
            "share": round((len(c) + 0.5 * len(pz)) / nsym, 3),
            "critical": is_critical(s["file"] + " " + s["qualname"], patterns),
            "callers": [{"name": symbols[x]["qualname"], "file": symbols[x]["file"], "hops": b1["hops"][x]} for x in c[:8]]
                       + [{"name": symbols[x]["qualname"], "file": symbols[x]["file"], "hops": b2["hops"][x], "possible": True} for x in pz[:4]],
        })
    functions.sort(key=lambda d: (-(d["affected_functions"] + 0.5 * d["possible_functions"]), d["id"]))
    out["level"] = "function"
    out["changed_symbols"] = changed_syms
    out["functions"] = functions
    out["affected_symbols"] = {sid: {"hops": sb["hops"][sid], "certain": True} for sid in certain}
    out["affected_symbols"].update({sid: {"hops": sb_all["hops"][sid], "certain": False} for sid in possible})
    out["affected_function_count"] = len([s for s in certain if symbols[s]["kind"] != "module"])
    out["possible_function_count"] = len([s for s in possible if symbols[s]["kind"] != "module"])
    out["function_total"] = nsym + 1
    return out
