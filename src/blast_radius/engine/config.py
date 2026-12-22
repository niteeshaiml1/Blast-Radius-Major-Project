"""Project settings, read from an optional `blast.yml` at the project root.

Every key is optional; anything missing falls back to the defaults below, so a project with no
blast.yml behaves exactly like one with the example file.
"""
from __future__ import annotations

import copy
import os
from typing import Any

try:  # PyYAML is a normal dependency, but the engine still works without it.
    import yaml
except ImportError:  # pragma: no cover
    yaml = None

CONFIG_FILE = "blast.yml"

DEFAULTS: dict[str, Any] = {
    # Risk score = weighted average of indicators (each 0..1), scaled to 0..100.
    "weights": {
        "direct_ratio": 2.0, "transitive_ratio": 3.0, "fan_in": 2.0, "fan_out": 0.5, "depth": 1.0,
        "centrality": 1.0, "cycle": 1.5, "symbol_ratio": 3.0, "criticality": 3.0, "broken_refs": 4.0,
        "untested": 1.5, "churn": 1.0,
    },
    "thresholds": {"moderate": 20, "high": 40, "critical": 60},
    # A file or function whose path or name contains one of these words is treated as critical.
    "critical_patterns": ["auth", "permission", "security", "payment", "billing", "login", "password",
                          "token", "crypto", "secret"],
    # Extra folders/files to skip (gitignore-style patterns). .gitignore and .blastignore are read too.
    "ignore": [],
    # Which files count as tests (glob patterns on the relative path).
    "test_patterns": ["test_*.py", "*_test.py", "tests/**", "test/**", "**/tests/**", "**/test/**",
                      "*.test.*", "*.spec.*", "**/__tests__/**", "*_test.go", "*Test.java", "*Tests.java"],
    # Business domains shown in the dashboard: {Domain name: [glob patterns]}. Optional; without it the
    # domains are inferred from folder structure. Purely presentational -- it never changes the risk score.
    "domains": {},
    # Architecture rules checked on every analysis, e.g. {"name": "UI must not use the DB",
    # "from": "ui/**", "to": "db/**"}.
    "rules": [],
    # Extra edges static analysis cannot see (plugins, reflection): {"from": "a.py", "to": "b.py"}.
    "manual_edges": [],
    # Plain-language explanations. provider: none | ollama | openai | anthropic
    "ai": {"provider": "none", "model": "", "base_url": "", "api_key_env": "", "send_code": False},
    # CI gate used by `blast diff --fail-on` when the flag is not given.
    "fail_on": "critical",
    "limits": {"max_files": 5000, "max_file_bytes": 1_500_000, "max_total_bytes": 80_000_000},
}

LEVELS = ["Low", "Moderate", "High", "Critical"]


def _merge(base: dict, extra: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (extra or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def validate(cfg: dict) -> list[str]:
    """Return human-readable problems (empty list = fine)."""
    problems = []
    w = cfg.get("weights", {})
    for k, v in w.items():
        if not isinstance(v, (int, float)) or v < 0:
            problems.append(f"weights.{k} must be a number >= 0")
    if sum(v for v in w.values() if isinstance(v, (int, float))) <= 0:
        problems.append("at least one weight must be above 0")
    th = cfg.get("thresholds", {})
    try:
        if not (0 <= th["moderate"] <= th["high"] <= th["critical"] <= 100):
            problems.append("thresholds must satisfy 0 <= moderate <= high <= critical <= 100")
    except (KeyError, TypeError):
        problems.append("thresholds need numeric moderate, high and critical")
    if str(cfg.get("fail_on", "critical")).capitalize() not in LEVELS + ["None"]:
        problems.append("fail_on must be one of low, moderate, high, critical, none")
    for r in cfg.get("rules", []):
        if not isinstance(r, dict) or "from" not in r or "to" not in r:
            problems.append("each rule needs 'from' and 'to' patterns")
    if cfg.get("ai", {}).get("provider", "none") not in ("none", "ollama", "openai", "anthropic"):
        problems.append("ai.provider must be none, ollama, openai or anthropic")
    return problems


def load(root: str | None, overrides: dict | None = None) -> dict:
    data: dict = {}
    if root:
        path = os.path.join(root, CONFIG_FILE)
        if os.path.isfile(path) and yaml is not None:
            try:
                with open(path, encoding="utf-8") as fh:
                    data = yaml.safe_load(fh) or {}
            except Exception:  # a broken blast.yml must never break the analysis
                data = {}
    cfg = _merge(DEFAULTS, data if isinstance(data, dict) else {})
    if overrides:
        cfg = _merge(cfg, overrides)
    if validate(cfg):
        bad = validate(cfg)
        cfg = _merge(DEFAULTS, {"ai": cfg.get("ai", {})})
        cfg["config_errors"] = bad
    return cfg


def dump(cfg: dict) -> str:
    clean = {k: v for k, v in cfg.items() if k in DEFAULTS}
    if yaml is None:  # pragma: no cover
        import json
        return json.dumps(clean, indent=2)
    return yaml.safe_dump(clean, sort_keys=False)

