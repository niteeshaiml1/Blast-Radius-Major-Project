"""Build the illustrated Blast Radius product document (DOCX) from the captured screenshots."""
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(r"C:\Users\nitee\Downloads\Blast-Radius-main\Blast-Radius-main")
SHOTS = ROOT / "docs" / "screenshots"
OUT = ROOT / "docs" / "Blast-Radius-Product-Documentation.docx"

NAVY = RGBColor(0x0B, 0x2A, 0x4A)
CYAN = RGBColor(0x0E, 0x74, 0x90)
GREY = RGBColor(0x55, 0x60, 0x6E)
BLACK = RGBColor(0x1A, 0x1A, 0x1A)

doc = Document()

# ---------------------------------------------------------------- base styles
styles = doc.styles
normal = styles["Normal"]
normal.font.name = "Calibri"
normal.font.size = Pt(10.5)
normal.font.color.rgb = BLACK
normal.paragraph_format.space_after = Pt(7)
normal.paragraph_format.line_spacing = 1.15

for name, size, color, before, after in (
    ("Title", 30, NAVY, 0, 6),
    ("Heading 1", 19, NAVY, 20, 8),
    ("Heading 2", 13.5, CYAN, 14, 5),
    ("Heading 3", 11.5, BLACK, 10, 4),
):
    st = styles[name]
    st.font.name = "Calibri"
    st.font.size = Pt(size)
    st.font.color.rgb = color
    st.font.bold = True
    st.paragraph_format.space_before = Pt(before)
    st.paragraph_format.space_after = Pt(after)

sec = doc.sections[0]
sec.top_margin = Inches(0.8)
sec.bottom_margin = Inches(0.75)
sec.left_margin = Inches(0.85)
sec.right_margin = Inches(0.85)
USABLE = Inches(6.8)


def hr(paragraph):
    p = paragraph._p
    pPr = p.get_or_add_pPr()
    pbdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "6")
    bottom.set(qn("w:color"), "C9D3DF")
    bottom.set(qn("w:space"), "4")
    pbdr.append(bottom)
    pPr.append(pbdr)


