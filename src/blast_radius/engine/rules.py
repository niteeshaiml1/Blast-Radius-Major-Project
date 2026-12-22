"""Architecture rules from blast.yml, for example:

rules:
  - name: UI must not talk to the database
    from: "ui/**"
    to: "db/**"
"""
from __future__ import annotations

from .sources import match_glob


def check(edges, rules) -> list[dict]:
    out = []
    for r in rules or []:
        if not isinstance(r, dict) or "from" not in r or "to" not in r:
            continue
        for s, t in edges:
            if match_glob(s, r["from"]) and match_glob(t, r["to"]) and not (r.get("except") and match_glob(s, r["except"])):
                out.append({"rule": r.get("name") or f"{r['from']} must not depend on {r['to']}", "source": s, "target": t})
    return out
