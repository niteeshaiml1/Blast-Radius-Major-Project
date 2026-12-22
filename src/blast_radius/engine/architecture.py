"""Business-architecture view: turn the flat file graph into domains, modules and capabilities.

This module is deliberately read-only: it derives everything from the existing analysis
(`project.analysis`, `project.fg`, `project.metrics`) and never changes how code is parsed or how the
blast radius is computed. The domain grouping is a *presentation* layer on top of the verified graph.

Levels exposed to the UI:
    domain  -> module -> file -> function
Every aggregated edge still comes from a real file edge, so "Loans depends on Finance" means at
least one file in Loans imports a file in Finance. Nothing is invented.
"""
from __future__ import annotations

import fnmatch
import re
from collections import Counter, defaultdict

from .graph import folder_of
from . import tests_map

# Folders that are usually plumbing rather than business areas.
GENERIC = {"src", "lib", "libs", "source", "sources", "main", "java", "com", "org", "net", "io",
           "internal", "pkg", "pkg2", "package", "modules", "module", "app", "apps", "application",
           "packages", "crates", "python", "kotlin", "scala", "golang", "cmd"}

# Words that look like a verb in a function name (used only for the optional capability layer).
VERB_RE = re.compile(r"^(get|set|create|update|delete|remove|add|approve|reject|reject|calculate|compute|"
                     r"process|handle|validate|verify|check|apply|submit|transfer|deposit|withdraw|pay|"
                     r"refund|generate|build|render|send|notify|register|login|logout|authorize|"
                     r"authenticate|schedule|cancel|close|open|assign|review|report|export|import|"
                     r"load|save|find|search|list|fetch|sync|upload|download|parse|format)(?:_|$|[A-Z])")


def _human(name: str) -> str:
    """loans_service / loanService / LOANS -> 'Loans Service'."""
    name = re.sub(r"(?<=[a-z0-9])([A-Z])", r" \1", name)
    words = re.split(r"[_\-\s.]+", name)
    out = []
    for w in words:
        if not w:
            continue
        out.append(w[:1].upper() + w[1:])
    return " ".join(out) or name


def _plural(word: str) -> str:
    w = word.lower()
    if w.endswith(("s", "x", "z", "ch", "sh")):
        return w + "es"
    if w.endswith("y") and len(w) > 1 and w[-2] not in "aeiou":
        return w[:-1] + "ies"
    return w + "s"


# --------------------------------------------------------------------------- external imports
_PY_IMPORT = re.compile(r"^\s*(?:from\s+([A-Za-z_][\w.]*)|import\s+([A-Za-z_][\w., ]*))", re.M)
_JS_IMPORT = re.compile(r"""(?:from\s+|require\(\s*)['"]([^'"./][^'"]*)['"]""")
_JAVA_IMPORT = re.compile(r"^\s*import\s+(?:static\s+)?([\w.]+)", re.M)
_GO_IMPORT = re.compile(r'^\s*(?:import\s+)?(?:\w+\s+)?"([a-z0-9.\-]+\.[a-z]{2,}/[^"]*)"', re.M)


def external_imports(analysis: dict, sources: dict, limit: int = 400) -> list[dict]:
    """Packages referenced by the project that are not part of it. Heuristic (regex on import lines),
    used only for display; it never feeds the risk score."""
    import sys
    internal = set(analysis["files"])
    # every folder name and module stem that belongs to the project counts as internal
    internal_names: set[str] = set()
    for p in internal:
        parts = p.replace("\\", "/").split("/")
        internal_names.update(parts[:-1])
        internal_names.add(parts[-1].rsplit(".", 1)[0])
    stdlib = set(getattr(sys, "stdlib_module_names", ()))
    counts: Counter = Counter()
    used_by: dict[str, set] = defaultdict(set)
    for path, text in sources.items():
        lang = analysis["files"].get(path, {}).get("language")
        if not lang or not text:
            continue
        found: list[str] = []
        if lang == "python":
            for m in _PY_IMPORT.finditer(text):
                mod = m.group(1) or m.group(2) or ""
                for part in mod.replace(" ", "").split(","):
                    name = part.split(".")[0]
                    if name:
                        found.append(name)
        elif lang in ("javascript", "typescript"):
            found = [m.group(1).split("/")[0] for m in _JS_IMPORT.finditer(text)]
        elif lang == "java":
            found = [".".join(m.group(1).split(".")[:3]) for m in _JAVA_IMPORT.finditer(text)]
        elif lang == "go":
            found = [m.group(1).split("/")[0] for m in _GO_IMPORT.finditer(text)]
        for name in found:
            if name in internal_names or name in stdlib or name in ("__future__", "__main__", "typing"):
                continue
            if any(p.startswith(name.replace(".", "/")) for p in internal):
                continue
            counts[name] += 1
            used_by[name].add(path)
    return [{"name": n, "files": len(used_by[n]), "imports": c}
            for n, c in counts.most_common(limit)]


