"""Static Python analyzer (ast only, never executes source).

Produces two layers:
  * file layer   - files + IMPORTS/CALLS/INHERITS/INSTANTIATES/REFERENCES edges
  * symbol layer - functions, methods, classes (+ a <module> pseudo-symbol per file)
                   with caller -> callee edges resolved through import bindings,
                   same-file definitions, self.method(), annotated params and
                   `x = Class()` local type tracking (the latter two are 'inferred').
Also reports names imported from internal modules that do not exist (confirmed breakage).
"""
from __future__ import annotations
import ast
import hashlib
from dataclasses import dataclass, field, asdict

COMMON_METHODS = {"get", "set", "add", "append", "extend", "update", "pop", "remove", "items", "keys", "values", "join", "split",
                  "strip", "format", "read", "write", "close", "open", "copy", "clear", "insert", "index", "count", "sort",
                  "run", "start", "stop", "load", "dump", "dumps", "loads", "encode", "decode", "lower", "upper", "replace",
                  "find", "startswith", "endswith", "next", "send", "put", "post", "delete", "save", "name", "reverse",
                  "discard", "union", "intersection", "difference", "flush", "seek", "tell", "readline", "readlines", "wait"}
MAX_WEAK_CANDIDATES = 10
FUNC = (ast.FunctionDef, ast.AsyncFunctionDef)


@dataclass
class Edge:
    source: str
    target: str
    type: str
    method: str
    status: str
    symbol: str = ""
    line: int = 0


@dataclass
class FileInfo:
    path: str
    module: str
    lines: int
    classes: list = field(default_factory=list)
    functions: list = field(default_factory=list)
    imports: list = field(default_factory=list)
    external_imports: list = field(default_factory=list)
    symbols: list = field(default_factory=list)
    module_stmts: list = field(default_factory=list)
    error: str | None = None


def module_name(path: str) -> str:
    parts = path[:-3].split("/")
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def _dotted(node) -> str | None:
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return ".".join(reversed(parts))
    return None


def _mark_chain(node, skip: set):
    while isinstance(node, ast.Attribute):
        skip.add(id(node))
        node = node.value
    if isinstance(node, ast.Name):
        skip.add(id(node))


def _targets(t, out: set):
    if isinstance(t, ast.Name):
        out.add(t.id)
    elif isinstance(t, (ast.Tuple, ast.List)):
        for e in t.elts:
            _targets(e, out)


def _toplevel_names(tree) -> tuple[set, bool]:
    names, dynamic = set(), False

    def visit(stmts):
        nonlocal dynamic
        for s in stmts:
            if isinstance(s, (*FUNC, ast.ClassDef)):
                names.add(s.name)
                if s.name == "__getattr__":
                    dynamic = True
            elif isinstance(s, ast.Assign):
                for t in s.targets:
                    _targets(t, names)
            elif isinstance(s, (ast.AnnAssign, ast.AugAssign)):
                _targets(s.target, names)
            elif isinstance(s, (ast.Import, ast.ImportFrom)):
                for a in s.names:
                    if a.name == "*":
                        dynamic = True
                    names.add((a.asname or a.name).split(".")[0])
            elif isinstance(s, (ast.If, ast.Try, ast.With, ast.For, ast.While)):
                for fld in ("body", "orelse", "finalbody", "handlers"):
                    for sub in getattr(s, fld, []) or []:
                        visit(sub.body if isinstance(sub, ast.ExceptHandler) else [sub])
    visit(tree.body)
    return names, dynamic


def _span(node):
    start = min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])])
    return start, getattr(node, "end_lineno", node.lineno)


def _is_benign_module_stmt(s) -> bool:
    if isinstance(s, (ast.Import, ast.ImportFrom, ast.Pass)):
        return True
    if isinstance(s, ast.Expr) and isinstance(getattr(s, "value", None), ast.Constant) and isinstance(s.value.value, str):
        return True
    if isinstance(s, ast.If) and isinstance(s.test, ast.Compare) and isinstance(s.test.left, ast.Name) \
            and s.test.left.id == "__name__":
        return True
    return False


