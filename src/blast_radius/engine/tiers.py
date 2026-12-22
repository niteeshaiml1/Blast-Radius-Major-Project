"""Dynamic architecture tiers, inferred from import depth -- never from folder names.

A file's `dependency_depth` (see graph.compute_metrics) is the length of the longest chain of
things it depends on: a pure leaf that depends on nothing sits at depth 0, and an entrypoint that
pulls in a long chain of services sits at the top. Bucketing files by that single structural
signal gives horizontal tiers (entry -> domain -> leaf) without ever looking at a file's name or
folder. Folder-name keywords are only consulted afterwards, to put a human-readable hint on a tier
that already has its members decided -- they never choose which tier a file belongs to.
"""
from __future__ import annotations

from .graph import folder_of

MAX_TIERS = 5

# Vocabulary used only to label a tier after the fact, never to assign one.
_CATEGORIES: list[tuple[str, frozenset[str]]] = [
    # "main" and "app" are deliberately excluded: they're usually the whole project's root folder
    # (Maven's src/main/java, a Python app/ package) rather than a signal specific to one layer.
    ("entry", frozenset({"entry", "entries", "controller", "controllers", "route", "routes", "router", "routers",
                          "handler", "handlers", "api", "apis", "cli", "cmd", "command", "commands",
                          "endpoint", "endpoints", "views", "view", "pages"})),
    ("service", frozenset({"service", "services", "domain", "usecase", "usecases", "business", "logic", "core",
                            "application", "workflow", "workflows", "manager", "managers"})),
    ("leaf", frozenset({"model", "models", "schema", "schemas", "entity", "entities", "db", "database",
                         "repository", "repositories", "dao", "util", "utils", "helper", "helpers", "lib",
                         "common", "shared", "config", "constants", "types"})),
]


_NUMERALS = ["I", "II", "III", "IV", "V", "VI", "VII"]


def _rank_label(rank: int, n_tiers: int) -> str:
    if rank == 0:
        return "Entry / Orchestration"
    if rank == n_tiers - 1:
        return "Leaf / Utilities & Data"
    if n_tiers <= 3:
        return "Service / Domain Logic"
    numeral = _NUMERALS[rank - 1] if rank - 1 < len(_NUMERALS) else str(rank)
    return f"Service / Domain Logic {numeral}"


def _folder_words(path: str) -> set[str]:
    return set(folder_of(path).lower().replace("\\", "/").split("/")) - {"."}


def _label_hint(paths: list[str]) -> str | None:
    """A folder-keyword hint for a tier, only when one category clearly covers most of its files."""
    cat_files: dict[str, int] = {}
    cat_words: dict[str, set[str]] = {}
    matched_files = 0
    for p in paths:
        words = _folder_words(p)
        file_cat = None
        for cat, vocab in _CATEGORIES:
            found = words & vocab
            if found:
                cat_words.setdefault(cat, set()).update(found)
                file_cat = file_cat or cat
        if file_cat:
            cat_files[file_cat] = cat_files.get(file_cat, 0) + 1
            matched_files += 1
    if not cat_files or matched_files < max(2, len(paths) // 2):
        return None
    best_cat = max(cat_files, key=cat_files.get)
    words = sorted(cat_words.get(best_cat, ()))[:3]
    return ", ".join(words) if words else None


def infer_tiers(nodes: dict) -> dict:
    """nodes: {path: {...}} as produced by graph.compute_metrics()["nodes"] (needs dependency_depth, blast_size).

    Returns {"tiers": [{id, rank, label, depth_range, files}], "node_tier": {path: tier_id}}.
    Tiers are ordered top (rank 0, highest depth = entrypoints) to bottom (last rank, depth 0 = leaves).
    """
    if not nodes:
        return {"tiers": [], "node_tier": {}}

    depths = sorted({n["dependency_depth"] for n in nodes.values()})
    n_tiers = max(1, min(MAX_TIERS, len(depths)))
    # split the distinct depth *values* (not raw file counts) into n_tiers contiguous groups, so one
    # crowded depth cannot skew where a boundary falls.
    groups: list[list[int]] = [[] for _ in range(n_tiers)]
    for i, d in enumerate(depths):
        groups[i * n_tiers // len(depths)].append(d)
    groups.reverse()  # highest depths first: rank 0 = entry/top, last rank = leaf/bottom
    depth_to_rank = {d: rank for rank, g in enumerate(groups) for d in g}

    members: dict[int, list[str]] = {rank: [] for rank in range(n_tiers)}
    for path, n in nodes.items():
        members[depth_to_rank[n["dependency_depth"]]].append(path)

    tiers, node_tier = [], {}
    for rank in range(n_tiers):
        paths = sorted(members[rank], key=lambda p: -nodes[p].get("blast_size", 0))
        if not paths:
            continue
        depths_here = [nodes[p]["dependency_depth"] for p in paths]
        label = _rank_label(rank, n_tiers)
        hint = _label_hint(paths)
        tiers.append({
            "id": f"tier-{rank}", "rank": rank, "label": f"{label} ({hint})" if hint else label,
            "depth_range": [min(depths_here), max(depths_here)], "files": paths,
        })
        for p in paths:
            node_tier[p] = f"tier-{rank}"
    return {"tiers": tiers, "node_tier": node_tier}