# --------------------------------------------------------------------------- domains
def _segment(path: str) -> list[str]:
    return [s for s in path.split("/")[:-1] if s]


def _common_root(files: list[str]) -> list[str]:
    """The shared leading folders of every file (e.g. ['src', 'blast_radius'])."""
    if not files:
        return []
    split = [_segment(f) for f in files]
    common: list[str] = []
    for i in range(min(len(s) for s in split)):
        col = {s[i] for s in split}
        if len(col) == 1:
            common.append(split[0][i])
        else:
            break
    return common


def _domain_of(path: str, root: list[str], domains: dict | None) -> tuple[str, str]:
    """(domain, module) for one file. Explicit `domains:` patterns win, then folder structure."""
    if domains:
        for name, patterns in domains.items():
            for pat in patterns or []:
                if fnmatch.fnmatch(path, pat) or fnmatch.fnmatch("/" + path, pat.lstrip("/")):
                    segs = [s for s in _segment(path) if s.lower() not in GENERIC]
                    return _human(name), _human(segs[-1]) if len(segs) >= 2 else "Root files"
    segs = _segment(path)
    if segs[: len(root)] == root:
        segs = segs[len(root):]
    meaningful = [s for s in segs if s.lower() not in GENERIC]
    if not meaningful:
        return "Core", "Root files"
    if len(meaningful) == 1:
        # every file in this project shares the same package folder: use it as the business area
        area = next((s for s in reversed(root) if s.lower() not in GENERIC), None)
        if area:
            return _human(area), _human(meaningful[0])
        return _human(meaningful[0]), "Root files"
    return _human(meaningful[0]), _human(meaningful[1])


# --------------------------------------------------------------------------- aggregation
def _agg_edges(edges: list[dict], key) -> list[dict]:
    agg: dict[tuple[str, str], dict] = {}
    for e in edges:
        a, b = key(e["source"]), key(e["target"])
        if a == b:
            continue
        row = agg.setdefault((a, b), {"source": a, "target": b, "weight": 0, "confirmed": 0,
                                      "possible": 0, "sample": []})
        row["weight"] += 1
        if e.get("status") == "weak":
            row["possible"] += 1
        else:
            row["confirmed"] += 1
        if len(row["sample"]) < 3:
            row["sample"].append(f"{e['source']} -> {e['target']}")
    rows = list(agg.values())
    for r in rows:
        r["status"] = "confirmed" if r["confirmed"] and not r["possible"] else ("possible" if r["possible"] and not r["confirmed"] else "mixed")
    return sorted(rows, key=lambda r: (-r["weight"], r["source"], r["target"]))


