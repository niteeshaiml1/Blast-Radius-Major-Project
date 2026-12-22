"""Sync docs/PRODUCT-GUIDE.md with the redesigned screens (text-only edits, images already updated)."""
import io

P = r"C:\Users\nitee\Downloads\Blast-Radius-main\Blast-Radius-main\docs\PRODUCT-GUIDE.md"
t = io.open(P, encoding="utf-8").read()

pairs = [
    (
        "- Layered left-to-right layout: a node is placed to the right of everything it depends on, so reading\n"
        "  left→right follows the direction of dependency.\n"
        "- Arrow **A → B** means \"at least one file in A imports a file in B\". Thickness grows with the number of\n"
        "  underlying imports; dashed arrows are name-matched (\"possible\") links.",
        "- **Large, data-carrying nodes.** Every domain node shows four live counters — modules, files, incoming\n"
        "  dependencies, outgoing dependencies — so the map is readable without opening anything.\n"
        "- **A balanced grid fills the canvas.** For small graphs (up to 12 nodes) the layout is a balanced 2–4\n"
        "  column grid with evenly spaced cells, so nodes are big and never bunch into one strip.\n"
        "- Arrow **A → B** means \"at least one file in A imports a file in B\". Thickness scales with the number of\n"
        "  aggregated imports, a pill prints the count, and dashed arrows are name-matched (\"possible\") links.",
    ),
    (
        "- The **inspector** on the right shows incoming/outgoing counts and the specific neighbours.",
        "- The **inspector** on the right shows a stat strip (modules / files / in / out), incoming and outgoing\n"
        "  counts, the specific neighbours and any impact state. With nothing selected it shows level statistics\n"
        "  (nodes, dependencies, confirmed vs possible, most-depended-on component) instead of an empty panel.",
    ),
    (
        "Click a domain to see its modules only. Cross-domain context appears as dashed **context nodes** rather\n"
        "than expanding unrelated areas — the view stays readable while you keep the connection you came for.",
        "Click a domain to see its modules only. Cross-domain context appears as dashed **context nodes** rather\n"
        "than expanding unrelated areas — the view stays readable while you keep the connection you came for.\n"
        "The header carries a **level chip** (Level 2 · Modules) so you always know where you are.",
    ),
    (
        "| Block | What it shows |\n"
        "|---|---|\n"
        "| **Risk assessment** | 0–100 score, level, and the reasons behind it |\n"
        "| **Blast radius** | direct / indirect / business areas affected / maximum depth |\n"
        "| **What to do** | the engine's concrete recommendations |\n"
        "| **Why each component is affected** | per file: its business area, hop distance, and the actual chain (`handle_loan → apply_loan`) |\n"
        "| **Tests to run** | which test files reach the changed code, or a warning that none do |",
        "| Section | What it shows |\n"
        "|---|---|\n"
        "| **Impact summary** | the generated sentence plus files affected, business areas, depth and analysis time |\n"
        "| **Risk assessment** | a 168 px gauge, the classification, and horizontal bars showing the points each signal contributed |\n"
        "| **Blast radius** | four large counters: direct, indirect, business areas, maximum depth |\n"
        "| **Ripple flow** | Changed → Direct → Indirect → Extended as columns, with play, step, show-all, reset and a speed slider |\n"
        "| **Evidence** | why each component is affected, the real chain (`handle_loan ← apply_loan`), recommended actions and tests |",
    ),
]

missing = []
for old, new in pairs:
    if old not in t:
        missing.append(old.splitlines()[0][:60])
    t = t.replace(old, new)

io.open(P, "w", encoding="utf-8", newline="\n").write(t)
print("updated:", len(pairs) - len(missing), "/", len(pairs))
for m in missing:
    print("  NOT FOUND:", m)
