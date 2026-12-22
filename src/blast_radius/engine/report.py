"""Render an impact report as Markdown (PR comments, files), JSON or SARIF (GitHub code scanning)."""
from __future__ import annotations

import json

from .. import __version__

ICON = {"Low": "🟢", "Moderate": "🟡", "High": "🟠", "Critical": "🔴"}


def _short(p):
    return p.split("::")[-1] if "::" in p else p


def to_markdown(r: dict, title: str = "Blast Radius report") -> str:
    imp, risk, ex, tests = r["impact"], r["risk"], r["explanation"], r.get("tests") or {}
    lv = risk["level"]
    out = [f"## {ICON.get(lv, '')} {title}: **{lv} risk ({risk['score']}/100)**", "", f"> {ex['headline']}", ""]
    for b in ex.get("bullets", []):
        out.append(f"- {b}")
    if ex.get("what_to_do"):
        out += ["", "**What to do**", ""] + [f"- {t}" for t in ex["what_to_do"]]
    changed = r.get("changed_symbols_display") or imp["changed"]
    out += ["", "<details><summary>Details</summary>", "",
            f"**Changed** ({len(changed)}): " + ", ".join(f"`{c}`" for c in changed[:20]), ""]
    if imp["affected_count"] or imp.get("possible"):
        out += ["| File | Steps away | How it is reached |", "|---|---|---|"]
        for f, h in sorted(imp["hops"].items(), key=lambda kv: (kv[1], kv[0]))[:40]:
            path = " → ".join(_short(x) for x in imp["paths"].get(f, [])[:6])
            out.append(f"| `{f}` | {h} | {path} |")
        for f in imp.get("possible", [])[:15]:
            out.append(f"| `{f}` | ? | possible (matched by method name) |")
        out.append("")
    out += ["**Why this score**", "", "| Indicator | Value | Points |", "|---|---|---|"]
    for k, c in sorted(risk["contributions"].items(), key=lambda kv: -kv[1]["points"]):
        if c["points"] > 0:
            out.append(f"| {c['label']} | {c['raw']} | {c['points']} |")
    for o in risk.get("overrides", []):
        if o["applied"]:
            out.append(f"| Raised to at least {o['minimum']}: {o['reason']} | | |")
    if tests.get("to_run"):
        out += ["", "**Tests to run:** " + ", ".join(f"`{t}`" for t in tests["to_run"][:20])]
    if r.get("rule_violations"):
        out += ["", "**Architecture rules broken:**"] + [f"- {v['rule']}: `{v['source']}` → `{v['target']}`" for v in r["rule_violations"][:20]]
    if r.get("delta"):
        out += ["", f"**Architecture:** {r['delta']['summary']}"]
    out += ["", "</details>", "", f"<sub>Blast Radius {__version__} · static analysis, no code was run · "
            f"explanation: {ex.get('source', 'built-in')}</sub>"]
    return "\n".join(out)


def to_json(r: dict) -> str:
    return json.dumps(r, indent=2, default=str)


def to_sarif(r: dict) -> str:
    level = {"Low": "note", "Moderate": "note", "High": "warning", "Critical": "error"}[r["risk"]["level"]]
    results = []
    for f in r["impact"].get("functions", []) or []:
        if not f["affected_functions"] and not f["possible_functions"]:
            continue
        results.append({
            "ruleId": "blast-radius/impact", "level": level,
            "message": {"text": f"Changing {f['name']} affects {f['affected_functions']} function(s) in "
                                f"{f['affected_files']} other file(s). Risk: {r['risk']['level']} ({r['risk']['score']}/100)."},
            "locations": [{"physicalLocation": {"artifactLocation": {"uri": f["file"]}, "region": {"startLine": max(f["line"], 1)}}}],
        })
    if not results:
        for p in r["impact"]["changed"][:50]:
            results.append({"ruleId": "blast-radius/impact", "level": level,
                            "message": {"text": f"{r['explanation']['headline']}"},
                            "locations": [{"physicalLocation": {"artifactLocation": {"uri": p}, "region": {"startLine": 1}}}]})
    for b in r.get("broken", []):
        results.append({"ruleId": "blast-radius/broken-reference", "level": "error", "message": {"text": f"{b['file']} {b['detail']}"},
                        "locations": [{"physicalLocation": {"artifactLocation": {"uri": b["file"]}, "region": {"startLine": max(b.get("line") or 1, 1)}}}]})
    for v in r.get("rule_violations", []):
        results.append({"ruleId": "blast-radius/architecture-rule", "level": "warning",
                        "message": {"text": f"{v['rule']}: {v['source']} depends on {v['target']}"},
                        "locations": [{"physicalLocation": {"artifactLocation": {"uri": v["source"]}, "region": {"startLine": 1}}}]})
    sarif = {"version": "2.1.0", "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
             "runs": [{"tool": {"driver": {"name": "Blast Radius", "version": __version__, "rules": [
                 {"id": "blast-radius/impact", "shortDescription": {"text": "Change impact (blast radius)"}},
                 {"id": "blast-radius/broken-reference", "shortDescription": {"text": "Reference to code that no longer exists"}},
                 {"id": "blast-radius/architecture-rule", "shortDescription": {"text": "Architecture rule from blast.yml broken"}}]}},
                 "results": results}]}
    return json.dumps(sarif, indent=2)


def render(r: dict, fmt: str) -> str:
    return {"md": to_markdown, "markdown": to_markdown, "json": to_json, "sarif": to_sarif}[fmt](r)