def build(project) -> dict:
    """The full business-architecture payload used by the dashboard and the explorer."""
    an = project.analysis
    cfg = project.cfg
    files = list(an["files"].keys())
    root = _common_root(files)
    domains_cfg = cfg.get("domains") if isinstance(cfg.get("domains"), dict) else None
    pats = cfg.get("test_patterns", [])

    file_info: dict[str, dict] = {}
    for p, f in an["files"].items():
        dom, mod = _domain_of(p, root, domains_cfg)
        file_info[p] = {"path": p, "name": p.rsplit("/", 1)[-1], "domain": dom, "module": mod,
                        "language": f.get("language"), "lines": f.get("lines", 0),
                        "functions": len([s for s in f.get("symbols", []) if not s.endswith("::<module>")]),
                        "classes": len(f.get("classes", [])), "test": tests_map.is_test(p, pats),
                        "error": f.get("error")}
    metrics = project.metrics["nodes"]
    for p, info in file_info.items():
        m = metrics.get(p, {})
        info["fan_in"] = m.get("fan_in", 0)
        info["fan_out"] = m.get("fan_out", 0)
        info["blast_size"] = m.get("blast_size", 0)

    edges = [{"source": u, "target": v, "status": d.get("status", "confirmed"), "types": d.get("types", [])}
             for u, v, d in project.fg.edges(data=True)]

    def dkey(p):
        return file_info[p]["domain"]

    def mkey(p):
        return f"{file_info[p]['domain']} / {file_info[p]['module']}"

    file_edges = [{"source": u, "target": v, "weight": 1,
                   "confirmed": 0 if d.get("status") == "weak" else 1,
                   "possible": 1 if d.get("status") == "weak" else 0,
                   "types": d.get("types", []), "status": d.get("status", "confirmed")}
                  for u, v, d in project.fg.edges(data=True)]
    domain_edges = _agg_edges(edges, dkey)
    module_edges = _agg_edges(edges, mkey)

    domains: dict[str, dict] = {}
    for p, info in file_info.items():
        d = domains.setdefault(info["domain"], {"id": info["domain"], "name": info["domain"],
                                                "file_count": 0, "function_count": 0, "lines": 0,
                                                "languages": Counter(), "modules": {}, "tests": 0})
        d["file_count"] += 1
        d["function_count"] += info["functions"]
        d["lines"] += info["lines"]
        d["languages"][info["language"] or "?"] += 1
        d["tests"] += 1 if info["test"] else 0
        mod = d["modules"].setdefault(info["module"], {"id": f"{info['domain']}/{info['module']}",
                                                       "name": info["module"], "files": []})
        mod["files"].append(p)

    total = max(len(files), 1)
    for d in domains.values():
        d["languages"] = dict(d["languages"])
        d["modules"] = sorted(d["modules"].values(), key=lambda m: (-len(m["files"]), m["name"]))
        d["share"] = round(100 * d["file_count"] / total, 1)
        # blast radius of the whole domain: how many files elsewhere depend on it
        members = {f for m in d["modules"] for f in m["files"]}
        outside = set()
        for p in members:
            for pred in project.fg.predecessors(p):
                if file_info[pred]["domain"] != d["id"]:
                    outside.add(pred)
        d["dependents"] = len(outside)
        d["dependency_pairs"] = sum(1 for r in domain_edges if r["source"] == d["id"])

    domains_list = sorted(domains.values(), key=lambda d: (-d["file_count"], d["name"]))

    # functions per file (for level 4)
    symbols = an["symbols"]
    functions_of: dict[str, list[dict]] = defaultdict(list)
    for sid, s in symbols.items():
        if s["kind"] == "module":
            continue
        functions_of[s["file"]].append({"id": sid, "name": s["qualname"], "kind": s["kind"], "line": s["start"],
                                        "callers": project.sg.in_degree(sid) if sid in project.sg else 0,
                                        "fan_in": project.sg.in_degree(sid) if sid in project.sg else 0,
                                        "fan_out": project.sg.out_degree(sid) if sid in project.sg else 0})
    for lst in functions_of.values():
        lst.sort(key=lambda f: (-f["fan_in"], f["name"]))
    for p, info in file_info.items():
        info["function_list"] = functions_of.get(p, [])[:60]

    # capabilities: verb-like public functions, grouped per domain (clearly marked as inferred)
    capabilities = []
    for d in domains_list:
        cands = []
        for m in d["modules"]:
            for p in m["files"]:
                for fn in functions_of.get(p, [])[:40]:
                    short = fn["name"].split(".")[-1]
                    if VERB_RE.match(short) and len(short) > 4 and not short.startswith("_"):
                        cands.append({"name": _human(re.sub(r"(?<!^)(?=[A-Z])", " ", short)).replace("  ", " "),
                                      "function": fn["name"], "file": p, "line": fn["line"],
                                      "fan_in": fn["fan_in"], "domain": d["id"],
                                      "source": "inferred", "why": "verb-like function name"})
        cands.sort(key=lambda c: (-c["fan_in"], c["name"]))
        for c in cands[:6]:
            c["name"] = c["name"].strip()
            if not c["name"].lower().startswith(d["id"].lower()):
                c["name"] = f"{c['name']}"
            capabilities.append(c)

    stats = project.metrics["stats"]
    broken = an["broken_references"]
    cycles = project.metrics["circular_dependencies"]
    external = external_imports(an, project.sources)
    hotspots = sorted(file_info.values(), key=lambda f: (-f["blast_size"], -f["fan_in"], f["path"]))
    orphans = [f for f in file_info.values() if f["fan_in"] == 0 and f["fan_out"] == 0 and not f["test"]]
    untested = [f for f in file_info.values() if not f["test"] and f["blast_size"] >= max(3, total // 10)]

    overview = {
        "name": project.name,
        "files": len(files),
        "modules": sum(len(d["modules"]) for d in domains_list),
        "domains": len(domains_list),
        "links": stats.get("edges", 0),
        "confirmed_links": sum(1 for e in edges if e.get("status") != "weak"),
        "possible_links": sum(1 for e in edges if e.get("status") == "weak"),
        "cycles": len(cycles),
        "broken": len(broken),
        "languages": an["languages"],
        "engines": an["engines"],
        "external_packages": len(external),
        "tests": sum(1 for f in file_info.values() if f["test"]),
        "functions": sum(len(v) for v in functions_of.values()),
        "analysis_ms": an["duration_ms"],
        "max_blast": stats.get("max_blast", 0),
        "max_depth": stats.get("max_dependency_depth", 0),
    }

    return {
        "root": root,
        "overview": overview,
        "summary": _summary_text(project, domains_list, overview, external, domain_edges),
        "domains": domains_list,
        "domain_edges": domain_edges,
        "module_edges": module_edges,
        "file_edges": file_edges,
        "files": sorted(file_info.values(), key=lambda f: f["path"]),
        "external": external[:60],
        "capabilities": capabilities[:60],
        "health": {
            "cycles": [sorted(c) for c in cycles[:20]],
            "broken": broken[:40],
            "hotspots": [{"path": h["path"], "fan_in": h["fan_in"], "blast": h["blast_size"],
                          "domain": h["domain"], "module": h["module"]} for h in hotspots[:10]],
            "orphans": [o["path"] for o in orphans[:40]],
            "untested": [{"path": u["path"], "blast": u["blast_size"], "domain": u["domain"]} for u in untested[:20]],
            "rules": project.violations[:40],
            "errors": an["errors"][:20],
        },
        "generated_from": "static analysis (no code executed)",
    }


def _summary_text(project, domains: list[dict], overview: dict, external: list[dict],
                  domain_edges: list[dict]) -> str:
    """A deterministic paragraph built only from counted facts."""
    if not domains:
        return "No source files were found in this project."
    names = [d["name"] for d in domains[:5]]
    parts = [f"{project.name} is organised into {len(domains)} business area{'s' if len(domains) != 1 else ''}: "
             + ", ".join(names) + "."]
    biggest = domains[0]
    targets = sorted({r["target"] for r in domain_edges if r["source"] == biggest["id"]})
    if targets:
        parts.append(f"The largest is {biggest['name']} ({biggest['file_count']} files); it depends on "
                     f"{', '.join(targets[:3])}"
                     + (f" and {len(targets) - 3} more" if len(targets) > 3 else "") + ".")
    else:
        parts.append(f"The largest is {biggest['name']} ({biggest['file_count']} files), with no outgoing "
                     f"dependencies to other areas.")
    risky = max(domains, key=lambda d: d["dependents"])
    if risky["dependents"]:
        parts.append(f"Changes inside {risky['name']} would ripple widest: {risky['dependents']} files in other "
                     f"areas reference it.")
    parts.append(f"{overview['files']} files and {overview['functions']} functions were parsed; "
                 f"{overview['possible_links']} links are name-based guesses, the rest are resolved imports.")
    if overview["cycles"]:
        parts.append(f"{overview['cycles']} circular dependenc{'y' if overview['cycles'] == 1 else 'ies'} found â€” "
                     f"see Architecture Health.")
    if external:
        parts.append(f"{len(external)} external package{'s' if len(external) != 1 else ''} are referenced "
                     f"({', '.join(e['name'] for e in external[:4])}) and are hidden from the business view.")
    return " ".join(parts)

