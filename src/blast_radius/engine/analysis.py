"""Run every language analyzer over a set of sources and merge the results into one analysis."""
from __future__ import annotations

import time

from .lang import generic, link
from .lang.python import analyze_python
from .sources import language_of

LIMITATIONS = [
    "Static analysis only: code is never run, so dynamic imports, reflection, getattr/eval and runtime-built "
    "paths are invisible. Add such links by hand under manual_edges in blast.yml.",
    "Method calls on objects whose type is not visible are matched by method name only and shown as "
    "'possible' impact, which can include false positives.",
]


def analyze(sources: dict[str, str], cfg: dict | None = None) -> dict:
    t0 = time.perf_counter()
    cfg = cfg or {}
    py = {p: t for p, t in sources.items() if language_of(p) == "python"}
    other = {p: t for p, t in sources.items() if language_of(p) not in (None, "python")}
    a = analyze_python(py)
    for p, f in a["files"].items():
        f["language"] = "python"
        f["engine"] = "ast"
    facts = {p: generic.extract(p, t, language_of(p)) for p, t in sorted(other.items())}
    g = link.link(facts, sources)
    files = {**a["files"], **g["files"]}
    edges = a["edges"] + g["edges"]
    for me in cfg.get("manual_edges", []) or []:
        s, t = me.get("from"), me.get("to")
        if s in files and t in files and s != t:
            edges.append({"source": s, "target": t, "type": "MANUAL", "method": "blast.yml manual_edges",
                          "status": "confirmed", "symbol": me.get("reason", ""), "line": 0})
    seen, dedup = set(), []
    for e in edges:
        k = (e["source"], e["target"], e["type"], e.get("symbol", ""))
        if k not in seen and e["source"] != e["target"]:
            seen.add(k)
            dedup.append(e)
    langs: dict[str, int] = {}
    for f in files.values():
        langs[f["language"]] = langs.get(f["language"], 0) + 1
    engines = sorted({f.get("engine") or "ast" for f in files.values()})
    lim = list(LIMITATIONS)
    if "regex" in engines:
        lim.append("tree-sitter is not installed, so JS/TS/Java/Go were read with simpler pattern matching "
                   "(pip install tree-sitter-language-pack for full accuracy).")
    return {
        "files": dict(sorted(files.items())),
        "edges": sorted(dedup, key=lambda e: (e["source"], e["target"], e["type"], e.get("symbol", ""))),
        "symbols": {**a["symbols"], **g["symbols"]},
        "symbol_edges": sorted(a["symbol_edges"] + g["symbol_edges"], key=lambda e: (e["source"], e["target"], e["type"])),
        "routes": a.get("routes", []),
        "broken_references": a["broken_references"] + g["broken_references"],
        "unresolved": a.get("unresolved", []),
        "errors": [{"file": p, "error": f["error"]} for p, f in sorted(files.items()) if f.get("error")],
        "languages": langs,
        "engines": engines,
        "limitations": lim,
        "duration_ms": round(1000 * (time.perf_counter() - t0), 1),
    }
