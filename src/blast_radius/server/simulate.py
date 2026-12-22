"""Scripted edits for demos ("Simulate a save"). They change the in-memory copy only, never files on disk."""
from __future__ import annotations

import ast
import random
import re

import networkx as nx

from ..engine.project import Project
from ..engine.sources import language_of

KINDS = {
    "edit": "Edit the most used function",
    "add_dependency": "Add a new import between two files",
    "remove_dependency": "Remove an import",
    "break_reference": "Rename a function other files import (breaks them)",
}


def _hubs(p: Project, lang=None):
    nodes = p.metrics["nodes"]
    pats = p.cfg.get("test_patterns", [])
    from ..engine.tests_map import is_test
    files = [f for f in nodes if not is_test(f, pats) and (lang is None or language_of(f) == lang)
             and not p.analysis["files"][f].get("error")]
    return sorted(files, key=lambda f: (-nodes[f]["blast_size"], -nodes[f]["fan_in"], f))


def _most_called(p: Project, path: str):
    best, n = None, -1
    for sid in p.analysis["files"][path]["symbols"]:
        s = p.analysis["symbols"][sid]
        if s["kind"] in ("function", "method") and sid in p.sg:
            c = p.sg.in_degree(sid)
            if c > n:
                best, n = s, c
    return best


def _edit(p: Project):
    for f in _hubs(p):
        s = _most_called(p, f)
        if not s:
            continue
        lines = p.sources[f].split("\n")
        if language_of(f) == "python":
            tree = ast.parse(p.sources[f])
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.lineno == s["start"] or \
                        (isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == s["name"]):
                    first = node.body[0]
                    indent = " " * first.col_offset
                    lines.insert(first.lineno - 1, f"{indent}_simulated_change = True  # simulated edit")
                    break
            else:
                continue
        else:
            at = min(s["start"], len(lines))
            lines.insert(at, "// simulated edit")
        return {f: "\n".join(lines)}, f"Simulated: edited {s['qualname']} in {f.rsplit('/', 1)[-1]}"
    return None, None


def _add_dep(p: Project):
    hubs = _hubs(p, "python")
    if len(hubs) < 2:
        return None, None
    nodes = p.metrics["nodes"]
    hub = hubs[0]
    users = nx.ancestors(p.fg, hub)  # files that already depend on the hub, directly or not
    leaves = [f for f in reversed(hubs) if f != hub and f not in users and not f.endswith("__init__.py")
              and hub not in nx.ancestors(p.fg, f) and nodes[f]["fan_in"] <= 1]
    if not leaves:
        return None, None
    leaf = random.choice(leaves[:5])
    mod = p.analysis["files"][hub]["module"]
    return {leaf: f"import {mod}\n" + p.sources[leaf]}, f"Simulated: {leaf.rsplit('/', 1)[-1]} now imports {hub.rsplit('/', 1)[-1]}"


def _remove_dep(p: Project):
    cands = []
    for u, v in p.fg.edges:
        if language_of(u) == "python":
            for i, line in enumerate(p.sources[u].split("\n")):
                mod = p.analysis["files"][v]["module"]
                if re.match(rf"^(from\s+{re.escape(mod)}\s+import\b|import\s+{re.escape(mod)}\b)", line):
                    cands.append((p.metrics["nodes"][v]["fan_in"], u, v, i))
    if not cands:
        return None, None
    _, u, v, i = max(cands)
    lines = p.sources[u].split("\n")
    lines[i] = "# " + lines[i] + "  # removed (simulated)"
    return {u: "\n".join(lines)}, f"Simulated: removed the import of {v.rsplit('/', 1)[-1]} from {u.rsplit('/', 1)[-1]}"


def _break(p: Project):
    for f in _hubs(p, "python"):
        s = _most_called(p, f)
        if not s or s["kind"] != "function":
            continue
        new = re.sub(rf"^def {re.escape(s['name'])}\(", f"def {s['name']}_v2(", p.sources[f], count=1, flags=re.M)
        if new != p.sources[f]:
            return {f: new}, f"Simulated: renamed {s['name']}() to {s['name']}_v2() in {f.rsplit('/', 1)[-1]}"
    return None, None


def _targeted(p: Project, kind: str, file: str, other: str | None):
    """User-chosen target instead of the scripted default. Still in memory only."""
    text = p.sources.get(file)
    if text is None:
        return None, None
    lines = text.split("\n")
    name = file.rsplit("/", 1)[-1]
    if kind == "delete":
        return {file: None}, f"Simulated: deleted {name}"
    if kind == "add_dependency":
        if not other or other not in p.sources or other == file:
            return None, None
        mod = p.analysis["files"][other].get("module") or other.rsplit("/", 1)[0].replace("/", ".")
        return {file: f"import {mod}  # simulated new dependency\n" + text}, \
               f"Simulated: {name} now imports {other.rsplit('/', 1)[-1]}"
    if kind == "remove_dependency":
        for i, line in enumerate(lines):
            if re.match(r"^\s*(from\s+\S+\s+import\b|import\s+\S+)", line):
                lines[i] = "# " + line.lstrip() + "  # removed (simulated)"
                return {file: "\n".join(lines)}, f"Simulated: removed an import from {name}"
        return None, None
    if kind == "break_reference":
        new = re.sub(r"^(def\s+)([A-Za-z_]\w*)", r"\1\2_v2", text, count=1, flags=re.M)
        if new != text:
            return {file: new}, f"Simulated: renamed a function in {name} (breaks its callers)"
        return None, None
    # edit: touch the first function body, or the first non-import line
    for i, line in enumerate(lines):
        m = re.match(r"^(\s*)(def|function|func|public|private|protected|class)\s", line)
        if m and line.rstrip().endswith((":", "{", "(")) or (m and ":" in line):
            indent = m.group(1) + "    "
            lines.insert(i + 1, f"{indent}_simulated_change = True  # simulated edit")
            return {file: "\n".join(lines)}, f"Simulated: edited {name}"
    return {file: text + "\n# simulated edit\n"}, f"Simulated: edited {name}"


def simulate(p: Project, kind: str = "edit", file: str | None = None, other: str | None = None):
    if file:
        changes, label = _targeted(p, kind, file, other)
        if changes:
            return changes, label
    fn = {"edit": _edit, "add_dependency": _add_dep, "remove_dependency": _remove_dep, "break_reference": _break}.get(kind)
    if fn is None:
        raise ValueError(f"Unknown simulation {kind!r}. Use one of: {', '.join(KINDS)}")
    changes, label = fn(p)
    if not changes:
        changes, label = _edit(p)
    return changes, label
