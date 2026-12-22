"""Plain-language explanation built only from computed facts (works offline, no AI needed)."""
from __future__ import annotations


def _n(n, word, plural=None):
    return f"{n} {word if n == 1 else (plural or word + 's')}"


def _short(p: str) -> str:
    return p.split("::")[-1] if "::" in p else p.rsplit("/", 1)[-1]


def _names(items, k=3):
    items = list(items)
    s = ", ".join(_short(x) for x in items[:k])
    return s + (f" and {len(items) - k} more" if len(items) > k else "")


def explain(report: dict) -> dict:
    imp, risk, tests = report["impact"], report["risk"], report.get("tests") or {}
    changed = imp["changed"]
    if not changed:
        return {"source": "built-in", "headline": "Nothing changed, so nothing is affected.", "bullets": [],
                "what_to_do": [], "manager": "No change detected."}
    level, score = risk["level"], risk["score"]
    what = _names(report.get("changed_symbols_display") or changed)
    headline = (f"{level} risk ({score}/100): changing {what} can affect "
                f"{_n(imp['affected_count'], 'other file')}" + (f" ({imp['affected_percentage']}% of the project)." if imp["affected_count"] else "."))
    bullets = []
    for b in report.get("broken", [])[:3]:
        bullets.append(f"Confirmed problem: {b['file']} line {b['line']} {b['detail']}.")
    if imp["direct"]:
        bullets.append(f"{_n(len(imp['direct']), 'file')} {'uses' if len(imp['direct']) == 1 else 'use'} the changed code directly: {_names(imp['direct'])}.")
    if imp["indirect"]:
        far = max(imp["hops"].items(), key=lambda kv: kv[1])
        chain = " -> ".join(_short(x) for x in imp["paths"].get(far[0], [])[:5])
        bullets.append(f"{_n(len(imp['indirect']), 'more file')} {'depends' if len(imp['indirect']) == 1 else 'depend'} on it through other files; the longest chain is "
                       f"{far[1]} steps ({chain}).")
    if not imp["affected_count"]:
        bullets.append("No other file depends on the changed code, so the change looks contained.")
    if imp.get("possible"):
        bullets.append(f"{_n(len(imp['possible']), 'more file')} might be affected ({_names(imp['possible'])}); "
                       "this is a guess based on method names, not certain.")
    for f in (imp.get("functions") or [])[:2]:
        if f["affected_functions"]:
            bullets.append(f"`{f['name']}` is called by {_n(f['affected_functions'], 'function')} "
                           f"in {_n(f['affected_files'], 'other file')}.")
    if risk.get("critical_changed"):
        bullets.append(f"Critical area changed: {_names(risk['critical_changed'])}.")
    elif risk.get("critical_affected"):
        bullets.append(f"Critical code is affected: {_names(risk['critical_affected'])}.")
    for o in risk.get("overrides", []):
        if o["applied"]:
            bullets.append(f"Risk raised because: {o['reason'].lower()}.")
    for v in report.get("rule_violations", [])[:2]:
        bullets.append(f"Breaks the rule \"{v['rule']}\": {v['source']} depends on {v['target']}.")
    todo = []
    if tests.get("to_run"):
        todo.append(f"Run these tests: {_names(tests['to_run'], 5)}.")
    elif changed:
        todo.append("No test reaches this code. Add a test before merging" +
                    (", or run the whole suite." if tests.get("total_tests") else "; the project has no tests yet."))
    if imp["direct"]:
        todo.append(f"Review the direct users first: {_names(imp['direct'])}.")
    if risk.get("critical_changed"):
        todo.append("Ask a second person to review, because critical code changed.")
    todo.append("Remember static analysis cannot see dynamic calls (reflection, plugins, eval).")
    manager = (f"{level} risk. About {imp['affected_percentage']}% of the project could be affected"
               + (", including critical code" if risk.get("critical_changed") or risk.get("critical_affected") else "")
               + ". " + (f"{_n(len(tests['to_run']), 'test file')} should be run." if tests.get("to_run") else "No tests cover it."))
    return {"source": "built-in", "headline": headline, "bullets": bullets[:7], "what_to_do": todo, "manager": manager}
