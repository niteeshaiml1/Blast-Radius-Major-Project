"""Turn per-file facts (JS/TS/Java/Go) into project-wide file edges and function-level edges.

Resolution rules, from most to least certain:
  * import resolution: relative paths, tsconfig/jsconfig `paths` + `baseUrl`, Java packages, Go module paths
  * calls through import bindings (`import {x}`, `import * as ns`, Go package aliases, Java imported types)
  * same-file definitions, `this.method()`, and Java same-package types (no import needed)
  * method calls on objects of unknown type are matched by method NAME only and marked "weak" (possible impact)
"""
from __future__ import annotations

import json
import posixpath
import re

from .python import COMMON_METHODS, MAX_WEAK_CANDIDATES

JS_LANGS = {"javascript", "typescript", "tsx"}
_JS_TRY = [".ts", ".tsx", ".d.ts", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts"]
_CODE_EXT = re.compile(r"\.(m|c)?(js|ts)x?$")


def _load_jsonc(text: str):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    text = re.sub(r"(^|[^:\"'])//.*$", r"\1", text, flags=re.M)
    text = re.sub(r",\s*([}\]])", r"\1", text)
    try:
        return json.loads(text)
    except ValueError:
        return {}


def ts_aliases(sources: dict[str, str]) -> list[tuple[str, str, list[str]]]:
    """[(config_dir, baseUrl_dir, [(alias_prefix, [target_prefixes])])] from every tsconfig/jsconfig."""
    out = []
    for p in sorted(sources):
        name = p.rsplit("/", 1)[-1]
        if name not in ("tsconfig.json", "jsconfig.json"):
            continue
        cfg = _load_jsonc(sources[p]).get("compilerOptions", {}) or {}
        cdir = posixpath.dirname(p)
        base = posixpath.normpath(posixpath.join(cdir, cfg.get("baseUrl", "."))) if cfg.get("baseUrl") else None
        pairs = []
        for alias, targets in (cfg.get("paths") or {}).items():
            if isinstance(targets, list):
                root = base or cdir
                pairs.append((alias.rstrip("*"), [posixpath.normpath(posixpath.join(root, t.rstrip("*"))) + ("/" if t.endswith("/*") else "")
                                                  for t in targets if isinstance(t, str)]))
        out.append((cdir, base, pairs))
    return out


def go_module(sources: dict[str, str]) -> list[tuple[str, str]]:
    mods = []
    for p, text in sources.items():
        if p.rsplit("/", 1)[-1] == "go.mod":
            m = re.search(r"^module\s+(\S+)", text, re.M)
            if m:
                mods.append((posixpath.dirname(p), m.group(1)))
    return mods


class _JSResolver:
    def __init__(self, paths: set[str], aliases):
        self.paths = paths
        self.aliases = aliases

    def _try(self, base: str) -> str | None:
        base = base.rstrip("/")
        if base in self.paths:
            return base
        cands = [base + e for e in _JS_TRY] + [f"{base}/index{e}" for e in _JS_TRY]
        if _CODE_EXT.search(base):  # TS projects write './x.js' for x.ts
            stem = _CODE_EXT.sub("", base)
            cands += [stem + e for e in _JS_TRY]
        return next((c for c in cands if c in self.paths), None)

    def resolve(self, importer: str, spec: str) -> str | None:
        if spec.startswith("."):
            return self._try(posixpath.normpath(posixpath.join(posixpath.dirname(importer), spec)))
        best = None
        for cdir, base, pairs in self.aliases:
            if cdir and not importer.startswith(cdir + "/"):
                continue
            for alias, targets in pairs:
                if alias and spec.startswith(alias) or spec == alias.rstrip("/"):
                    rest = spec[len(alias):]
                    for t in targets:
                        hit = self._try(posixpath.join(t, rest) if t.endswith("/") else (t if not rest else t + rest))
                        if hit:
                            return hit
            if base is not None and best is None:
                best = self._try(posixpath.normpath(posixpath.join(base, spec)))
        if best:
            return best
        if spec.startswith(("@/", "~/")):
            return self._try("src/" + spec[2:])
        return None


def link(facts: dict[str, dict], sources: dict[str, str]) -> dict:
    """facts: {path: extract() record} for non-Python files -> analysis pieces in the same shape as the Python analyzer."""
    paths = set(facts)
    js = _JSResolver(paths, ts_aliases(sources))
    gomods = go_module(sources)

    # ---- symbol tables
    symbols: dict[str, dict] = {}
    files: dict[str, dict] = {}
    top: dict[str, dict[str, str]] = {}          # file -> name -> sid (top-level + classes)
    methods: dict[str, dict[str, dict[str, str]]] = {}  # file -> class qualname -> method -> sid
    method_index: dict[str, list[str]] = {}
    java_fqn: dict[str, str] = {}                # com.x.Foo -> file
    java_pkg: dict[str, list[str]] = {}          # com.x -> files
    go_dir: dict[str, list[str]] = {}            # dir -> files
    for p in sorted(paths):
        f = facts[p]
        mod_id = f"{p}::<module>"
        symbols[mod_id] = {"id": mod_id, "file": p, "name": "<module>", "qualname": "<module>", "kind": "module",
                           "start": 1, "end": max(f["lines"], 1), "class": None}
        info = {"path": p, "module": p, "language": f["lang"], "lines": f["lines"], "classes": [], "functions": [],
                "symbols": [mod_id], "module_stmts": f["module_stmts"], "external_imports": [], "imports": [],
                "error": f["error"], "engine": f.get("engine")}
        files[p] = info
        top[p], methods[p] = {}, {}
        for s in f["symbols"]:
            sid = f"{p}::{s['qualname']}"
            if sid in symbols:
                continue
            symbols[sid] = {"id": sid, "file": p, "name": s["name"], "qualname": s["qualname"], "kind": s["kind"],
                            "start": s["start"], "end": s["end"], "class": s["class"]}
            info["symbols"].append(sid)
            if s["kind"] == "method" and s["class"]:
                methods[p].setdefault(s["class"], {})[s["name"]] = sid
                if not s["name"].startswith("__"):
                    method_index.setdefault(s["name"], []).append(sid)
            elif s["class"] is None or f["lang"] == "java":
                top[p].setdefault(s["qualname"] if f["lang"] == "java" else s["name"], sid)
            if s["kind"] == "class":
                info["classes"].append({"name": s["qualname"], "line": s["start"], "bases": f["bases"].get(s["qualname"], [])})
            elif s["kind"] in ("function", "method"):
                info["functions"].append({"name": s["qualname"], "line": s["start"]})
        if f["lang"] == "java":
            stem = p.rsplit("/", 1)[-1][:-5]
            pkg = f.get("package") or ""
            java_pkg.setdefault(pkg, []).append(p)
            for s in f["symbols"]:
                if s["kind"] == "class":
                    java_fqn[f"{pkg}.{s['qualname']}" if pkg else s["qualname"]] = p
            java_fqn.setdefault(f"{pkg}.{stem}" if pkg else stem, p)
        elif f["lang"] == "go" and not p.endswith("_test.go"):
            go_dir.setdefault(posixpath.dirname(p), []).append(p)

    file_edges: list[dict] = []
    sym_edges: dict[tuple, dict] = {}
    broken: list[dict] = []

    def add_file_edge(src, tgt, typ, method, status, symbol, line):
        if src != tgt:
            file_edges.append({"source": src, "target": tgt, "type": typ, "method": method, "status": status,
                               "symbol": symbol, "line": line})

    def add_sym_edge(src, tgt, typ, status, method, line):
        if src != tgt and src in symbols and tgt in symbols:
            sym_edges.setdefault((src, tgt, typ), {"source": src, "target": tgt, "type": typ, "status": status,
                                                   "method": method, "line": line})

    def class_member(fp, cname, member, seen=None):
        """Method `member` of class `cname` in file fp, following simple same-project base classes."""
        seen = seen or set()
        if (fp, cname) in seen:
            return None
        seen.add((fp, cname))
        sid = methods.get(fp, {}).get(cname, {}).get(member)
        if sid:
            return sid
        for b in facts[fp]["bases"].get(cname, []):
            hit = bindings[fp].get(b.split(".")[0])
            if hit:
                for tf in hit[0]:
                    r = class_member(tf, hit[1] or b, member, seen)
                    if r:
                        return r
            elif b in top.get(fp, {}):
                r = class_member(fp, b, member, seen)
                if r:
                    return r
        return None

    # ---- imports -> bindings: local name -> ([target files], exported name or None for namespace)
    bindings: dict[str, dict[str, tuple[list[str], str | None]]] = {}
    for p in sorted(paths):
        f, info = facts[p], files[p]
        b = bindings[p] = {}
        for imp in f["imports"]:
            spec = imp["spec"]
            info["imports"].append({"module": spec, "line": imp["line"]})
            targets: list[str] = []
            if imp["kind"] == "js":
                t = js.resolve(p, spec)
                if t:
                    targets = [t]
                elif spec.startswith(".") and (not posixpath.splitext(spec)[1] or _CODE_EXT.search(spec)):
                    broken.append({"file": p, "line": imp["line"], "kind": "missing_module", "module": spec,
                                   "detail": f"imports '{spec}' which does not exist in the project"})
                else:
                    info["external_imports"].append(spec)
                for t in targets:
                    if imp.get("namespace"):
                        b[imp["namespace"]] = ([t], None)
                    if imp.get("default"):
                        b[imp["default"]] = ([t], facts[t].get("default_export") or "default")
                    for orig, local in imp["names"]:
                        b[local] = ([t], orig)
            elif imp["kind"] == "java":
                if imp.get("wildcard"):
                    targets = java_pkg.get(spec, []) or ([java_fqn[spec]] if spec in java_fqn else [])
                    if spec in java_fqn:  # import com.x.Outer.*  (nested types)
                        targets = [java_fqn[spec]]
                    for t in targets:
                        for name, sid in top[t].items():
                            if symbols[sid]["kind"] == "class" and "." not in name:
                                b.setdefault(name, ([t], name))
                else:
                    fq, member = spec, None
                    if fq not in java_fqn and imp.get("static") and "." in fq:
                        fq, member = fq.rsplit(".", 1)
                    t = java_fqn.get(fq)
                    if t:
                        targets = [t]
                        cls = fq.rsplit(".", 1)[-1]
                        if member:
                            b[member] = ([t], f"{cls}.{member}")
                        else:
                            b[cls] = ([t], cls)
                if not targets:
                    info["external_imports"].append(spec)
            elif imp["kind"] == "go":
                for mdir, mname in gomods:
                    if spec == mname or spec.startswith(mname + "/"):
                        d = posixpath.normpath(posixpath.join(mdir, spec[len(mname):].lstrip("/"))) if spec != mname else (mdir or ".")
                        targets = go_dir.get("" if d == "." else d, [])
                        break
                if targets and imp.get("namespace"):
                    b[imp["namespace"]] = (targets, None)
                if not targets:
                    info["external_imports"].append(spec)
            for t in targets:
                add_file_edge(p, t, "IMPORTS", f"{facts[p]['lang']} import", "confirmed", spec, imp["line"])

    # ---- calls and references
    def lookup(tfiles, name):
        for tf in tfiles:
            sid = top.get(tf, {}).get(name)
            if sid:
                return sid
        return None

    def owner_sid(p, owner):
        sid = f"{p}::{owner}"
        return sid if sid in symbols else f"{p}::<module>"

    for p in sorted(paths):
        f = facts[p]
        lang = f["lang"]
        same_pkg = []
        if lang == "java":
            same_pkg = [x for x in java_pkg.get(f.get("package") or "", []) if x != p]
        elif lang == "go":
            same_pkg = [x for x in go_dir.get(posixpath.dirname(p), []) if x != p]
        for c in f["calls"]:
            src = owner_sid(p, c["owner"])
            parts = c["callee"].split(".")
            head, rest = parts[0], parts[1:]
            targets: list[tuple[str, str]] = []  # (sid, status)
            if head in ("this", "self", "super") and rest and c.get("class"):
                cls = c["class"]
                if head == "super":
                    bases = f["bases"].get(cls, [])
                    cls = bases[0] if bases else cls
                sid = class_member(p, cls, rest[0])
                if sid:
                    targets.append((sid, "confirmed"))
            elif head in bindings[p]:
                tfiles, name = bindings[p][head]
                if name is None:  # namespace / package alias: ns.member
                    sid = lookup(tfiles, rest[0]) if rest else None
                    if sid:
                        targets.append((sid, "confirmed"))
                    elif rest:
                        for tf in tfiles:
                            add_file_edge(p, tf, "CALLS", "call through module alias", "confirmed", c["callee"], c["line"])
                else:
                    tf = tfiles[0]
                    sid = top.get(tf, {}).get(name)
                    if sid and rest and symbols[sid]["kind"] == "class":
                        sid = class_member(tf, symbols[sid]["qualname"], rest[0]) or sid
                    if sid:
                        targets.append((sid, "confirmed"))
                    else:
                        add_file_edge(p, tf, "CALLS", "call through import binding", "confirmed", c["callee"], c["line"])
            elif head in top[p] and (not rest or symbols[top[p][head]]["kind"] == "class"):
                sid = top[p][head]
                if rest:
                    sid = class_member(p, symbols[sid]["qualname"], rest[0]) or sid
                targets.append((sid, "confirmed"))
            elif not rest and c.get("class") and lang == "java" and class_member(p, c["class"], head):
                targets.append((class_member(p, c["class"], head), "confirmed"))
            elif same_pkg and (lookup(same_pkg, head)):
                sid = lookup(same_pkg, head)
                if rest and symbols[sid]["kind"] == "class":
                    sid = class_member(symbols[sid]["file"], symbols[sid]["qualname"], rest[0]) or sid
                targets.append((sid, "confirmed"))
            elif rest and len(parts) == 2 and head not in bindings[p] and rest[0] not in COMMON_METHODS \
                    and head[:1].islower() and head not in ("console", "Math", "JSON", "Object", "window", "document", "fmt", "System"):
                cands = method_index.get(rest[0], [])
                if 0 < len(cands) <= MAX_WEAK_CANDIDATES:
                    for sid in cands:
                        targets.append((sid, "weak"))
            for sid, status in targets:
                kind = symbols[sid]["kind"]
                typ = "INSTANTIATES" if (c.get("new") or kind == "class") else "CALLS"
                add_sym_edge(src, sid, typ, status, "jsx element" if c.get("jsx") else "call", c["line"])
                if kind == "class" and c.get("new"):
                    q = symbols[sid]["qualname"]
                    ctor = class_member(symbols[sid]["file"], q, "constructor") or class_member(symbols[sid]["file"], q, q.split(".")[-1])
                    if ctor:
                        add_sym_edge(src, ctor, "CALLS", status, "constructor", c["line"])
        # type references: Java same-package / imported types, TS imported types
        seen_refs = set()
        for r in f["type_refs"]:
            name = r["name"].split(".")[0] if lang != "go" else r["name"]
            key = (r["owner"], name)
            if key in seen_refs:
                continue
            seen_refs.add(key)
            src = owner_sid(p, r["owner"])
            sid = None
            if lang == "go" and "." in name:
                pkg, member = name.split(".", 1)
                if pkg in bindings[p]:
                    sid = lookup(bindings[p][pkg][0], member.split(".")[0])
            elif name in bindings[p] and bindings[p][name][1]:
                tfiles, nm = bindings[p][name]
                sid = top.get(tfiles[0], {}).get(nm)
            elif name in top[p]:
                sid = top[p][name]
            elif same_pkg:
                sid = lookup(same_pkg, name)
            if sid and symbols[sid]["file"] != p:
                add_sym_edge(src, sid, "REFERENCES", "confirmed", "type reference", r["line"])
        # methods depend on their class (a class change reaches its methods' callers)
        for s in f["symbols"]:
            if s["kind"] == "method" and s["class"]:
                add_sym_edge(f"{p}::{s['qualname']}", f"{p}::{s['class']}", "REFERENCES", "inferred", "container", s["start"])
        # inheritance
        for cname, bases in f["bases"].items():
            for bname in bases:
                h = bname.split(".")[0]
                sid = None
                if h in bindings[p] and bindings[p][h][1]:
                    sid = top.get(bindings[p][h][0][0], {}).get(bindings[p][h][1])
                elif h in top[p]:
                    sid = top[p][h]
                elif same_pkg:
                    sid = lookup(same_pkg, h)
                if sid:
                    add_sym_edge(f"{p}::{cname}", sid, "INHERITS", "confirmed", "extends/implements", 0)

    for e in sym_edges.values():
        sf, tf = symbols[e["source"]]["file"], symbols[e["target"]]["file"]
        if sf != tf and e["status"] != "weak":
            add_file_edge(sf, tf, e["type"], e["method"], e["status"], symbols[e["target"]]["qualname"], e["line"])
    return {"files": files, "edges": file_edges, "symbols": symbols, "symbol_edges": list(sym_edges.values()),
            "broken_references": broken}
