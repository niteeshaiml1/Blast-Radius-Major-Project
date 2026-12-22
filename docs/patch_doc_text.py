"""Normalise mojibake in build_product_doc.py, then apply the redesigned-UI text updates."""
import io
import re

P = r"C:\Users\nitee\Downloads\Blast-Radius-main\Blast-Radius-main\docs\build_product_doc.py"
t = io.open(P, encoding="utf-8").read()

FIX = {
    "â€”": "—", "â€“": "–", "â€¦": "…", "â€œ": "\u201c", "â€\x9d": "\u201d",
    "Â·": "·", "â†’": "→", "â†": "←", "âœ•": "\u2715", "Â ": " ",
}
for bad, good in FIX.items():
    t = t.replace(bad, good)

pairs = [
    (
        'figure("03-domains.png", "Figure 3 — Level 1: nodes are business areas, not files. '
        'Arrows point from dependent to dependency.")',
        'figure("03-domains.png", "Figure 3 — Level 1: large business-domain nodes with live counts. '
        'Arrows point from dependent to dependency; the pill shows how many links are aggregated.")',
    ),
    (
        'bullet("everything unrelated dims and the direct neighbours light up.", bold_prefix="Hover — ")',
        'bullet("every node carries four live counters: modules, files, incoming and outgoing '
        'dependencies. The graph is readable without opening anything.", bold_prefix="Node contents — ")\n'
        'bullet("everything unrelated dims and the direct neighbours light up; edges thicken with '
        'dependency weight and carry a count pill.", bold_prefix="Hover — ")',
    ),
    (
        'figure("07-impact-sentence.png", "Figure 7 — Change impact: a plain-language sentence first, '
        'the evidence underneath.")',
        'figure("07-impact-sentence.png", "Figure 7 — Change impact: the written summary first, then '
        'risk, blast radius, the ripple flow and the evidence.")',
    ),
    ('    ["Block", "What it shows"],', '    ["Section", "What it shows"],'),
    (
        '        ("Risk assessment", "0–100 score, level, and the reasons behind it"),\n'
        '        ("Blast radius", "direct / indirect / business areas affected / maximum depth"),\n'
        "        (\"What to do\", \"the engine's concrete recommendations\"),\n"
        '        ("Why each component is affected", "per file: business area, hop distance, and the '
        'actual chain (handle_loan → apply_loan)"),\n'
        '        ("Tests to run", "which test files reach the changed code, or a warning that none do"),',
        '        ("Impact summary", "the generated sentence, with files affected, business areas, '
        'depth and analysis time"),\n'
        '        ("Risk assessment", "a large gauge, the classification, and bars showing the points '
        'each signal contributed"),\n'
        '        ("Blast radius", "four large counters: direct, indirect, business areas, maximum depth"),\n'
        '        ("Ripple flow", "Changed, Direct, Indirect and Extended as columns, with play, step, '
        'show all, reset and a speed slider"),\n'
        '        ("Evidence", "why each component is affected, the real chain, recommended actions and '
        'tests to run"),',
    ),
]

missing = []
for old, new in pairs:
    if old not in t:
        missing.append(old[:60])
    t = t.replace(old, new)

io.open(P, "w", encoding="utf-8", newline="\n").write(t)
print("updated:", len(pairs) - len(missing), "/", len(pairs))
for m in missing:
    print("  NOT FOUND:", m)