def shade(cell, hex_fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tcPr.append(shd)


def para(text="", size=None, bold=False, italic=False, color=None, space_after=None, align=None):
    p = doc.add_paragraph()
    run = p.add_run(text)
    run.bold = bold
    run.italic = italic
    if size:
        run.font.size = Pt(size)
    if color:
        run.font.color.rgb = color
    if space_after is not None:
        p.paragraph_format.space_after = Pt(space_after)
    if align:
        p.alignment = align
    return p


def bullet(text, bold_prefix=None):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_after = Pt(3)
    if bold_prefix:
        r = p.add_run(bold_prefix)
        r.bold = True
        p.add_run(text)
    else:
        p.add_run(text)
    return p


def numbered(text):
    p = doc.add_paragraph(style="List Number")
    p.paragraph_format.space_after = Pt(3)
    p.add_run(text)
    return p


def figure(name, caption, width=USABLE):
    path = SHOTS / name
    if not path.exists():
        raise FileNotFoundError(path)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(3)
    p.add_run().add_picture(str(path), width=width)
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_after = Pt(12)
    r = cap.add_run(caption)
    r.italic = True
    r.font.size = Pt(8.5)
    r.font.color.rgb = GREY
    return p


def table(headers, rows, widths=None, header_fill="0B2A4A"):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = t.rows[0].cells
    for i, h in enumerate(headers):
        hdr[i].text = ""
        p = hdr[i].paragraphs[0]
        p.paragraph_format.space_after = Pt(2)
        run = p.add_run(h)
        run.bold = True
        run.font.size = Pt(9)
        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        shade(hdr[i], header_fill)
    for row in rows:
        cells = t.add_row().cells
        for i, val in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            p.paragraph_format.space_after = Pt(2)
            run = p.add_run(str(val))
            run.font.size = Pt(9)
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Inches(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(4)
    return t


def note_box(text, fill="EEF4F9"):
    t = doc.add_table(rows=1, cols=1)
    t.style = "Table Grid"
    cell = t.rows[0].cells[0]
    cell.text = ""
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(2)
    run = p.add_run(text)
    run.font.size = Pt(9.5)
    run.font.color.rgb = RGBColor(0x1F, 0x33, 0x48)
    shade(cell, fill)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def code_block(lines):
    t = doc.add_table(rows=1, cols=1)
    t.style = "Table Grid"
    cell = t.rows[0].cells[0]
    cell.text = ""
    shade(cell, "F3F5F8")
    first = True
    for line in lines:
        p = cell.paragraphs[0] if first else cell.add_paragraph()
        first = False
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.0
        run = p.add_run(line)
        run.font.name = "Consolas"
        run.font.size = Pt(8.5)
        run.font.color.rgb = RGBColor(0x22, 0x2B, 0x36)
    doc.add_paragraph().paragraph_format.space_after = Pt(4)


def page_break():
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


# ---------------------------------------------------------------- cover
p = doc.add_paragraph()
p.paragraph_format.space_before = Pt(90)
p.add_run("BLAST RADIUS").font.size = Pt(11)
p.runs[0].font.bold = True
p.runs[0].font.color.rgb = CYAN
p.runs[0].font.name = "Calibri"

title = doc.add_paragraph()
title.paragraph_format.space_after = Pt(4)
tr = title.add_run("Automated Code Architecture\n& Blast-Radius Visualizer")
tr.font.size = Pt(32)
tr.font.bold = True
tr.font.color.rgb = NAVY

sub = doc.add_paragraph()
sub.paragraph_format.space_after = Pt(20)
sr = sub.add_run("Before you change code, see what it could break.")
sr.font.size = Pt(14)
sr.font.italic = True
sr.font.color.rgb = GREY
hr(sub)

para("An illustrated technical document describing what the product does, how every screen works, "
     "how the analysis engine produces its results, and how to verify it.",
     size=11, color=GREY, space_after=26)

figure("03-domains.png", "The business architecture map: software domains, not file paths.")

meta = doc.add_table(rows=0, cols=2)
for k, v in (
    ("Project", "B.Tech major project"),
    ("Type", "Local-first static-analysis platform"),
    ("Stack", "Python 3.10+, FastAPI, NetworkX, tree-sitter, SQLite, React 19, Sigma.js"),
    ("Licence", "MIT"),
    ("Document", "Product guide with screenshots"),
):
    cells = meta.add_row().cells
    cells[0].text = ""
    rk = cells[0].paragraphs[0].add_run(k)
    rk.bold = True
    rk.font.size = Pt(9)
    rk.font.color.rgb = GREY
    cells[1].text = ""
    rv = cells[1].paragraphs[0].add_run(v)
    rv.font.size = Pt(9)
    cells[0].width = Inches(1.3)
    cells[1].width = Inches(5.4)

page_break()

# ---------------------------------------------------------------- contents
doc.add_heading("Contents", level=1)
toc = [
    ("1", "What the product does"),
    ("2", "Quick start"),
    ("3", "The interface, screen by screen"),
    ("3.1", "Homepage"),
    ("3.2", "Project overview"),
    ("3.3", "Business architecture — level 1: domains"),
    ("3.4", "Level 2: modules"),
    ("3.5", "Level 3: files"),
    ("3.6", "Level 4: functions"),
    ("3.7", "Change impact — the signature screen"),
    ("3.8", "Impact heatmap"),
    ("3.9", "Dependency paths"),
    ("3.10", "Before / after comparison"),
    ("3.11", "Live monitoring"),
    ("3.12", "History & reports"),
    ("3.13", "Architecture health"),
    ("4", "How it works internally"),
    ("5", "The risk score"),
    ("6", "Configuration (blast.yml)"),
    ("7", "Architecture of the codebase"),
    ("8", "API reference"),
    ("9", "Testing and verification"),
    ("10", "Known limits"),
]
for num, label in toc:
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.left_indent = Inches(0.0 if "." not in num else 0.3)
    rn = p.add_run(f"{num}   ")
    rn.font.size = Pt(9.5)
    rn.font.color.rgb = GREY
    rl = p.add_run(label)
    rl.font.size = Pt(10.5 if "." not in num else 10)
    rl.bold = "." not in num
    rl.font.color.rgb = NAVY if "." not in num else BLACK

page_break()

# ---------------------------------------------------------------- 1
doc.add_heading("1. What the product does", level=1)
para("Most tools show you a dependency graph. A dependency graph of a real project is a hairball: hundreds "
     "of files, framework imports drawn with the same visual weight as your own business code, and no "
     "vocabulary a project manager or an examiner can follow.")
para("Blast Radius answers four questions, in this order:")

table(
    ["Question", "Where the answer lives"],
    [
        ("What does this system look like, in business terms?", "Business architecture — domain → module → file → function"),
        ("What happens if I change this?", "Change impact — a sentence first, then the evidence"),
        ("Why is that component affected?", "Real dependency paths, shown node by node"),
        ("What must I do before merging?", "Tests to run, and a risk score with every point explained"),
    ],
    widths=[2.7, 4.1],
)

note_box("Everything shown in this document was produced by the running application analysing real source "
         "files. No screen is mocked and no number is hand-written.")

# ---------------------------------------------------------------- 2
doc.add_heading("2. Quick start", level=1)
code_block([
    "cd C:\\Users\\nitee\\Downloads\\Blast-Radius-main",
    ".\\venv\\Scripts\\blast.exe serve",
    "",
    "  Blast Radius 1.0.0 is running at http://127.0.0.1:8765",
])
para("Then open http://127.0.0.1:8765 in a browser.")
para("Other ways in:", bold=True, space_after=3)
table(
    ["Method", "Command"],
    [
        ("One-click (Windows)", "double-click start.bat — creates its own .venv"),
        ("Any OS, by hand", "pip install -e .  then  blast serve"),
        ("Command line only", "blast whatif . src/auth.py  ·  blast diff . --base main  ·  blast analyze ."),
        ("Docker", "CODE_DIR=/path/to/project docker compose up"),
    ],
    widths=[1.6, 5.2],
)
para("Requirements: Python 3.10 or newer. The dashboard ships pre-built; Node.js is only needed to modify "
     "the interface.", size=9.5, color=GREY)

page_break()

# ---------------------------------------------------------------- 3
doc.add_heading("3. The interface, screen by screen", level=1)

doc.add_heading("3.1  Homepage", level=2)
figure("14-home.png", "Figure 1 — Homepage: one headline, one primary action, two quiet alternatives.")
para("The entry point states the product in one line — “Understand your code before you change it” — and offers a "
     "single primary action: paste a GitHub repository URL and press Analyze repository. The address is validated "
     "before anything is sent, and progress is reported in three stages: connecting, downloading, analysing.")
para("Two deliberately quieter alternatives sit underneath: open a local folder, or upload a ZIP. Both use the same "
     "analysis engine. A single “Try interactive demo” action loads the bundled banking sample, and recent projects "
     "appear as a compact list — not a wall of cards.")

doc.add_heading("3.2  Project overview", level=2)
figure("02-overview.png", "Figure 2 — Project overview: the landing screen after loading a project — deliberately not a graph.")
para("Key elements of this screen:")
bullet("files analysed, business areas, dependency links (resolved versus name-guessed) and count of "
       "architecture issues.", bold_prefix="KPI row — ")
bullet("a paragraph generated from counted facts, for example “bank_demo is organised into 8 business "
       "areas: Customer Accounts, Shared, Administration… The largest is Customer Accounts (5 files)… "
       "Changes inside Shared would ripple widest: 4 files in other areas reference it.”",
       bold_prefix="“What this project looks like” — ")
bullet("click any card to jump straight into that area of the architecture map.", bold_prefix="Domain cards — ")
bullet("capabilities inferred from verb-like function names, each with its file, function and caller count.",
       bold_prefix="Business capabilities — ")
bullet("cycles, broken references, uncovered widely-used files, and the number of external packages hidden "
       "from the business view.", bold_prefix="Project health — ")
bullet("a seven-step walkthrough for the viva that uses the real sample and the real engine.",
       bold_prefix="Guided demo — ")

page_break()

doc.add_heading("3.3  Business architecture — level 1: domains", level=2)
figure("03-domains.png", "Figure 3 — Level 1: large business-domain nodes with live counts. Arrows point from dependent to dependency; the pill shows how many links are aggregated.")
para("This is the core visualisation. How to read it:")
bullet("a node is placed to the right of everything it depends on, so reading left to right follows the "
       "direction of dependency.", bold_prefix="Layered layout — ")
bullet("A → B means at least one file in A imports a file in B. Thickness grows with the number of "
       "underlying imports; dashed arrows are name-matched “possible” links.", bold_prefix="Arrows — ")
bullet("every node carries four live counters: modules, files, incoming and outgoing dependencies. The graph is readable without opening anything.", bold_prefix="Node contents — ")
bullet("everything unrelated dims and the direct neighbours light up; edges thicken with dependency weight and carry a count pill.", bold_prefix="Hover — ")
bullet("incoming and outgoing counts plus the specific neighbours of the hovered node.",
       bold_prefix="Inspector (right) — ")
bullet("jumps to any domain, module, file or function and lands you at the correct level.",
       bold_prefix="Search — ")
bullet("toggles possible links, and reveals the external packages that are hidden from the map on purpose.",
       bold_prefix="Legend — ")

doc.add_heading("3.4  Level 2: modules", level=2)
figure("04-modules.png", "Figure 4 — Level 2: the modules of the selected domain only; other domains appear as dashed context nodes.")
para("Clicking a domain replaces the view with that domain's modules. Cross-domain relationships are kept "
     "as compact dashed context nodes instead of expanding unrelated areas, so the connection that brought "
     "you here is never lost while the view stays readable. Breadcrumbs at the top always return you one "
     "level up.")

page_break()

doc.add_heading("3.5  Level 3: files", level=2)
figure("05-files.png", "Figure 5 — Level 3: the files of the selected module and their real file-to-file dependencies.")
para("Clicking a module shows its files with their genuine file-level edges. Files outside the module are "
     "included as context nodes, so no dependency is silently dropped from the picture.")

doc.add_heading("3.6  Level 4: functions", level=2)
figure("06-functions.png", "Figure 6 — Level 4: functions of the selected file and the call edges the parser actually found.")
para("Clicking a file shows its functions and the call relationships the analysis engine resolved. "
     "Cross-file callers are drawn as context nodes. Relationships the engine could not resolve are not "
     "drawn at all — they are never invented to make the picture look complete.")

page_break()

doc.add_heading("3.7  Change impact — the signature screen", level=2)
figure("07-impact-sentence.png", "Figure 7 — Change impact: the written summary first, then risk, blast radius, the ripple flow and the evidence.")
para("Pick a file or a function, or run a simulation. The first thing returned is a sentence:")
note_box("“Changing loans.py may affect Administration (1 file), Tests (1 file) because these components "
         "depend on its functionality.”", fill="E8F6F9")
para("Underneath it, in order:", bold=True, space_after=3)
table(
    ["Section", "What it shows"],
    [
        ("Impact summary", "the generated sentence, with files affected, business areas, depth and analysis time"),
        ("Risk assessment", "a large gauge, the classification, and bars showing the points each signal contributed"),
        ("Blast radius", "four large counters: direct, indirect, business areas, maximum depth"),
        ("Ripple flow", "Changed, Direct, Indirect and Extended as columns, with play, step, show all, reset and a speed slider"),
        ("Evidence", "why each component is affected, the real chain, recommended actions and tests to run"),
    ],
    widths=[2.0, 4.8],
)
para("Simulation controls live on the same screen: choose a file, choose an operation — modify, break a "
     "reference, remove an import, add an import, delete — and run it. Simulations execute against an "
     "in-memory copy, which is restored immediately afterwards, so the project on disk is never touched.")

doc.add_heading("3.8  Impact heatmap", level=2)
figure("08-impact-heatmap.png", "Figure 8 — Impact heatmap: business areas sized by file count, coloured by predicted impact.")
para("Grey means untouched, amber means indirect impact, red means direct impact, and cyan marks the "
     "component that changed. Clicking a tile lists the affected files with their hop numbers; any of them "
     "can be analysed in one click.")

page_break()

doc.add_heading("3.9  Dependency paths", level=2)
figure("09-impact-paths.png", "Figure 9 — Dependency paths: the exact chain the engine used, node by node.")
para("Select any affected file and the view shows how the ripple actually reaches it:")
code_block(["loans.py   ←   handle_loan   ←   api.py"])
para("Read right to left. This is the difference between “trust me” and “here is the evidence”.")

doc.add_heading("3.10  Before / after comparison", level=2)
figure("10-impact-before-after.png", "Figure 10 — Before and after: domain cards recoloured by predicted impact.")
para("Domain cards sit side by side: BEFORE the change and AFTER with impact colouring applied. The screen "
     "states explicitly that this is a dependency-based prediction, not proof of runtime failure.")

page_break()

doc.add_heading("3.11  Live monitoring", level=2)
figure("15-overview.png", "Figure 11 — Project overview with the monitoring indicator in the header.")
para("When a project is opened from a local folder, the backend starts watching it. Saving a file in VS Code is "
     "detected, debounced, re-analysed and pushed to the browser over the existing WebSocket — no refresh, no "
     "re-upload.")
para("The header carries a small indicator only: a dot plus text such as “Watching project · up to date”, "
     "“Change detected · updating analysis…”, or “Analysis updated · 2 files changed”, with the most recently "
     "changed file beside it. Clicking it opens the controls: pause, resume and reanalyze, plus last analysis time "
     "and analysis version.")
para("What was verified end to end on a disposable project:")
table(
    ["Scenario", "Result"],
    [
        ("Save a file in the editor", "analysis reruns, dependency links update, history records the save"),
        ("Create a new source file", "file count increases, the new file joins the graph"),
        ("Rename a file", "old node disappears, new node appears — no stale nodes"),
        ("Delete a file", "the node and its links are removed"),
        ("Write inside node_modules or a venv", "ignored — file count unchanged"),
        ("Pause, edit, resume", "no analysis while paused; reanalyze reconciles the missed change"),
        ("Several saves in quick succession", "debounced into one analysis"),
    ],
    widths=[2.5, 4.3],
)
para("Watch exclusion is layered: the built-in noise list (.git, node_modules, venv, dist, build, caches, "
     "site-packages), then .gitignore/.blastignore, then the project's own ignore setting.")

doc.add_heading("3.12  History & reports", level=2)
figure("16-activity.png", "Figure 12 — History & reports: one destination with two tabs over the same recorded analyses.")
para("Each entry records what happened, the resulting risk level and score, and how many files were "
     "affected. Any entry can be reopened to see the report exactly as it was produced.")

doc.add_heading("3.12  Impact report", level=2)
figure("12-report.png", "Figure 13 — Impact report & history: a single document covering change, impact, capability, tests and risk.")
para("The report contains the changed components, the affected components with their domain and hop "
     "distance, the business capabilities affected, the tests recommended, any broken references left "
     "behind, and the risk score with its explanation.")
para("Exports:", bold=True, space_after=3)
bullet("Markdown, for pull-request comments and plain-text review.")
bullet("JSON, for tooling.")
bullet("SARIF, for GitHub code scanning.")
bullet("PDF, through the browser's print-to-PDF using a dedicated print stylesheet.")

doc.add_heading("3.13  Architecture health", level=2)
figure("13-health.png", "Figure 14 — Architecture health: technical findings kept apart from the change-impact story.")
para("Circular dependencies, broken references, the highest blast-radius files, files with no covering "
     "test, orphans, and violations of the layering rules declared in blast.yml. These are deliberately "
     "separated from the impact screens so that diagnostics never clutter the primary story.")

page_break()

# ---------------------------------------------------------------- 4
doc.add_heading("4. How it works internally", level=1)
code_block([
    "[project folder | git repo | zip | GitHub URL]",
    "        |",
    "        v",
    "  sources.py    read files, obey .gitignore / .blastignore, enforce size limits",
    "        |",
    "        v",
    "  lang/python.py (Python ast)      lang/generic.py (tree-sitter: JS, TS, JSX, TSX, Java, Go)",
    "  lang/link.py   resolve imports -> real paths (relative, packages, TS aliases, Java, Go)",
    "        |",
    "        v",
    "  analysis.py   files, symbols, edges, broken references",
    "        |",
    "        +--> graph.py         NetworkX file graph + call graph (metrics, cycles, blast size)",
    "        +--> impact.py        reverse BFS: the ripple; confirmed vs possible kept apart",
    "        +--> risk.py          12 weighted signals + safety floors -> 0-100 + level",
    "        +--> explain.py       offline plain English;  report.py  MD / JSON / SARIF",
    "        +--> architecture.py  business domains, modules, aggregated edges, capabilities, health",
    "        |",
    "        v",
    "  server/app.py (FastAPI, /api/v2, WebSocket)  -->  dashboard (React 19 + Sigma.js)",
])
para("Nothing is executed.", bold=True, space_after=3)
para("Python files are parsed with the ast module; other languages with tree-sitter. The tool never "
     "imports, installs or runs the code it analyses.")
para("Reverse breadth-first search.", bold=True, space_after=3)
para("When B changes, everything pointing at B may be affected, then everything pointing at those, and so "
     "on. The number of steps is the depth of the ripple.")
para("Confirmed versus possible.", bold=True, space_after=3)
para("A → B is confirmed when the import resolves exactly. A call such as x.save(), where the receiver type "
     "is unknown, produces a possible link: drawn dashed, counted at half weight, and never allowed to "
     "inflate the score.")
para("The architecture layer is presentation only.", bold=True, space_after=3)
para("engine/architecture.py reads the existing file graph and metrics, then aggregates them into domains "
     "and modules. It does not change a single edge, and it never feeds the impact or risk engine. That is "
     "why grouping by business domain cannot make the numbers wrong.")

# ---------------------------------------------------------------- 5
doc.add_heading("5. The risk score", level=1)
para("Twelve signals, each normalised to 0–1, combined as a weighted average:")
code_block(["score = 100 x (sum of weight x signal) / (sum of all weights)      default sum = 23"])
table(
    ["Signal", "Plain meaning", "Weight"],
    [
        ("direct_ratio", "share of files that use the changed code directly", "2.0"),
        ("transitive_ratio", "share of files reached by the whole ripple", "3.0"),
        ("fan_in", "how many files import the changed file", "2.0"),
        ("fan_out", "how many files the changed file imports", "0.5"),
        ("depth", "longest affected chain vs the project's deepest chain", "1.0"),
        ("centrality", "how connected the changed file is", "1.0"),
        ("cycle", "the file sits in a circular dependency", "1.5"),
        ("symbol_ratio", "share of functions affected", "3.0"),
        ("criticality", "critical code (auth, payment…) changed or affected", "3.0"),
        ("broken_refs", "the change leaves a dangling import or syntax error", "4.0"),
        ("untested", "no test reaches the changed code", "1.5"),
        ("churn", "file edited and bug-fixed often in the last 90 days", "1.0"),
    ],
    widths=[1.5, 4.4, 0.9],
)
para("Share-based signals pass through a square root, so the first few affected files matter most. Safety "
     "floors can only raise the level — a broken reference means Critical regardless of the average.")
table(
    ["Score", "Level"],
    [("0 – 19", "Low"), ("20 – 39", "Moderate"), ("40 – 59", "High"), ("60 – 100", "Critical")],
    widths=[2.0, 2.0],
)
para("The score is a guide to where to look, not a probability of runtime failure. Every point is itemised "
     "in the interface so it can be checked.")

page_break()

# ---------------------------------------------------------------- 6
doc.add_heading("6. Configuration (blast.yml)", level=1)
para("Placed at the project root; every key is optional and blast init writes a commented copy.")
code_block([
    "# Business areas shown in the dashboard (presentation only; never affects the score)",
    "domains:",
    '  Customer Accounts: ["bank/models/**", "bank/services/balance.py"]',
    '  Loans:             ["bank/services/loans.py"]',
    '  Administration:    ["bank/admin.py", "bank/api.py"]',
    "",
    "critical_patterns: [auth, payment, checkout]",
    "thresholds: {moderate: 25, high: 45, critical: 65}",
    'ignore: ["generated/**"]',
    "",
    "rules:",
    "  - name: UI must not use the database directly",
    '    from: "src/ui/**"',
    '    to: "src/db/**"',
    "",
    "manual_edges:",
    '  - {from: "app/plugins/loader.py", to: "app/plugins/stripe.py", reason: "loaded at run time"}',
    "",
    "ai:",
    "  provider: ollama          # none | ollama | openai | anthropic",
    "  model: llama3.2",
    "  base_url: http://localhost:11434",
])
para("Without a domains block, business areas are inferred from the folder structure: package boundaries "
     "and the common root are used, while generic folder names such as src, lib or main are skipped.")

# ---------------------------------------------------------------- 7
doc.add_heading("7. Architecture of the codebase", level=1)
code_block([
    "src/blast_radius/",
    "  engine/",
    "    architecture.py  domains, modules, aggregated edges, capabilities, health  (presentation)",
    "    analysis.py      parse everything; files, symbols, edges, broken references",
    "    graph.py         NetworkX file graph + call graph, metrics, cycles",
    "    impact.py        reverse BFS, confirmed/possible, per-function impact",
    "    risk.py          12 signals, safety floors, levels",
    "    delta.py         change detection at line and symbol level",
    "    rules.py         architecture rules      tests_map.py  which tests reach the change",
    "    tiers.py         structural tiers from dependency depth",
    "    explain.py       plain-English explanation (offline)",
    "    report.py        Markdown / JSON / SARIF",
    "    config.py        blast.yml load, save, defaults",
    "    ai.py            ollama / openai / anthropic clients",
    "    lang/            python.py (ast), generic.py (tree-sitter), link.py (import resolution)",
    "  server/            FastAPI app, live watching, WebSocket, SQLite store, simulations",
    "  cli.py             blast serve | whatif | diff | analyze | init | hook",
    "  samples/           five demo projects (bank, shop, library, notes, orders)",
    "",
    "ui/src/",
    "  business/          the product interface",
    "    BusinessApp.tsx  shell + navigation",
    "    Overview.tsx     project overview",
    "    Architecture.tsx architecture explorer container",
    "    architecture/    canvas, layout, aggregation, chrome, CSS",
    "    Impact.tsx       change impact + simulator",
    "    ImpactPanels.tsx ripple timeline, heatmap, path viewer, before/after",
    "    History.tsx · Reports.tsx · Health.tsx · GuidedDemo.tsx",
    "  ProjectView.tsx    the original Sigma.js graph view  (#/g/{id})",
    "",
    "tests/               72 pytest tests (engine, languages, server, CLI, risk, tiers)",
    "vscode-extension/    status-bar badge extension",
    "examples/            GitHub pull-request check, git pre-push hook",
])

page_break()

# ---------------------------------------------------------------- 8
doc.add_heading("8. API reference", level=1)
para("All endpoints live under /api/v2. The server binds to 127.0.0.1 and validates the Host header.")
table(
    ["Method", "Path", "Purpose"],
    [
        ("GET", "/health", "version and tree-sitter availability"),
        ("GET", "/samples", "bundled sample projects"),
        ("GET/POST/DELETE", "/projects", "list / open (folder, sample, GitHub, files) / remove"),
        ("POST", "/projects/upload", "open a ZIP"),
        ("GET", "/projects/{pid}/graph", "raw file graph, metrics, cycles, tiers"),
        ("GET", "/projects/{pid}/architecture", "business domains, modules, aggregated edges, capabilities, health"),
        ("GET", "/projects/{pid}/function-graph?file=", "functions of one file with their call edges"),
        ("GET", "/projects/{pid}/functions?path=", "functions of a file"),
        ("GET", "/projects/{pid}/callgraph", "direct callers and callees of a file or symbol"),
        ("GET", "/projects/{pid}/source?path=", "file contents"),
        ("POST", "/projects/{pid}/impact", "what-if analysis for files and/or symbols"),
        ("POST", "/projects/{pid}/diff", "impact of everything changed since a git reference"),
        ("POST", "/projects/{pid}/simulate", "in-memory simulation (kind, file, other)"),
        ("POST", "/projects/{pid}/live", "start or stop file watching"),
        ("GET", "/projects/{pid}/events", "history"),
        ("GET", "/projects/{pid}/report", "Markdown / JSON / SARIF export"),
        ("GET/PUT", "/projects/{pid}/config", "blast.yml"),
    ],
    widths=[1.35, 2.35, 3.1],
)
para("Command line: blast serve | whatif | diff | analyze | init | hook. Exit codes: 0 for success, 1 when "
     "the risk is at or above --fail-on, and 2 for an error.")

# ---------------------------------------------------------------- 9
doc.add_heading("9. Testing and verification", level=1)
code_block([
    ".\\venv\\Scripts\\python.exe -m pytest -q      # 72 passed",
    "cd ui; npx tsc --noEmit                     # clean",
    "cd ui; npm run build                        # clean",
])
table(
    ["Scenario", "Result"],
    [
        ("Bank sample (18 files, 8 areas)", "all four architecture levels render from real edges"),
        ("This repository (105 files, 4 areas)", "domain and module levels render in about 2 seconds"),
        ("Circular dependencies", "layout falls back to rank 0 and never collapses"),
        ("Many external imports", "55 packages detected, hidden by default, listed on toggle"),
        ("Missing domains configuration", "grouping inferred from folders, no error"),
        ("Simulation", "edges change in memory and the project is restored afterwards (links verified unchanged)"),
        ("Old Sigma route #/g/{id}", "still working"),
    ],
    widths=[2.5, 4.3],
)

# ---------------------------------------------------------------- 10
doc.add_heading("10. Known limits", level=1)
bullet("dynamic calls such as reflection, getattr, plugin registries and eval cannot be seen. They appear "
       "as “possibly affected”, never as fact.", bold_prefix="Static analysis only — ")
bullet("the engine resolves imports into the project, not package-to-file edges inside libraries, so "
       "drawing library nodes would mean inventing edges. They are therefore listed beside the map.",
       bold_prefix="External libraries are listed, not drawn — ")
bullet("unless domains are configured in blast.yml, grouping is inferred. It is presentational, so a "
       "wrong grouping never changes a number — but it can change how the map reads.",
       bold_prefix="The architecture grouping is heuristic — ")
bullet("PDF output uses the browser's print dialog, not a server-side generator.",
       bold_prefix="PDF export — ")
bullet("the function view shows intra-file calls plus a capped set of cross-file context nodes.",
       bold_prefix="Function-level view — ")
bullet("it is a prioritisation aid, not a guarantee that something will or will not break.",
       bold_prefix="The score — ")

para("")
hr(doc.add_paragraph())
para("Blast Radius · MIT licence · runs entirely on the local machine · source code never leaves it.",
     size=9, italic=True, color=GREY, align=WD_ALIGN_PARAGRAPH.CENTER)

doc.save(OUT)
print("saved", OUT, OUT.stat().st_size)


