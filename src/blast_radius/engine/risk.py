"""Transparent risk score from 0 to 100. A heuristic indicator, not a probability of failure.

    score = 100 * sum(weight_i * x_i) / sum(weight_i)        each indicator x_i is between 0 and 1

Indicator        What it measures
direct_ratio     files that use the changed code directly / other files
transitive_ratio all affected files / other files
fan_in           most incoming links of a changed file / other files
fan_out          most outgoing links of a changed file / other files
depth            longest chain of affected files / deepest chain in the project
centrality       how connected the changed file is (degree centrality)
cycle            1 if a changed file is part of a circular dependency
symbol_ratio     affected functions / all functions (function-level analysis only)
criticality      1 if critical code (auth, payment...) changed, 0.6 if it is only affected
broken_refs      1 if the change leaves imports pointing at things that no longer exist, or a syntax error
untested         1 if no test file reaches the changed code (nothing would catch a mistake)
churn            how often the changed files were edited and bug-fixed in the last 90 days (git history)

Ratios (the first five indicators and symbol_ratio) go through a square root: the first affected files
matter most, so 25% of the project affected counts as 0.5, not 0.25.

Policy floors raise the level (never lower it) and are listed in `overrides`, so every point is explained.
"""
from __future__ import annotations

from .config import DEFAULTS, LEVELS
from .impact import is_critical

LABELS = {
    "direct_ratio": "Files that use it directly", "transitive_ratio": "All affected files",
    "fan_in": "Incoming links (fan-in)", "fan_out": "Outgoing links (fan-out)", "depth": "Chain depth",
    "centrality": "How central it is", "cycle": "Inside a circular dependency", "symbol_ratio": "Affected functions",
    "criticality": "Critical area (auth, payment...)", "broken_refs": "Broken references / syntax errors",
    "untested": "No test reaches the change", "churn": "Frequently changed / bug-fixed",
}


def level_of(score: float, th: dict) -> str:
    if score >= th["critical"]:
        return "Critical"
    if score >= th["high"]:
        return "High"
    if score >= th["moderate"]:
        return "Moderate"
    return "Low"


def level_rank(level: str) -> int:
    return LEVELS.index(level.capitalize()) if level and level.capitalize() in LEVELS else -1


def assess(metrics: dict, impact: dict, cfg: dict, *, broken: int = 0, tests: dict | None = None,
           churn: dict | None = None) -> dict:
    w = {**DEFAULTS["weights"], **cfg.get("weights", {})}
    th = {**DEFAULTS["thresholds"], **cfg.get("thresholds", {})}
    patterns = cfg.get("critical_patterns", DEFAULTS["critical_patterns"])
    nodes = metrics["nodes"]
    n = max(len(nodes) - 1, 1)
    changed = [c for c in impact["changed"] if c in nodes]
    ch = [nodes[c] for c in changed]
    maxd = max(metrics["stats"]["max_dependency_depth"], 1)
    in_cycle = {f for grp in metrics["circular_dependencies"] for f in grp}
    clamp = lambda x: max(0.0, min(1.0, float(x)))
    root = lambda x: clamp(x) ** 0.5
    mx = lambda key: max((c[key] for c in ch), default=0)

    crit_changed = sorted({c for c in changed if is_critical(c, patterns)} |
                          {f["file"] + "::" + f["name"] for f in impact.get("functions", []) if f["critical"]})
    affected = impact["direct"] + impact["indirect"]
    crit_affected = sorted(f for f in affected if is_critical(f, patterns))
    raw = {
        "direct_ratio": (len(impact["direct"]), root(len(impact["direct"]) / n)),
        "transitive_ratio": (impact["affected_count"], root(impact["affected_count"] / n)),
        "fan_in": (mx("fan_in"), root(mx("fan_in") / n)),
        "fan_out": (mx("fan_out"), root(mx("fan_out") / n)),
        "depth": (impact["depth"], clamp(impact["depth"] / maxd)),
        "centrality": (mx("degree_centrality"), clamp(mx("degree_centrality"))),
        "cycle": (int(any(c in in_cycle for c in changed)), float(any(c in in_cycle for c in changed))),
        "symbol_ratio": (0, 0.0),
        "criticality": (len(crit_changed) or len(crit_affected), 1.0 if crit_changed else 0.6 if crit_affected else 0.0),
        "broken_refs": (broken, 1.0 if broken else 0.0),
        "untested": (0, 0.0),
        "churn": (0, 0.0),
    }
    if impact.get("level") == "function":
        eff = impact["affected_function_count"] + 0.5 * impact["possible_function_count"]
        raw["symbol_ratio"] = (impact["affected_function_count"], root(eff / max(impact["function_total"] - 1, 1)))
    if tests is not None and changed:
        raw["untested"] = (int(not tests["to_run"]), 0.0 if tests["to_run"] else 1.0)
    if churn:
        commits = max((churn.get(c, {}).get("commits", 0) for c in changed), default=0)
        fixes = max((churn.get(c, {}).get("fixes", 0) for c in changed), default=0)
        raw["churn"] = (commits, clamp(0.6 * min(commits / 10, 1) + 0.4 * min(fixes / 3, 1)))
    total_w = sum(w.values()) or 1
    contributions = {k: {"label": LABELS[k], "raw": v[0], "normalized": round(v[1], 3), "weight": w.get(k, 0),
                         "points": round(100 * w.get(k, 0) * v[1] / total_w, 1)} for k, v in raw.items()}
    base = round(sum(c["points"] for c in contributions.values()), 1)

    floors = []
    if broken:
        floors.append(("The change leaves broken references or a syntax error behind (confirmed, not a guess)", th["critical"]))
    if crit_changed:
        share = (raw["symbol_ratio"][1] if impact.get("level") == "function" else raw["transitive_ratio"][1]) ** 2
        if share >= 0.25:
            floors.append((f"Critical code changed and about {round(100 * share)}% of the project depends on it", th["critical"]))
        elif impact["affected_count"]:
            floors.append(("Critical code changed and other code depends on it", th["high"]))
        else:
            floors.append(("Critical code changed", th["moderate"]))
    score = round(min(100.0, max([base] + [f[1] for f in floors])), 1)
    level = level_of(score, th)
    top = sorted(((k, c) for k, c in contributions.items() if c["points"] > 0), key=lambda kv: -kv[1]["points"])[:4]
    return {
        "score": score, "base_score": base, "level": level, "thresholds": th,
        "contributions": contributions,
        "overrides": [{"reason": r, "minimum": m, "applied": m > base} for r, m in floors],
        "reasons": [f"{c['label']}: {c['raw']} (+{c['points']} points)" for _, c in top],
        "critical_changed": crit_changed, "critical_affected": crit_affected,
    }