def _route_of(decos):
    for d in decos:
        if isinstance(d, ast.Call):
            last = (_dotted(d.func) or "").split(".")[-1]
            if last in ("route", "get", "post", "put", "delete", "patch", "head", "options", "websocket", "api_route") \
                    and d.args and isinstance(d.args[0], ast.Constant) and isinstance(d.args[0].value, str):
                method = last.upper() if last not in ("route", "api_route", "websocket") else "ANY"
                for kw in d.keywords:
                    if kw.arg == "methods" and isinstance(kw.value, (ast.List, ast.Tuple)):
                        method = ",".join(e.value for e in kw.value.elts if isinstance(e, ast.Constant))
                return {"method": method, "path": d.args[0].value}
    return None


_TREE_CACHE: dict[str, object] = {}


def parse_cached(path: str, src: str):
    """Parse once per distinct content: a save re-parses only the file that changed."""
    key = hashlib.sha1((path + "\0" + src).encode("utf-8", "replace")).hexdigest()
    hit = _TREE_CACHE.get(key)
    if hit is None:
        try:
            hit = ast.parse(src, filename=path)
        except (SyntaxError, ValueError, RecursionError, MemoryError) as e:
            hit = e
        if len(_TREE_CACHE) > 20000:
            _TREE_CACHE.clear()
        _TREE_CACHE[key] = hit
    return hit


