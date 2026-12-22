"""Which tests to run: test files that (directly or through other code) depend on the changed code."""
from __future__ import annotations

from .sources import match_any


def is_test(path: str, patterns) -> bool:
    name = path.rsplit("/", 1)[-1]
    return match_any(path, patterns) or match_any(name, [p for p in patterns if "/" not in p])


def suggest(impact: dict, all_files, cfg: dict) -> dict:
    pats = cfg.get("test_patterns", [])
    tests = [f for f in all_files if is_test(f, pats)]
    certain = [f for f in impact["direct"] + impact["indirect"] if f in tests]
    certain += [f for f in impact["changed"] if f in tests]
    possible = [f for f in impact.get("possible", []) if f in tests]
    hops = impact["hops"]
    return {
        "to_run": sorted(set(certain), key=lambda f: (hops.get(f, 0), f)),
        "maybe": sorted(set(possible) - set(certain)),
        "total_tests": len(tests),
        "untested_changed": not certain,
    }
