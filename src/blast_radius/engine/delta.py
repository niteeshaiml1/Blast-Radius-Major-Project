"""Before/after comparison (the Refactor Report Card): did a change make the architecture better or worse?"""
from __future__ import annotations

from .risk import level_rank


def _tag(before, after, lower_is_better=True):
    if before is None or after is None:
        return "n/a"
    if before == after:
        return "unchanged"
    return "improved" if (after < before) == lower_is_better else "worsened"


def _row(metric, before, after):
    return {"metric": metric, "before": before, "after": after,
            "change": (after - before) if isinstance(before, (int, float)) and isinstance(after, (int, float)) else None,
            "tag": _tag(before, after)}


def _level_row(metric, before, after):
    b, a = level_rank(before), level_rank(after)
    return {"metric": metric, "before": before, "after": after, "change": None,
            "tag": "unchanged" if a == b else ("improved" if a < b else "worsened")}


def compare(before: dict, after: dict, focus: list[str] | None = None) -> dict:
    """before/after: {"graph", "metrics", "impact"?, "risk"?}. focus: files whose own blast radius to compare."""
    bg, ag = before["graph"], after["graph"]
    bs, as_ = before["metrics"]["stats"], after["metrics"]["stats"]
    rows = []
    if before.get("impact") and after.get("impact"):
        rows += [_row("Files affected by this change", before["impact"]["affected_count"], after["impact"]["affected_count"]),
                 _row("Longest chain of affected files", before["impact"]["depth"], after["impact"]["depth"])]
    if before.get("risk") and after.get("risk"):
        rows.append(_level_row("Risk level", before["risk"]["level"], after["risk"]["level"]))
        rows.append(_row("Risk score", before["risk"]["score"], after["risk"]["score"]))
    file_rows = []
    targets = list(focus or [])
    changed_preds = []
    for f in set(bg.nodes) | set(ag.nodes):
        a = set(bg.predecessors(f)) if f in bg else set()
        b = set(ag.predecessors(f)) if f in ag else set()
        if a != b:
            changed_preds.append((-len(a ^ b), f))
    targets += [f for _, f in sorted(changed_preds) if f not in targets][:3]
    for f in targets[:4]:
        b = before["metrics"]["nodes"].get(f, {}).get("blast_size")
        a = after["metrics"]["nodes"].get(f, {}).get("blast_size")
        if b is not None or a is not None:
            file_rows.append(_row(f"Files affected if {f.rsplit('/', 1)[-1]} changes", b, a))
    project_rows = [
        _row("Largest blast radius in the project", bs["max_blast"], as_["max_blast"]),
        _row("Total blast surface (sum of all radii)", bs["blast_surface"], as_["blast_surface"]),
        _row("Deepest dependency chain", bs["max_dependency_depth"], as_["max_dependency_depth"]),
        _row("Circular dependency groups", bs["cycles"], as_["cycles"]),
    ]
    be, ae = set(bg.edges), set(ag.edges)
    tags = [r["tag"] for r in rows + file_rows + project_rows]
    better, worse = tags.count("improved"), tags.count("worsened")
    verdict = "improved" if better > worse else "worsened" if worse > better else ("mixed" if better else "unchanged")
    bits = [f"{r['metric'].lower()}: {r['before']} to {r['after']}" for r in (rows + file_rows + project_rows)
            if r["tag"] in ("improved", "worsened")][:3]
    lead = {"improved": "Architecture improved", "worsened": "Architecture worsened", "mixed": "Mixed result",
            "unchanged": "No architectural change"}[verdict]
    summary = lead + (": " + "; ".join(bits) + "." if bits else ": only the contents changed, not the dependencies.")
    return {"verdict": verdict, "summary": summary, "rows": rows, "file_rows": file_rows, "project_rows": project_rows,
            "edges_added": sorted(map(list, ae - be))[:40], "edges_removed": sorted(map(list, be - ae))[:40],
            "links_before": bs["edges"], "links_after": as_["edges"]}