def analyze_python(sources: dict[str, str], progress=None) -> dict:
    """sources: {relative path: text} for .py files. Returns files, edges, symbols, symbol_edges, routes, broken refs."""
    _walk_cache: dict[int, list] = {}

    def tick(msg=None):
        if msg and progress:
            progress(msg)

    def W(node):
        """ast.walk, computed once per node (the same function body is scanned several times)."""
        k = id(node)
        if k not in _walk_cache:
            _walk_cache[k] = list(ast.walk(node))
        return _walk_cache[k]

    paths = sorted(p for p in sources if p.endswith(".py"))
    m2p = {module_name(p): p for p in paths}
    pset = set(paths)
    for p in paths:                       # import roots: `src/pkg/x.py` is imported as `pkg.x`, `backend/app/x.py` as `app.x`
        parts = p[:-3].split("/")
        if parts[-1] == "__init__":
            parts = parts[:-1]
        for k in (1, 2):
            if len(parts) > k and all("/".join(parts[:j]) + "/__init__.py" not in pset for j in range(1, k + 1)):
                m2p.setdefault(".".join(parts[k:]), p)
    routes: list[dict] = []
    F: dict[str, dict] = {}
    files: dict[str, FileInfo] = {}
    symbols: dict[str, dict] = {}
    file_edges: list[Edge] = []
    sym_edges: dict[tuple, dict] = {}
    unresolved: list[dict] = []
    broken: list[dict] = []

    # ------------------------------------------------------------------ pass 1
    for n_file, p in enumerate(paths):
        if n_file % 15 == 0:
            tick(f"Reading files {n_file}/{len(paths)}…")
        src = sources[p]
        tree = parse_cached(p, src)
        if isinstance(tree, Exception):
            files[p] = FileInfo(p, module_name(p), len(src.splitlines()), error=f"{type(tree).__name__}: {tree}"[:300])
            continue
        info = FileInfo(p, module_name(p), len(src.splitlines()))
        files[p] = info
        is_pkg = p.endswith("__init__.py")
        top, dynamic = _toplevel_names(tree)
        fd = {"tree": tree, "info": info, "bindings": {}, "defs": {}, "classes": {}, "top": top, "dynamic": dynamic, "ext": set()}
        F[p] = fd
        mod_id = f"{p}::<module>"
        symbols[mod_id] = {"id": mod_id, "file": p, "name": "<module>", "qualname": "<module>", "kind": "module",
                           "start": 1, "end": max(info.lines, 1), "params": [], "decorators": [], "class": None}
        info.symbols.append(mod_id)

        def abs_module(level, name):
            if level == 0:
                return name or ""
            base = info.module.split(".") if info.module else []
            if not is_pkg:
                base = base[:-1]
            if level > 1:
                base = base[: len(base) - (level - 1)]
            return ".".join(base + ([name] if name else []))

        for node in W(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    info.imports.append({"module": a.name, "line": node.lineno, "level": 0})
                    tgt = m2p.get(a.name)
                    if tgt:
                        file_edges.append(Edge(p, tgt, "IMPORTS", "ast.Import", "confirmed", a.name, node.lineno))
                        if a.asname:
                            fd["bindings"][a.asname] = (tgt, None, node.lineno)
                        elif "." not in a.name:
                            fd["bindings"][a.name] = (tgt, None, node.lineno)
                    else:
                        info.external_imports.append(a.name)
                        fd["ext"].add(a.asname or a.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom):
                base = abs_module(node.level, node.module)
                info.imports.append({"module": base, "level": node.level, "line": node.lineno,
                                     "names": [a.name for a in node.names]})
                matched = False
                for a in node.names:
                    if a.name == "*":
                        continue
                    sub = f"{base}.{a.name}" if base else a.name
                    if sub in m2p:
                        tgt, sym = m2p[sub], None
                    elif base in m2p:
                        tgt, sym = m2p[base], a.name
                    else:
                        fd["ext"].add(a.asname or a.name)
                        continue
                    matched = True
                    file_edges.append(Edge(p, tgt, "IMPORTS", "ast.ImportFrom", "confirmed", a.name, node.lineno))
                    fd["bindings"][a.asname or a.name] = (tgt, sym, node.lineno)
                if not matched:
                    if node.level == 0:
                        info.external_imports.append(base)
                    else:
                        unresolved.append({"file": p, "line": node.lineno, "what": f"relative import {base!r}"})
                # `from <internal module> import X` where the module does not exist at all
                if not matched and node.level == 0 and base:
                    head = base.split(".")[0]
                    if any(k == head or k.startswith(head + ".") for k in m2p) and base not in m2p:
                        broken.append({"file": p, "line": node.lineno, "kind": "missing_module", "module": base,
                                       "detail": f"imports module '{base}' which no longer exists in the project"})

        for stmt in tree.body:
            if isinstance(stmt, FUNC):
                s0, e0 = _span(stmt)
                sid = f"{p}::{stmt.name}"
                symbols[sid] = {"id": sid, "file": p, "name": stmt.name, "qualname": stmt.name, "kind": "function",
                                "start": s0, "end": e0, "params": [a.arg for a in stmt.args.args],
                                "decorators": [_dotted(d.func if isinstance(d, ast.Call) else d) or "?" for d in stmt.decorator_list], "class": None,
                                "route": _route_of(stmt.decorator_list)}
                if symbols[sid]["route"]:
                    routes.append({**symbols[sid]["route"], "symbol": sid, "file": p, "line": stmt.lineno, "via": "decorator"})
                info.symbols.append(sid)
                fd["defs"][stmt.name] = (sid, "function")
                info.functions.append({"name": stmt.name, "line": stmt.lineno, "params": symbols[sid]["params"],
                                       "decorators": symbols[sid]["decorators"]})
            elif isinstance(stmt, ast.ClassDef):
                s0, e0 = _span(stmt)
                cid = f"{p}::{stmt.name}"
                symbols[cid] = {"id": cid, "file": p, "name": stmt.name, "qualname": stmt.name, "kind": "class",
                                "start": s0, "end": e0, "params": [], "decorators": [_dotted(d) or "?" for d in stmt.decorator_list],
                                "class": None}
                info.symbols.append(cid)
                fd["defs"][stmt.name] = (cid, "class")
                methods = {}
                for m in stmt.body:
                    if isinstance(m, FUNC):
                        ms, me = _span(m)
                        mid = f"{p}::{stmt.name}.{m.name}"
                        symbols[mid] = {"id": mid, "file": p, "name": m.name, "qualname": f"{stmt.name}.{m.name}",
                                        "kind": "method", "start": ms, "end": me, "params": [a.arg for a in m.args.args],
                                        "decorators": [_dotted(d.func if isinstance(d, ast.Call) else d) or "?" for d in m.decorator_list], "class": stmt.name,
                                        "route": _route_of(m.decorator_list)}
                        if symbols[mid]["route"]:
                            routes.append({**symbols[mid]["route"], "symbol": mid, "file": p, "line": m.lineno, "via": "decorator"})
                        info.symbols.append(mid)
                        methods[m.name] = mid
                bases = [_dotted(b) for b in stmt.bases if _dotted(b)]
                fd["classes"][stmt.name] = {"id": cid, "node": stmt, "bases": bases, "methods": methods,
                                            "resolved_bases": [], "attr_types": {}}
                info.classes.append({"name": stmt.name, "line": stmt.lineno, "bases": bases, "methods": list(methods)})
            else:
                info.module_stmts.append({"start": stmt.lineno, "end": getattr(stmt, "end_lineno", stmt.lineno),
                                          "benign": _is_benign_module_stmt(stmt)})

    method_index: dict[str, list[str]] = {}
    for sid, sy in symbols.items():
        if sy["kind"] == "method" and not (sy["name"].startswith("__") and sy["name"].endswith("__")):
            method_index.setdefault(sy["name"], []).append(sid)

    # ------------------------------------------------------------------ resolver
    def lookup_def(tfile, name, depth=0):
        f = F.get(tfile)
        if not f or depth > 3:
            return None
        if name in f["defs"]:
            sid, kind = f["defs"][name]
            return {"kind": kind, "id": sid, "file": tfile, "name": name}
        b = f["bindings"].get(name)
        if b and b[1] is not None:
            return lookup_def(b[0], b[1], depth + 1)
        return None

    def method_lookup(cfile, cname, m, seen=None):
        seen = seen or set()
        if (cfile, cname) in seen:
            return None
        seen.add((cfile, cname))
        c = F.get(cfile, {}).get("classes", {}).get(cname)
        if not c:
            return None
        if m in c["methods"]:
            return c["methods"][m]
        for bf, bn in c["resolved_bases"]:
            r = method_lookup(bf, bn, m, seen)
            if r:
                return r
        return None

    def from_lookup(r, rest):
        if r["kind"] == "function":
            return {"kind": "function", "ids": [r["id"]], "status": "confirmed", "cls": None} if not rest else None
        if not rest:
            ids = [r["id"]]
            init = method_lookup(r["file"], r["name"], "__init__")
            if init:
                ids.append(init)
            return {"kind": "class", "ids": ids, "status": "confirmed", "cls": (r["file"], r["name"])}
        if len(rest) == 1:
            m = method_lookup(r["file"], r["name"], rest[0])
            if m:
                return {"kind": "method", "ids": [m], "status": "confirmed", "cls": None}
        return None

    def resolve(dotted, fp, ctx):
        parts = dotted.split(".")
        head = parts[0]
        f = F[fp]
        if head in ("self", "cls") and ctx["cls"]:
            if len(parts) == 2:
                mid = method_lookup(fp, ctx["cls"], parts[1])
                if mid:
                    return {"kind": "method", "ids": [mid], "status": "confirmed", "cls": None}
            elif len(parts) == 3:
                t = f["classes"][ctx["cls"]]["attr_types"].get(parts[1])
                if t:
                    mid = method_lookup(t[0], t[1], parts[2])
                    if mid:
                        return {"kind": "method", "ids": [mid], "status": "inferred", "cls": None}
            return None
        if head in ctx["vars"] and len(parts) == 2:
            t = ctx["vars"][head]
            mid = method_lookup(t[0], t[1], parts[1])
            return {"kind": "method", "ids": [mid], "status": "inferred", "cls": None} if mid else None
        if head in f["bindings"]:
            tfile, sym, _ = f["bindings"][head]
            if sym is None:
                if len(parts) >= 2:
                    r = lookup_def(tfile, parts[1])
                    if r:
                        return from_lookup(r, parts[2:])
                return None
            r = lookup_def(tfile, sym)
            return from_lookup(r, parts[1:]) if r else None
        if head in f["defs"]:
            sid, kind = f["defs"][head]
            return from_lookup({"kind": kind, "id": sid, "file": fp, "name": head}, parts[1:])
        return None

    def add_sym_edge(src, tgt, typ, status, method, line):
        if src == tgt:
            return
        key = (src, tgt, typ)
        if key not in sym_edges:
            sym_edges[key] = {"source": src, "target": tgt, "type": typ, "status": status, "method": method, "line": line}

    # ------------------------------------------------------------------ pass 2a: bases + attribute types
    for p, fd in F.items():
        for cname, c in fd["classes"].items():
            for b in c["bases"]:
                r = resolve(b, p, {"cls": None, "vars": {}})
                if r and r["kind"] == "class":
                    c["resolved_bases"].append(r["cls"])
                    add_sym_edge(c["id"], r["ids"][0], "INHERITS", "confirmed", "ast.ClassDef.bases", c["node"].lineno)
    for p, fd in F.items():
        for cname, c in fd["classes"].items():
            for m in c["node"].body:
                if isinstance(m, FUNC):
                    for n in W(m):
                        if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call):
                            d = _dotted(n.value.func)
                            r = resolve(d, p, {"cls": None, "vars": {}}) if d else None
                            if r and r["kind"] == "class":
                                for t in n.targets:
                                    if isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and t.value.id == "self":
                                        c["attr_types"][t.attr] = r["cls"]

    # ------------------------------------------------------------------ pass 2b: broken `from x import name`
    for p, fd in F.items():
        for local, (tfile, sym, line) in fd["bindings"].items():
            if sym is None or lookup_def(tfile, sym):
                continue
            tf = F.get(tfile)
            if tf and sym not in tf["top"] and not tf["dynamic"]:
                broken.append({"file": p, "line": line, "kind": "missing_name", "target": tfile,
                               "detail": f"imports '{sym}' from {tfile}, but that name is not defined there"})

    # ------------------------------------------------------------------ pass 2c: calls / references per owner
    def scan(owner, roots, fp, ctx):
        skip = set()
        for root in roots:
            for node in W(root):
                if isinstance(node, ast.Call):
                    d = _dotted(node.func)
                    if not d:
                        continue
                    _mark_chain(node.func, skip)
                    r = resolve(d, fp, ctx)
                    if r:
                        et = "INSTANTIATES" if r["kind"] == "class" else "CALLS"
                        for tid in r["ids"]:
                            add_sym_edge(owner, tid, et, r["status"], "call resolved via " + ("type tracking" if r["status"] == "inferred" else "imports/definitions"), node.lineno)
                    else:
                        head = d.split(".")[0]
                        b = F[fp]["bindings"].get(head)
                        m = d.split(".")[-1]
                        cands = method_index.get(m, [])
                        if ("." in d and not b and head not in F[fp]["defs"] and head not in F[fp]["ext"]
                                and m not in COMMON_METHODS and 0 < len(cands) <= MAX_WEAK_CANDIDATES):
                            for cid in cands:      # object type unknown: name-based guess (possible, not certain)
                                add_sym_edge(owner, cid, "CALLS", "weak", "method name match (object type unknown)", node.lineno)
                        if b:   # imported internal name that is not a def (e.g. a callable constant): file-level edge only
                            file_edges.append(Edge(fp, b[0], "CALLS", "ast.Call + import binding", "confirmed", d, node.lineno))
                elif isinstance(node, (ast.Name, ast.Attribute)) and id(node) not in skip:
                    d = _dotted(node)
                    _mark_chain(node, skip)
                    if not d:
                        continue
                    r = resolve(d, fp, ctx)
                    if r:
                        add_sym_edge(owner, r["ids"][0], "REFERENCES", r["status"], "name usage", getattr(node, "lineno", 0))
                    else:
                        b = F[fp]["bindings"].get(d.split(".")[0])
                        if b and b[1] is not None and "." not in d:
                            file_edges.append(Edge(fp, b[0], "REFERENCES", "name usage + import binding", "confirmed", d, getattr(node, "lineno", 0)))

    def ann_vars(fn, fp, ctx):
        allargs = list(fn.args.posonlyargs) + list(fn.args.args) + list(fn.args.kwonlyargs)
        for a in allargs:
            d = _dotted(a.annotation) if a.annotation is not None else None
            r = resolve(d, fp, {"cls": None, "vars": {}}) if d else None
            if r and r["kind"] == "class":
                ctx["vars"][a.arg] = r["cls"]
        for n in W(fn):
            if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
                d = _dotted(n.value.func)
                r = resolve(d, fp, ctx) if d else None
                if r and r["kind"] == "class":
                    ctx["vars"][n.targets[0].id] = r["cls"]

    def url_routes(roots, fp):
        for rn in roots:
            for n in W(rn):
                if not isinstance(n, ast.Call):
                    continue
                nm = (_dotted(n.func) or "").split(".")[-1]
                if nm in ("path", "re_path", "url", "add_url_rule", "add_api_route", "add_route") and n.args \
                        and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str):
                    tgt = n.args[1] if len(n.args) > 1 else next((k.value for k in n.keywords if k.arg in ("view_func", "endpoint")), None)
                    d = None
                    if isinstance(tgt, ast.Call) and isinstance(tgt.func, ast.Attribute) and tgt.func.attr == "as_view":
                        d = _dotted(tgt.func.value)
                    elif tgt is not None:
                        d = _dotted(tgt)
                    r = resolve(d, fp, {"cls": None, "vars": {}}) if d else None
                    routes.append({"method": "ANY", "path": n.args[0].value, "symbol": r["ids"][0] if r else None,
                                   "file": fp, "line": n.lineno, "via": "urls"})

    for n_file, (p, fd) in enumerate(F.items()):
        if n_file % 15 == 0:
            tick(f"Tracing function calls {n_file}/{len(F)}…")
        tree = fd["tree"]
        mod_roots = [s for s in tree.body if not isinstance(s, (*FUNC, ast.ClassDef))]
        scan(f"{p}::<module>", mod_roots, p, {"cls": None, "vars": {}})
        url_routes(mod_roots, p)
        for stmt in tree.body:
            if isinstance(stmt, FUNC):
                ctx = {"cls": None, "vars": {}}
                ann_vars(stmt, p, ctx)
                scan(f"{p}::{stmt.name}", [stmt], p, ctx)
            elif isinstance(stmt, ast.ClassDef):
                cid = f"{p}::{stmt.name}"
                scan(cid, [*stmt.decorator_list, *[m for m in stmt.body if not isinstance(m, FUNC)]], p, {"cls": stmt.name, "vars": {}})
                for m in stmt.body:
                    if isinstance(m, FUNC):
                        mid = f"{p}::{stmt.name}.{m.name}"
                        ctx = {"cls": stmt.name, "vars": {}}
                        ann_vars(m, p, ctx)
                        scan(mid, [m], p, ctx)
                        add_sym_edge(mid, cid, "REFERENCES", "inferred", "container (method depends on its class)", m.lineno)

    # ------------------------------------------------------------------ file edges derived from symbol edges
    for e in sym_edges.values():
        sf, tf = symbols[e["source"]]["file"], symbols[e["target"]]["file"]
        if sf != tf and e["status"] != "weak":
            file_edges.append(Edge(sf, tf, e["type"], e["method"], e["status"], symbols[e["target"]]["qualname"], e["line"]))
    seen, dedup = set(), []
    for e in file_edges:
        if e.source == e.target:
            continue
        k = (e.source, e.target, e.type, e.symbol)
        if k not in seen:
            seen.add(k)
            dedup.append(e)

    _walk_cache.clear()
    sedges = sorted(sym_edges.values(), key=lambda e: (e["source"], e["target"], e["type"]))
    return {
        "files": {k: asdict(v) for k, v in sorted(files.items())},
        "edges": [asdict(e) for e in sorted(dedup, key=lambda e: (e.source, e.target, e.type, e.symbol))],
        "symbols": symbols,
        "symbol_edges": sedges,
        "routes": routes,
        "broken_references": broken,
        "unresolved": unresolved,
        "errors": [{"file": k, "error": v.error} for k, v in files.items() if v.error],
        "limitations": [
            "Static analysis only: dynamic imports, reflection, getattr and runtime-built calls are not resolved.",
            "Method calls on objects are resolved with certainty only when the type is visible (self, annotated parameters, `x = Class()`). Other method calls are matched by name and reported as 'possibly affected' (a guess that can include false positives; very common names are ignored).",
            "File-level change does not imply every function in the file changed; line ranges from git are used to find the changed functions.",
        ],
    }
