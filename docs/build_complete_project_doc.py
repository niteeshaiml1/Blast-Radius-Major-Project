"""Build the complete Blast Radius project report (DOCX) with diagrams and screenshots."""
from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(r"C:\Users\nitee\Downloads\Blast-Radius-main\Blast-Radius-main")
OUTER = ROOT.parent
DIAG = ROOT / "docs" / "diagrams"
SHOTS = ROOT / "docs" / "screenshots"
OUT = OUTER / "Blast-Radius-Complete-Project-Documentation.docx"

NAVY = RGBColor(0x0B, 0x2A, 0x4A)
CYAN = RGBColor(0x0E, 0x74, 0x90)
GREY = RGBColor(0x55, 0x60, 0x6E)
BLACK = RGBColor(0x1A, 0x1A, 0x1A)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
RED = RGBColor(0xB9, 0x1C, 0x1C)

doc = Document()

# ------------------------------------------------------------------ styles
styles = doc.styles
normal = styles["Normal"]
normal.font.name = "Calibri"
normal.font.size = Pt(10.5)
normal.font.color.rgb = BLACK
normal.paragraph_format.space_after = Pt(7)
normal.paragraph_format.line_spacing = 1.15

for name, size, color, before, after in (
    ("Title", 30, NAVY, 0, 6),
    ("Heading 1", 19, NAVY, 22, 8),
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
    st.paragraph_format.keep_with_next = True

sec = doc.sections[0]
sec.top_margin = Inches(0.8)
sec.bottom_margin = Inches(0.75)
sec.left_margin = Inches(0.85)
sec.right_margin = Inches(0.85)
USABLE = Inches(6.8)


def _field(run, instr):
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr_el = OxmlElement("w:instrText")
    instr_el.set(qn("xml:space"), "preserve")
    instr_el.text = instr
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    txt = OxmlElement("w:t")
    txt.text = "1"
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr_el)
    run._r.append(fld_sep)
    run._r.append(txt)
    run._r.append(fld_end)


# footer with page numbers
footer_p = sec.footer.paragraphs[0]
footer_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
fr = footer_p.add_run("Blast Radius — Complete Project Documentation   |   Page ")
fr.font.size = Pt(8.5)
fr.font.color.rgb = GREY
pr = footer_p.add_run()
pr.font.size = Pt(8.5)
pr.font.color.rgb = GREY
_field(pr, " PAGE ")


def shade(paragraph, hex_fill):
    pPr = paragraph._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    pPr.append(shd)


def shade_cell(cell, hex_fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tcPr.append(shd)


def para(text="", size=None, bold=False, italic=False, color=None, align=None, space_after=None):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.bold = bold
    r.italic = italic
    if size:
        r.font.size = Pt(size)
    if color:
        r.font.color.rgb = color
    if align:
        p.alignment = align
    if space_after is not None:
        p.paragraph_format.space_after = Pt(space_after)
    return p


def h1(text):
    doc.add_heading(text, level=1)


def h2(text):
    doc.add_heading(text, level=2)


def h3(text):
    doc.add_heading(text, level=3)


def bullets(items, style="List Bullet"):
    for item in items:
        p = doc.add_paragraph(style=style)
        if isinstance(item, tuple):
            r = p.add_run(item[0])
            r.bold = True
            p.add_run(item[1])
        else:
            p.add_run(item)


def figure(path, caption, width=6.6):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(path), width=Inches(width))
    cp = doc.add_paragraph()
    cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = cp.add_run(caption)
    r.italic = True
    r.font.size = Pt(8.5)
    r.font.color.rgb = GREY
    cp.paragraph_format.space_after = Pt(10)


def table(headers, rows, widths=None, font=9):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = True
    hdr = t.rows[0].cells
    for i, h in enumerate(headers):
        shade_cell(hdr[i], "0B2A4A")
        p = hdr[i].paragraphs[0]
        r = p.add_run(h)
        r.bold = True
        r.font.size = Pt(font)
        r.font.color.rgb = WHITE
    for ri, row in enumerate(rows):
        cells = t.add_row().cells
        for ci, val in enumerate(row):
            if ri % 2 == 1:
                shade_cell(cells[ci], "F2F6FA")
            p = cells[ci].paragraphs[0]
            p.paragraph_format.space_after = Pt(2)
            r = p.add_run(str(val))
            r.font.size = Pt(font)
            if ci == 0 and len(headers) > 1:
                r.bold = True
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Inches(w)
    doc.add_paragraph()
    return t


def callout(title, text, fill="EAF3F9", border="0E7490"):
    t = doc.add_table(rows=1, cols=1)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = t.rows[0].cells[0]
    shade_cell(cell, fill)
    p = cell.paragraphs[0]
    r = p.add_run(title)
    r.bold = True
    r.font.size = Pt(10)
    r.font.color.rgb = NAVY
    p2 = cell.add_paragraph()
    r2 = p2.add_run(text)
    r2.font.size = Pt(9.5)
    doc.add_paragraph()


def code(text):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Inches(0.15)
    shade(p, "F1F5F9")
    r = p.add_run(text)
    r.font.name = "Consolas"
    r.font.size = Pt(8.5)
    rPr = r._r.get_or_add_rPr()
    rf = OxmlElement("w:rFonts")
    rf.set(qn("w:ascii"), "Consolas")
    rf.set(qn("w:hAnsi"), "Consolas")
    rPr.append(rf)
    p.paragraph_format.space_after = Pt(10)


def page_break():
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


# ================================================================== COVER
for _ in range(4):
    doc.add_paragraph()
para("B.TECH MAJOR PROJECT", size=12, bold=True, color=CYAN, align=WD_ALIGN_PARAGRAPH.CENTER)
para("BLAST RADIUS", size=44, bold=True, color=NAVY, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)
para("Automated Code Architecture & Blast-Radius Visualizer", size=17, color=CYAN,
     align=WD_ALIGN_PARAGRAPH.CENTER, space_after=18)
para("Complete Project Documentation", size=14, bold=True, color=GREY,
     align=WD_ALIGN_PARAGRAPH.CENTER, space_after=4)
para("From problem definition to design, data collection, user interface and code implementation",
     size=10.5, italic=True, color=GREY, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=40)
para("Submitted by:  Niteesh", size=12, color=BLACK, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)
para("Branch: Computer Science and Engineering (B.Tech)", size=11, color=GREY, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)
para("Academic Year: 2026–27", size=11, color=GREY, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=40)
para("Version 1.0  ·  Static, offline-first software change-impact analysis", size=10, color=GREY,
     align=WD_ALIGN_PARAGRAPH.CENTER)
page_break()

# ================================================================== CONTENTS
h1("Contents")
contents = [
    ("1.", "Introduction and Motivation"),
    ("2.", "Objectives, Scope and Key Features"),
    ("3.", "Technology Stack"),
    ("4.", "Design Stage — System Architecture and UML Diagrams"),
    ("5.", "Data Collection"),
    ("6.", "Implementation on User Interface"),
    ("7.", "Code Implementation"),
    ("8.", "Testing, Verification and Results"),
    ("9.", "Limitations and Future Scope"),
    ("10.", "Conclusion and References"),
    ("11.", "Review Submission Points (for review)"),
]
for num, title in contents:
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(6)
    r = p.add_run(f"{num}  ")
    r.bold = True
    r.font.color.rgb = CYAN
    r2 = p.add_run(title)
    r2.font.size = Pt(11.5)
para()
callout("How to read this document",
        "Section 4 (Design Stage) embeds the system architecture, pipeline, hierarchy, use-case, class, sequence and "
        "database diagrams. Section 5 explains every data source the system reads. Section 6 walks through each screen "
        "with screenshots. Section 7 maps every requirement to source files and explains the algorithms. "
        "Section 11 lists the four review submission points.")
page_break()

# ================================================================== 1 INTRO
h1("1. Introduction and Motivation")
para("Software projects are dependency graphs in disguise. A small change to a login function, an account model, a "
     "payment helper or a shared utility can travel through imports, calls and tests and break behaviour far away from "
     "the edited line. Developers usually discover this blast radius after the change: a failing CI job, a broken "
     "endpoint in another module, or a reviewer asking \"what else could this affect?\".")
para("Blast Radius is a static, offline-first analysis tool that answers that question before the change is made. It "
     "reads a repository, builds a dependency graph at file and function level, computes the reverse reachability set "
     "\u2014 every file and function that depends on the changed code \u2014 estimates a transparent risk score, and "
     "explains the result in plain language. It then presents the codebase the way a business stakeholder thinks about "
     "it: domains such as Accounts, Loans, Finance and Administration, instead of a dense graph of raw file imports.")
h2("1.1 The problem in detail")
bullets([
    ("Invisible reach of a change: ", "imports and call chains are scattered across hundreds of files; the real "
     "impact is not visible in a diff or a code review comment."),
    ("Library noise: ", "raw dependency graphs include every external package and framework import, hiding the "
     "business modules that actually depend on each other."),
    ("No shared language: ", "developers, reviewers, managers and testers need different views of the same change. "
     "A risk number without reasons is not actionable."),
    ("Tooling gap: ", "linters check style and local bugs, security scanners check vulnerabilities, and git graphs "
     "show which files changed \u2014 none of them answers \"if I change this, what is affected and how risky is it?\" "
     "at a business-domain level."),
    ("No simulation: ", "teams cannot safely try a hypothetical edit, delete, rename or broken import to see the "
     "consequences."),
])
h2("1.2 The Blast Radius approach")
bullets([
    "Read source code statically; never execute the analysed project.",
    "Build a dependency graph (files) and a function call graph, then run reverse breadth-first search from the "
    "changed code to find direct and indirect impact.",
    "Score risk 0\u2013100 with twelve weighted, explainable indicators plus policy floors, so every point is traceable.",
    "Group imports and files into business domains, modules, files and functions, with aggregated edges and "
    "progressive drill-down.",
    "Simulate edits, deletions, renames, broken references and added dependencies in memory, then restore the project.",
    "Stream live updates when files change in the editor, and keep a searchable event history with reports.",
])
h2("1.3 Why this project matters")
para("The tool turns an abstract architectural question into evidence. A reviewer can see that changing "
     "security/authorization.py affects 14 files in three domains, that one test reaches it, that it sits in a "
     "circular dependency, and that the risk level is High with specific contributing factors. Automated checks from the "
     "same engine can gate pull requests and pre-push hooks, while the interactive UI supports exploration and "
     "explanation.")

# ================================================================== 2 OBJECTIVES
h1("2. Objectives, Scope and Key Features")
h2("2.1 Objectives")
bullets([
    "Design a layered system architecture that separates source discovery, language analysis, graph construction, "
    "impact analysis, risk scoring, presentation grouping and reporting.",
    "Collect and model repository data: files, symbols, imports, calls, tests, git history and sample repositories.",
    "Implement a professional, clear user interface with business-domain navigation, progressive drill-down, "
    "sentence-first impact results, visual simulations and live monitoring.",
    "Implement the engine, API, CLI, editor integration and automation hooks with tests and no unsafe execution.",
    "Produce complete documentation (this report) with architecture/UML diagrams and interface screenshots.",
])
h2("2.2 Scope")
table(
    ["In scope", "Out of scope / boundary"],
    [
        ["Static analysis of Python (AST) and additional languages with tree-sitter or pattern matching",
         "Dynamic tracing, runtime profiling of the analysed application"],
        ["File-level and function-level impact; reverse reachability; circular dependencies; dependency depth",
         "Full compiler-grade type checking for every language"],
        ["Transparent risk score with configurable weights and thresholds",
         "Predicting an actual failure probability"],
        ["Business-domain hierarchy (domain \u2192 module \u2192 file \u2192 function) with aggregated edges",
         "Automatic semantic architecture discovery beyond folder/config heuristics"],
        ["What-if simulation (edit, delete, rename, broken reference, add/remove dependency)",
         "Persisting simulated changes; simulation never modifies the user's files"],
        ["Live monitoring of saved file changes with debounce and WebSocket notifications",
         "Cloud-hosted multi-user collaboration"],
        ["Reports in Markdown, JSON, SARIF and printable PDF; CLI; VS Code extension; GitHub Action / hooks",
         "A hosted SaaS service; default deployments are local"],
    ],
    widths=[3.4, 3.4], font=9,
)
h2("2.3 Key features")
table(
    ["Capability", "What it does"],
    [
        ["Source ingestion", "Connect a GitHub repository URL, a local folder, a ZIP upload or a bundled demo repository."],
        ["Business architecture view", "Groups the flat graph into domains, modules, files and functions; hides external libraries into a separate panel."],
        ["Impact analysis", "Reverse BFS from a file or function; separates confirmed and possible impact; lists paths and tests to run."],
        ["Risk score", "0\u2013100 score, Low/Moderate/High/Critical level, top contributing factors, policy floors and reasons."],
        ["Sentence-first explanation", "Summarises what the change touches and why it matters in one readable paragraph; optional local or API LLM."],
        ["What-if simulation", "Edit/delete/rename/break references/add dependencies in a temporary in-memory copy to see the consequences."],
        ["Ripple timeline, heatmap and path viewer", "Visualise the order and depth of impact and the exact dependency paths."],
        ["Before/after comparison", "Shows the state before and after the simulated change side by side."],
        ["Live monitoring", "Watches a local folder, debounces rapid saves, re-runs analysis and pushes status to the interface."],
        ["History and reports", "Stores projects and events in SQLite; builds Markdown/JSON/SARIF reports and printable PDF."],
        ["Health and capabilities", "Architecture health findings, capability areas and external dependency inventory."],
        ["Guided demo", "Three-step walkthrough: understand the domains, simulate a change, read the result."],
        ["Automation", "CLI commands, git hooks, CI gate with fail-on threshold, VS Code extension."],
    ],
    widths=[1.8, 5.0], font=9,
)

# ================================================================== 3 STACK
h1("3. Technology Stack")
para("The stack was chosen to be dependency-light, local-first and easy to demonstrate. Every component either ships "
     "with Python/Node or is a small, well-known library.")
table(
    ["Layer", "Technology", "Role in the project"],
    [
        ["Backend runtime", "Python 3.10+", "Engine, API, CLI, tests"],
        ["Web framework", "FastAPI + Uvicorn", "REST endpoints, WebSocket, static UI hosting, automatic docs"],
        ["Graph library", "NetworkX", "Dependency graph storage, degree centrality, cycle and metric queries"],
        ["Parsing", "Python `ast`, tree-sitter, regex fallback", "Symbols, imports and calls for Python and other languages"],
        ["File watching", "watchfiles", "Asynchronous recursive watcher with debounce"],
        ["Storage", "SQLite (standard library `sqlite3`)", "Projects and event history under ~/.blast-radius"],
        ["Config", "YAML (`blast.yml`, `.blastignore`)", "Ignore rules, domains, weights, thresholds, critical patterns, rules, manual edges"],
        ["Frontend", "React 19 + TypeScript 7 + Vite 8", "Component-based SPA, fast builds"],
        ["Graph rendering", "Hand-built SVG canvas; legacy Sigma.js + graphology", "Business architecture canvas and the original graph route"],
        ["Testing", "pytest + httpx TestClient", "Unit, API and regression tests (72 passing)"],
        ["Packaging / deployment", "pyproject.toml, Docker, docker-compose, start scripts", "Reproducible local run"],
        ["Editor / CI", "VS Code extension, GitHub Action, git hooks", "Bring analysis into the developer workflow"],
        ["Report output", "python-docx, Markdown, JSON, SARIF, browser print-to-PDF", "Documentation and CI artefacts"],
    ],
    widths=[1.25, 2.25, 3.3], font=9,
)

# ================================================================== 4 DESIGN
page_break()
h1("4. Design Stage — System Architecture and UML Diagrams")
para("This section is the design evidence for review. It starts from the high-level layered architecture and narrows "
     "down through the analysis pipeline, the business hierarchy, actors and use cases, classes, interaction sequences, "
     "database design, navigation design and the risk model.")
h2("4.1 Design goals")
bullets([
    ("Separation of concerns: ", "parsing, graphing, impact, risk, explanation, reporting and presentation grouping "
     "are independent modules with small interfaces."),
    ("Stateless engine, thin API: ", "the API adapts HTTP/WebSocket requests to the engine; business rules stay in "
     "`engine/` so the CLI and UI behave identically."),
    ("Safe by construction: ", "no execution of analysed code, simulations only on in-memory copies, AI is optional "
     "and sends only facts unless explicitly allowed."),
    ("Explainability: ", "every score, grouping and impact classification carries its reason or raw value."),
    ("Progressive disclosure: ", "start at domains; drill to modules, files, functions only when needed."),
    ("Offline-first: ", "no network required for analysis; optional GitHub URL import and optional LLM."),
])
h2("4.2 High-level system architecture")
para("The system is a four-layer architecture. The presentation layer contains the browser UI, the VS Code extension, "
     "the CLI and CI hooks. The API layer is a FastAPI application that also hosts the built UI and the live watcher. "
     "The analysis engine is pure Python. The data layer keeps the target repository, an in-memory project cache, "
     "simulation snapshots and the SQLite history store.")
figure(DIAG / "01-system-architecture.png", "Figure 4.1 — Layered system architecture of Blast Radius")
table(
    ["Component", "Responsibility", "Key files"],
    [
        ["Web UI", "Home, overview, architecture canvas, impact analysis, activity, health, settings, guided demo",
         "ui/src/Home.tsx, ui/src/business/*.tsx"],
        ["API layer", "Validate requests, manage projects, serve graph/architecture/impact/report, WebSocket, static bundle",
         "src/blast_radius/server/app.py"],
        ["Live watcher", "Watch folder changes, filter noise, debounce 250 ms, rebuild project, broadcast status",
         "app.py, watchfiles"],
        ["Analysis engine", "Discovery, parsing, graph, impact, risk, explanation, reports, deltas, tests, rules, architecture",
         "src/blast_radius/engine/*.py"],
        ["Storage", "Persist projects and events; gzip JSON blobs; cap 300 events per project",
         "src/blast_radius/server/store.py"],
        ["Simulation", "Snapshot sources, apply hypothetical change, rebuild, measure, restore",
         "src/blast_radius/server/simulate.py"],
    ],
    widths=[1.2, 3.1, 2.5], font=9,
)
callout("Design decision — presentation grouping is separate",
        "architecture.py never changes the underlying dependency graph. It produces an additional, read-only view. "
        "This preserves every existing feature (file graph, impact, risk, CLI, extension) while giving the UI a "
        "business-friendly structure.")

h2("4.3 Analysis pipeline")
para("Every feature that needs fresh analysis runs the same deterministic sequence. Inputs are files discovered from "
     "the repository plus optional configuration and git metadata.")
figure(DIAG / "02-analysis-pipeline.png", "Figure 4.2 — Static analysis pipeline shared by UI, CLI and CI")

h2("4.4 Data model and persistence design")
para("SQLite is used with only the standard library. Two tables are sufficient for the current requirements: projects "
     "and their events. Large payloads (uploaded file snapshots and full event result objects) are stored as "
     "gzip-compressed JSON blobs.")
figure(DIAG / "08-er-diagram.png", "Figure 4.3 — Entity-relationship diagram of the SQLite history store", width=6.3)

h2("4.5 Business-domain hierarchy design")
para("The business view is a four-level tree. A project maps to domains; a domain contains modules; a module contains "
     "files; a file can expand to functions. Edges at each level are aggregated from file-level dependencies and "
     "carry a weight and confirmed/possible counts. External imports are separated out. Layout uses a balanced grid for "
     "small graphs and a layered barycenter layout for larger ones.")
figure(DIAG / "03-domain-hierarchy.png", "Figure 4.4 — Domain \u2192 module \u2192 file \u2192 function hierarchy")

h2("4.6 UML use-case diagram")
para("The primary actors are the developer (connects, explores, analyses, monitors), the reviewer/auditor (reads "
     "explanations, reports and health), the file system/editor (source of live edits), and CI/git hooks (automated "
     "gates). Analyse and report both include the explanation use case.")
figure(DIAG / "04-use-case.png", "Figure 4.5 — UML use-case diagram", width=6.2)

h2("4.7 UML class diagram")
para("The class diagram shows the main backend classes and data objects. FastAPI adapts HTTP/WebSocket calls to a "
     "Project. Project owns configuration, sources, the graph and cached architecture, and coordinates the impact, "
     "risk, architecture and report components. Store persists projects and events. Live represents the watcher state.")
figure(DIAG / "05-class-diagram.png", "Figure 4.6 — UML class diagram of the core backend model", width=6.3)

h2("4.8 Sequence diagram — analysing a change")
para("A user selects a file and a change type. The API asks the project for impact, the impact analyzer runs reverse "
     "BFS, the risk assessor scores the result, and the report/store components build the explanation and persist the "
     "event. The response contains the analysed snapshot so the UI and the report describe the same state.")
figure(DIAG / "06-sequence-analyze-change.png", "Figure 4.7 — Sequence diagram for analysing a change", width=6.5)

h2("4.9 Sequence diagram — live repository monitoring")
para("When a file is saved the watcher filters the path through noise/ignore rules, debounces edits for 250 ms, asks "
     "the project to rebuild, and broadcasts `analysis` events over the WebSocket. The UI badge shows started, "
     "completed or failed states and silently refreshes its data.")
figure(DIAG / "07-sequence-live-monitoring.png", "Figure 4.8 — Sequence diagram for live monitoring", width=6.4)

h2("4.10 User-interface information architecture")
para("The UI was deliberately consolidated to four primary destinations: Overview, Explore architecture, Analyze a "
     "change, and History & reports. Health, Settings and the original graph view are secondary actions in the "
     "project header. Deep links let any shareable view be opened directly.")
figure(DIAG / "09-ui-navigation.png", "Figure 4.9 — User-interface information architecture", width=6.5)

h2("4.11 Risk model design")
para("The risk model is a transparent weighted sum, not a machine-learning prediction. Each indicator is normalised "
     "to 0\u20131. Ratio indicators pass through a square root so the first affected files weigh more than a long tail. "
     "Policy floors can raise the risk level (never lower it) and are listed as overrides.")
code("score = 100 × Σ (weight_i × x_i) / Σ weight_i\n"
     "indicator x_i ∈ [0, 1]   ·   thresholds: Moderate 20 · High 40 · Critical 60\n"
     "raw ratio → √ratio for direct_ratio, transitive_ratio, fan_in, fan_out, symbol_ratio")
table(
    ["Indicator", "What it measures", "Weight"],
    [
        ["direct_ratio", "Files that use the changed code directly / other files", "2.0"],
        ["transitive_ratio", "All affected files / other files", "3.0"],
        ["fan_in", "Most incoming links of a changed file / other files", "2.0"],
        ["fan_out", "Most outgoing links of a changed file / other files", "0.5"],
        ["depth", "Longest chain of affected files / deepest chain in the project", "1.0"],
        ["centrality", "Degree centrality of the changed file", "1.0"],
        ["cycle", "Changed file is part of a circular dependency", "1.5"],
        ["symbol_ratio", "Affected functions / all functions (function-level only)", "3.0"],
        ["criticality", "Critical code (auth, payment, security…) changed or affected", "3.0"],
        ["broken_refs", "Change leaves broken references or a syntax error", "4.0"],
        ["untested", "No test reaches the changed code", "1.5"],
        ["churn", "Frequently edited and bug-fixed in the last 90 days (git history)", "1.0"],
    ],
    widths=[1.3, 4.3, 0.8], font=9,
)
para("Policy floors: broken references/syntax errors force at least Critical; changed critical code forces Critical, "
     "High or Moderate depending on how much of the project depends on it. The result object carries the score, base "
     "score, level, thresholds, per-indicator contributions (raw, normalised, weight, points), overrides and the top "
     "reasons.")
h2("4.12 Design decisions and trade-offs")
table(
    ["Decision", "Reason", "Trade-off"],
    [
        ["Static analysis only", "Safe, fast, deterministic; zero execution of user code", "Cannot see dynamic dispatch, reflection, runtime strings; manual edges are supported"],
        ["Heuristics + optional config for domains", "Works with no setup; blast.yml can override", "Heuristic grouping can be imperfect; explicit domains give control"],
        ["Separate architecture view", "Protects existing engine features", "One more cached view to rebuild"],
        ["Risk as weighted heuristics", "Fully explainable and tunable", "Not a calibrated failure probability"],
        ["In-memory simulation", "No risk to the user's files", "Only the effects a static rebuild can observe"],
        ["SQLite local store", "Zero infrastructure, survives restarts", "Single-machine history; not a shared database"],
        ["Offline-first AI", "Source code never leaves the machine by default", "LLM quality depends on the optional provider"],
        ["Hand-built SVG canvas", "Full control of domain layout and interactions", "More frontend code to maintain than a graph library"],
    ],
    widths=[1.45, 2.9, 2.45], font=9,
)

# ================================================================== 5 DATA COLLECTION
page_break()
h1("5. Data Collection")
para("Blast Radius collects only what static analysis needs. No telemetry is sent anywhere by default; the analysed "
     "source stays on the machine (or in the in-memory project cache). This section describes every data source, how "
     "it is obtained, cleaned and stored.")
h2("5.1 Data sources overview")
table(
    ["Source", "Data obtained", "How it is collected"],
    [
        ["GitHub repository URL", "Full source tree at the requested branch", "Cloned/downloaded by the backend when a project is created from a URL"],
        ["Local folder", "Source files and directory structure", "Browser folder picker + backend registration, or server-side path"],
        ["ZIP upload", "Source files supplied by the user", "Extracted in memory / temporary storage and registered as a project"],
        ["Bundled sample repositories", "Demo data for learning and testing", "Shipped under `src/blast_radius/samples/`"],
        ["Source parser output", "Files, languages, classes, functions, imports, calls, docstrings", "Python AST and tree-sitter/generic analyzers"],
        ["Git history", "Changed files vs branch/commit and churn (last 90 days)", "Git commands executed against the target repository"],
        ["Test files", "Which test files reach changed code", "`tests_map.py` using test patterns and the dependency graph"],
        ["Configuration", "Ignore rules, domains, thresholds, weights, rules, manual edges", "`blast.yml`, `.blastignore`, `.gitignore`"],
        ["User actions", "Impact queries, simulations, reports, monitor controls", "REST requests; results persisted by `store.py`"],
        ["Architecture health", "External imports, capabilities, violations, cycles", "Derived by `architecture.py`, `rules.py`, graph metrics"],
    ],
    widths=[1.55, 2.6, 2.65], font=9,
)
h2("5.2 File discovery and preprocessing")
bullets([
    ("Discovery: ", "walk the target root recursively and keep files whose extension maps to a supported language."),
    ("Ignore rules: ", "spec-server patterns from `.gitignore`, `.blastignore` and the `ignore:` list in `blast.yml` "
     "are applied so generated code, migrations and build output are not analysed."),
    ("Noise directories: ", "`.git`, `node_modules`, `__pycache__`, virtual environments, `dist`, `build`, caches and "
     "`site-packages` are always excluded, even when not listed in `.gitignore`."),
    ("Text safety: ", "unreadable or binary files are skipped instead of failing the analysis."),
    ("Relative paths: ", "all node identifiers are repository-relative POSIX paths, keeping the model portable."),
])
h2("5.3 Language analysis")
para("Python is the primary language and is parsed with the standard `ast` module for high accuracy: imports, classes, "
     "functions, methods, docstrings and calls. Other languages are read with tree-sitter when "
     "`tree-sitter-language-pack` is installed, with a simpler pattern-matching fallback otherwise. The fallback is "
     "explicitly reported in the analysis limitations list, so the user knows when accuracy is reduced.")
table(
    ["Parsed fact", "Used for"],
    [
        ["Files and languages", "Node list, language summary, coverage"],
        ["Imports (internal and external)", "Dependency edges; external library inventory"],
        ["Classes, functions and methods (with line ranges)", "Function-level graph, critical-pattern detection, inspector"],
        ["Calls between symbols", "Function call graph (limited per file for readability)"],
        ["Tests", "Mapping affected code to test files to run"],
        ["Syntax / broken references", "Risk indicator `broken_refs`; simulation of deletions/renames"],
    ],
    widths=[3.0, 3.8], font=9,
)
h2("5.4 Graph construction")
para("Nodes represent files; edges represent dependencies (an import or reference). The graph also stores metrics "
     "needed later: in-degree (fan-in), out-degree (fan-out), degree centrality, dependency depth and strongly "
     "connected components (circular dependencies). Function-level analysis builds a smaller call graph per file. "
     "Manual edges from configuration can add links that static analysis cannot see (plugins, reflection, string "
     "imports).")
h2("5.5 Business metadata collection")
para("Domain assignment is derived from paths (shared root trimming and folder names) and can be overridden by "
     "`domains:` glob patterns in `blast.yml`. For the bank demo this maps the sample into Customer Accounts, Loans, "
     "Finance & Security, Administration, Reporting and Shared. The architecture builder also aggregates edges per "
     "module and domain and collects external imports separately.")
code("domains:\n"
     "  \"Customer Accounts\": [\"bank/models/**\", \"bank/services/balance.py\", \"bank/services/transfers.py\"]\n"
     "  \"Loans\": [\"bank/services/loans.py\"]\n"
     "  \"Finance & Security\": [\"bank/security/**\"]\n"
     "  \"Administration\": [\"bank/admin.py\", \"bank/api.py\"]")
h2("5.6 History data")
para("Projects and events are stored in `~/.blast-radius/blast.db` (overridable with `BLAST_DATA_DIR`). Each event "
     "records the project, sequence number, time, kind, label, risk level and score, affected count, verdict and the "
     "full gzip-compressed result. The latest 300 events per project are retained. Project records include the source "
     "kind (GitHub, folder, ZIP) and location so a recent project can be reopened.")
h2("5.7 Sample datasets")
para("Four bundled repositories exercise different languages and project shapes, and give the UI realistic data "
     "without requiring the user to connect anything first.")
table(
    ["Sample", "Language / shape", "Purpose"],
    [
        ["bank_demo", "Python; models, security, services, admin, tests, tools", "Primary business-domain demo; mapped by `bank_demo/blast.yml` into Accounts, Loans, Finance & Security, Administration, Reporting and Shared"],
        ["sample_python_project", "Small Python app with models and utilities", "Basic parser, graph and CLI tests"],
        ["library_java", "Java; model, service, web, test packages", "Non-Python language analysis and multi-layer structure"],
        ["notes_go", "Go; cmd, internal/auth, internal/store with tests", "Go support and test mapping"],
    ],
    widths=[1.3, 2.3, 3.2], font=9,
)
h2("5.8 Data quality and privacy")
bullets([
    "Static results are only as accurate as the parsers; tree-sitter improves non-Python accuracy and any reduced "
    "mode is surfaced as a limitation.",
    "Generated files, vendored code and build directories are excluded to avoid diluting the graph.",
    "Configuration validation reports problems (for example invalid thresholds or unknown levels) instead of silently "
    "ignoring them.",
    "Analysed code is never executed.",
    "AI explanations are optional; by default `provider: none`. The built-in explanation is offline. The API key is "
    "read from an environment variable, and `send_code: false` sends only facts (names, counts).",
    "History stays in the local SQLite file. Deleting a project removes its events.",
])
h2("5.9 Data collection workflow")
table(
    ["Step", "Action", "Result"],
    [
        ["1", "User supplies a GitHub URL, local folder, ZIP or demo", "Project id and source location"],
        ["2", "Backend discovers files and applies ignore/noise rules", "Filtered `sources` map"],
        ["3", "Language analyzers extract symbols/imports/calls", "Per-file analysis facts"],
        ["4", "Graph builder creates nodes, edges and metrics", "Dependency graph + statistics"],
        ["5", "Architecture builder groups domains/modules and external imports", "Business view model"],
        ["6", "Git data and tests are mapped when available", "Churn, diff context, tests to run"],
        ["7", "Project and events are persisted; live watcher starts for local folders", "History and live status"],
    ],
    widths=[0.5, 3.4, 2.9], font=9,
)

# ================================================================== 6 UI
page_break()
h1("6. Implementation on User Interface")
para("The interface is a React + TypeScript single-page application. It was rebuilt around the business-domain model "
     "with a dark, professional design: deep navy/charcoal surfaces, a cyan accent, subtle borders, large readable "
     "statistics and semantic colours for risk (green Low, amber Moderate, red High/Critical).")
h2("6.1 Design system and layout")
bullets([
    "Dark professional theme with consistent spacing, borders and typography; avoids decorative gradients and heavy "
    "neon.",
    "Project shell: a top bar with project name, live monitoring badge, Health, Settings and access to the original "
    "graph view.",
    "Four primary navigation items: Overview, Explore architecture, Analyze a change, History & reports.",
    "Components communicate through a typed API client (`api.ts`); the WebSocket client updates state without reloads.",
    "Figures in this section are captured from the running application on the bank demo project.",
])
h2("6.2 Home page")
para("The home page is GitHub-first. The headline \u201cUnderstand your code before you change it.\u201d is followed by a "
     "single primary action: paste a GitHub URL. Two quieter alternatives allow opening a local folder (through the "
     "browser picker with live polling) or uploading a ZIP. A demo button opens the bundled bank project, and recent "
     "projects are listed below. Errors such as an invalid URL or missing folder are shown inline.")
figure(SHOTS / "14-home.png", "Figure 6.1 — Home page: GitHub-first entry with local folder, ZIP, demo and recent projects", width=6.3)
h2("6.3 Overview")
para("The overview answers the first questions a newcomer has: what this project is, which areas are risky, how many "
     "domains/modules/files exist, and what happened recently. Risk-hotspot cards drill into the corresponding files. "
     "A monitoring badge shows whether the project is being watched, updating, paused or in error. The guided demo can "
     "be launched from here.")
figure(SHOTS / "15-overview.png", "Figure 6.2 — Overview dashboard with summary, hotspots and recent activity", width=6.3)
h2("6.4 Explore architecture — progressive drill-down")
para("The architecture canvas is a hand-built SVG view with stable positions across levels. Clicking a domain drills "
     "into its modules; clicking a module opens files; clicking a file reveals functions. Breadcrumbs, a level chip, "
     "search, an inspector, zoom/pan/fit/reset controls and toggles keep orientation clear. Edges between nodes are "
     "aggregated and labelled with weight and confirmed/possible counts. Deep links preserve the selected "
     "domain/module/file.")
figure(SHOTS / "03-domains.png", "Figure 6.3 — Level 1: business domains (external libraries excluded)", width=6.3)
figure(SHOTS / "04-modules.png", "Figure 6.4 — Level 2: modules inside a selected domain", width=6.3)
figure(SHOTS / "05-files.png", "Figure 6.5 — Level 3: files inside a module", width=6.3)
figure(SHOTS / "06-functions.png", "Figure 6.6 — Level 4: functions inside a file", width=6.3)
para("Node sizes differ per level (domain cards are larger than function pills), and each node exposes an inspector "
     "with statistics such as file count, links, dependants and a one-line summary. For small graphs the layout uses a "
     "balanced grid; larger graphs use a layered barycenter layout to keep direction readable.")
h2("6.5 Analyze a change")
para("This screen turns a selected file (or function) and change type into a sentence-first answer, followed by "
     "supporting detail. Results are grouped into sections: what changed, what is directly affected, what is "
     "indirectly affected, how far the ripple travels, which tests to run and the risk explanation. Tabs expose the "
     "ripple timeline, impact heatmap, path viewer and before/after comparison.")
figure(SHOTS / "07-impact-sentence.png", "Figure 6.7 — Impact screen: sentence-first summary and risk result", width=6.3)
figure(SHOTS / "08-impact-heatmap.png", "Figure 6.8 — Impact heatmap showing affected areas", width=6.3)
figure(SHOTS / "09-impact-paths.png", "Figure 6.9 — Path viewer showing dependency chains from the change", width=6.3)
figure(SHOTS / "10-impact-before-after.png", "Figure 6.10 — Before/after comparison for a simulated change", width=6.3)
para("What-if simulation lets the user choose an operation (edit, delete, rename, break reference, add/remove "
     "dependency) without touching the file system. The backend snapshots the sources in memory, mutates a copy, "
     "rebuilds and measures the effect, then restores the original sources.")
h2("6.6 Guided demo")
para("A three-step walkthrough introduces the product without requiring any setup: step 1 understand the domains, "
     "step 2 simulate a real change, step 3 read the results (risk, direct/indirect impact, depth and tests). It "
     "supports Next, Back, Restart and Exit.")
figure(SHOTS / "17-demo.png", "Figure 6.11 — Three-step guided demo", width=6.3)
h2("6.7 History and reports")
para("History and reports were merged into a single Activity page with tabs. The timeline lists analysis events "
     "(initial, impact, simulation, live), each with label, time, risk level and affected count. Reports expose "
     "Markdown, JSON and SARIF downloads and a printable PDF view using the browser print dialog.")
figure(SHOTS / "16-activity.png", "Figure 6.12 — Activity page: event history and reports", width=6.3)
figure(SHOTS / "12-report.png", "Figure 6.13 — Printable report view", width=6.3)
h2("6.8 Health and settings")
para("Health summarises architecture findings such as circular dependencies, broken references and architecture rule "
     "violations, together with domain and external-dependency counts. Settings edits thresholds, critical patterns, "
     "weights and other configuration through the API; the page is reachable with `?settings=1`.")
figure(SHOTS / "13-health.png", "Figure 6.14 — Architecture health screen", width=6.3)
h2("6.9 Live monitoring indicator")
para("The `MonitorBadge` in the project header subscribes to the WebSocket. It shows the current state (watching, "
     "updating, paused or error), the file that changed and, on click, the last analysis time/version plus "
     "pause/resume/reanalyze controls. Because updates arrive as WebSocket messages, the page does not reload.")
h2("6.10 Legacy graph and editor integration")
para("The original Sigma.js/graphology graph remains available at `#/g/{id}` for users who want the raw file graph. "
     "The VS Code extension opens the same analysis from the editor. The browser UI uses `#/p/{id}` for the business "
     "views.")
h2("6.11 UI verification")
bullets([
    "Every route was rendered and checked in headless Chrome: home, overview, architecture levels, impact, activity, "
    "health and the legacy graph.",
    "Playwright/Chrome DOM checks confirmed canvas nodes, breadcrumbs, inspector and empty-error states.",
    "The Vite production build and TypeScript check pass with no errors.",
    "Screenshots in this section are actual captures from the running application.",
])

# ================================================================== 7 CODE
page_break()
h1("7. Code Implementation")
para("This section maps the design to the implemented repository and explains the important algorithms.")
h2("7.1 Repository layout")
table(
    ["Path", "Contents"],
    [
        ["src/blast_radius/engine/", "Core analysis modules: sources, analysis, lang/, graph, impact, risk, explain, report, delta, tests_map, tiers, rules, ai, config, project, architecture"],
        ["src/blast_radius/server/", "FastAPI app, WebSocket hub, live watcher, simulation, SQLite store, static UI host"],
        ["src/blast_radius/cli.py", "Commands: serve, analyze, whatif, diff, init, hook"],
        ["src/blast_radius/samples/", "bank_demo, sample_python_project, library_java, notes_go"],
        ["ui/src/", "React app: Home, App, api, legacy graph/panels and business/ views"],
        ["ui/src/business/", "Overview, Architecture, Impact, ImpactPanels, Activity, Health, GuidedDemo, MonitorBadge, Reports, business.css"],
        ["ui/src/business/architecture/", "SVG canvas, chrome (toolbar/breadcrumbs/inspector), graph builders, layout and types"],
        ["tests/", "pytest suite: CLI, languages, project, python, risk, server, tiers"],
        ["vscode-extension/", "Editor integration"],
        [".github/", "CI workflow and GitHub Action assets"],
        ["docs/", "Guides, configuration/how-it-works/risk docs, screenshots, diagrams, document builders and this report"],
        ["Dockerfile, docker-compose.yml, start scripts, pyproject.toml", "Packaging, dependency declaration and startup"],
    ],
    widths=[2.15, 4.65], font=9,
)
h2("7.2 Engine modules")
table(
    ["Module", "Implemented responsibility"],
    [
        ["sources.py", "Discover source files, detect languages, read ignore files, decide whether a file is ignored"],
        ["lang/python.py", "Python AST analysis: classes, functions, imports, calls, docstrings, line ranges"],
        ["lang/generic.py, lang/link.py", "tree-sitter/pattern-based analysis for other languages; link extraction"],
        ["analysis.py", "Run every language analyzer and merge per-file facts, language summary and limitations"],
        ["graph.py", "Build the NetworkX dependency graph; compute metrics (fan-in/out, centrality, depth, cycles)"],
        ["impact.py", "Reverse BFS from changed file(s)/function(s); confirmed vs possible; paths; depth; critical detection"],
        ["risk.py", "12 indicators, configurable weights/thresholds, square-root normalisation, policy floors, reasons"],
        ["explain.py", "Offline plain-language explanation; optional Ollama/OpenAI-compatible/Anthropic provider"],
        ["report.py", "Markdown, JSON and SARIF reports from an impact + risk result"],
        ["delta.py", "Compare two snapshots for before/after and diff views"],
        ["tests_map.py", "Infer tests to run for affected code using test patterns and graph reachability"],
        ["rules.py", "Architecture rule checks and critical-pattern matching"],
        ["tiers.py", "Classify files into logical tiers (UI, service, data, test, config, auth, etc.)"],
        ["ai.py", "Optional LLM client with fact-only payload and environment-based API keys"],
        ["config.py", "Defaults, loading/validating blast.yml, thresholds and weights"],
        ["project.py", "Project object: load/rebuild sources, analysis, graph, cached architecture, function graph, impact entry point"],
        ["architecture.py", "Presentation-only grouping into domains/modules/files/capabilities/external/health"],
    ],
    widths=[1.6, 5.2], font=9,
)
h2("7.3 Source discovery and parsing")
para("`sources.py` walks the repository, decides the language from the extension and filters paths. `read_ignore_files` "
     "combines `.gitignore`, `.blastignore` and `blast.yml`. The Python analyzer uses `ast` to collect imports, "
     "classes, functions, calls and their line ranges. The generic analyzer uses tree-sitter when available, otherwise "
     "a regex fallback that still captures imports and function declarations. `analysis.py` merges results into one "
     "dictionary with per-file facts, language counts and limitations.")
code("sources = discover(root, cfg)\n"
     "facts   = analyze_sources(sources)          # python ast + tree-sitter/generic\n"
     "graph   = build_graph(facts)                 # NetworkX DiGraph\n"
     "metrics = graph_metrics(graph)               # fan-in/out, centrality, depth, cycles")
h2("7.4 Impact analysis")
para("Impact is computed with reverse breadth-first search: starting from the changed file (or the files containing "
     "the changed function), the engine walks incoming edges to find every file that depends on it, recording the "
     "distance. Direct neighbours are the first ring; their reach is indirect impact. For function-level analysis the "
     "call graph is traversed the same way. The result includes changed files, direct and indirect lists with paths, "
     "maximum depth, affected functions (function level), critical files, and tests to run. Impact is classified as "
     "confirmed where a static edge exists; uncertain paths can be reported separately rather than overstated.")
h2("7.5 Risk scoring")
para("`risk.assess(metrics, impact, cfg, broken, tests, churn)` implements the formula in Section 4.11. It builds raw "
     "and normalised indicator values, applies weights, sums points, computes the base score, evaluates policy floors, "
     "clamps to 0\u2013100, assigns the level using thresholds, and returns contributions, overrides, reasons and "
     "critical lists. Missing tests or churn data simply leave the corresponding indicator at zero; they are not "
     "guessed.")
code("raw = {direct_ratio, transitive_ratio, fan_in, fan_out, depth, centrality,\n"
     "       cycle, symbol_ratio, criticality, broken_refs, untested, churn}\n"
     "normalised = sqrt(clamp(ratio))  (or clamp(value))\n"
     "points_i = 100 * weight_i * normalised_i / sum(weights)\n"
     "score = round(min(100, max(base_score, *floor_levels)), 1)")
h2("7.6 Business architecture builder")
para("`architecture.build(project)` produces an overview, summary text, domains with nested modules/files, aggregated "
     "domain/module/file edges, external imports, capabilities and health findings. `_domain_of` uses explicit "
     "`domains:` globs first, then a common-root and folder heuristic. `_agg_edges` sums file edges per module and "
     "domain to obtain weight, confirmed and possible counts. The builder is cached on the Project and invalidated on "
     "rebuild.")
h2("7.7 Simulation")
para("`server/simulate.py` takes a project, a change kind (`edit`, `delete`, `break_reference`, `add_dependency`, "
     "`remove_dependency`) and the file/other target. The endpoint snapshots the current sources, produces the "
     "mutated source map in memory, rebuilds the project to observe the new graph/impact, computes the risk, builds "
     "the report, and restores the original sources and rebuilds. The user's real files are never written.")
h2("7.8 Live monitoring")
para("For local folder projects the server starts an asynchronous `watchfiles.awatch` watcher. A filter rejects paths "
     "in `NOISE_DIRS` and paths ignored by configuration/gitignore. Accepted batches are debounced (250 ms, step "
     "50 ms) and trigger a project rebuild. The `Live` state records `analyzing`, `last_file`, `last_analysis`, "
     "`version`, `paused` and errors. `Hub` broadcasts `analysis` messages (started, completed, failed) over the "
     "WebSocket to all connected clients. `GET /monitor` reports state; `POST /monitor` accepts pause, resume and "
     "reanalyze. Paused projects still drain the watcher but do not rebuild; resume + reanalyze reconciles missed "
     "changes.")
h2("7.9 Explanations and reports")
para("`explain.py` builds a plain-language summary from impact and risk facts. If AI is configured, a provider is "
     "called with structured facts; otherwise the offline template is used. `report.py` renders Markdown, JSON and "
     "SARIF, suitable for humans, automation and code-scanning dashboards. The UI also offers a printable report view "
     "that converts to PDF through the browser.")
h2("7.10 API and WebSocket interface")
table(
    ["Endpoint", "Purpose"],
    [
        ["GET /api/health, GET /api/samples", "Service health and bundled demo list"],
        ["GET/POST /api/projects, POST /api/projects/upload, GET/DELETE /api/projects/{id}", "Create/list/fetch/delete projects"],
        ["POST /api/projects/{id}/refresh", "Rebuild analysis on demand"],
        ["GET /api/projects/{id}/graph", "Raw file graph (legacy view, CLI data)"],
        ["GET /api/projects/{id}/architecture", "Business domains/modules/files/capabilities/external/health"],
        ["GET /api/projects/{id}/function-graph?file=", "Function-level call graph for a file"],
        ["GET /api/projects/{id}/functions, /source, /search-index, /callgraph", "Inspector, source viewer, search and call-graph data"],
        ["POST /api/projects/{id}/impact", "File or function impact + risk + explanation"],
        ["GET /api/projects/{id}/git, POST /diff, POST /changes", "Git state, diff impact and change-driven analysis"],
        ["POST /api/projects/{id}/simulate", "What-if simulation in memory"],
        ["GET/POST /api/projects/{id}/monitor", "Live status; pause/resume/reanalyze"],
        ["POST /api/projects/{id}/live, GET /events, /events/{seq}, DELETE /events, POST /live", "Legacy live/event APIs kept for compatibility"],
        ["GET /api/projects/{id}/report?seq=&format=md|json|sarif", "Download a report"],
        ["GET/PUT /api/projects/{id}/config", "Read/update configuration"],
        ["WS /api/projects/{id}/ws", "Project WebSocket (events, analysis status, monitor state)"],
    ],
    widths=[3.2, 3.6], font=9,
)
h2("7.11 Frontend code")
table(
    ["File", "Responsibility"],
    [
        ["ui/src/Home.tsx + business/home.css", "GitHub-first home: URL input, progress states, local folder picker, ZIP upload, demo and recents"],
        ["ui/src/App.tsx", "Hash routing: #/ home, #/p/{id} business app, #/g/{id} original graph; home shell and styles"],
        ["ui/src/api.ts", "Typed API client: project, architecture, functionGraph, impact, simulate, monitor, reports and WebSocket messages"],
        ["ui/src/business/BusinessApp.tsx", "Project shell, 4-item navigation, header actions, MonitorBadge, guided demo, settings routing"],
        ["business/Overview.tsx", "Summary cards, hotspots, recent activity and demo entry"],
        ["business/Architecture.tsx", "Level state, drill-down, deep links (?domain&module&file), search and breadcrumbs"],
        ["business/architecture/buildVisibleGraph.ts", "Level builders (domain/module/file/function), grid and barycenter layouts, `locate`"],
        ["business/architecture/ArchitectureCanvas.tsx", "SVG nodes/edges, weighted edges and pills, pan/zoom, selection"],
        ["business/architecture/ArchitectureChrome.tsx", "Toolbar, breadcrumbs, level chip, legend, inspector"],
        ["business/architecture/graphTypes.ts", "Node/edge types, per-level sizes and stats"],
        ["business/Impact.tsx", "Sectioned impact results, simulation controls, sentence-first summary"],
        ["business/ImpactPanels.tsx", "RippleTimeline, ImpactHeatmap, PathViewer, BeforeAfter"],
        ["business/Activity.tsx", "Event timeline and report downloads/printing"],
        ["business/Reports.tsx", "Printable report rendering"],
        ["business/Health.tsx", "Architecture health findings"],
        ["business/GuidedDemo.tsx", "Three-step demo"],
        ["business/MonitorBadge.tsx", "WebSocket-driven monitoring status and controls"],
        ["ui/src/GraphView.tsx, panels/*", "Original Sigma graph view and panels (preserved)"],
        ["ui/src/picker.ts", "Browser folder picker and polling registration helper"],
    ],
    widths=[2.3, 4.5], font=9,
)
h2("7.12 Configuration and extensibility")
para("`blast.yml` is optional. The main keys are `ignore`, `domains`, `critical_patterns`, `thresholds`, `weights`, "
     "`test_patterns`, `rules`, `manual_edges`, `fail_on` and `ai`. Validation reports invalid values. `blast init` "
     "writes a fully commented example file. The architecture rules and risk weights make the tool tunable without "
     "code changes.")
h2("7.13 CLI, editor and CI integration")
table(
    ["Interface", "Implemented behaviour"],
    [
        ["`blast serve`", "Start the dashboard/API on http://127.0.0.1:8765"],
        ["`blast analyze`", "Summary of a codebase: hotspots, cycles, broken references"],
        ["`blast whatif`", "Impact of changing files/functions (`file.py` or `file.py::func`)"],
        ["`blast diff`", "Impact of everything changed since a git branch/commit; supports `--fail-on` CI gate"],
        ["`blast init`", "Create a commented `blast.yml`"],
        ["`blast hook`", "Install or remove a git pre-push hook"],
        ["VS Code extension", "Open the analysed project and view results from the editor"],
        ["GitHub Action / hooks", "Run diff analysis and fail when the risk exceeds the configured level"],
    ],
    widths=[1.7, 5.1], font=9,
)
h2("7.14 Safety and security")
bullets([
    "The analysed repository is read-only: no generated files, no modification, no execution of user code.",
    "Simulations mutate only an in-memory copy and restore the original sources afterwards.",
    "Source access endpoint resolves within the project root; path traversal attempts return 404.",
    "Local paths accept only existing directories; invalid URLs and folders return clear 4xx errors.",
    "AI keys are read from environment variables, never stored in configuration; `send_code` defaults to false.",
    "CORS/static serving are local-first; the default bind is 127.0.0.1.",
])
h2("7.15 Build and run")
code("python -m venv venv && .\\venv\\Scripts\\activate\n"
     "pip install -e .\n"
     "cd ui && npm install && npm run build && cd ..\n"
     "blast serve --port 8765        # or:  python -m blast_radius.cli serve --port 8765")
para("Alternative startup scripts (`start.bat`, `start.sh`) and Docker files (`Dockerfile`, `docker-compose.yml`) are "
     "included in the repository.")

# ================================================================== 8 TESTING
h1("8. Testing, Verification and Results")
h2("8.1 Automated tests")
para("The pytest suite contains 72 passing tests across seven files. Tests cover the CLI, language analysis, project "
     "loading/rebuilding, Python AST facts, risk scoring, server endpoints/projects and tiers.")
table(
    ["Test file", "Area covered"],
    [
        ["test_cli.py", "CLI commands and output paths"],
        ["test_languages.py", "Python, Java, Go and generic language extraction"],
        ["test_project.py", "Project rebuilds, architecture caching and impact entry points"],
        ["test_python.py", "Python symbols, imports and calls"],
        ["test_risk.py", "Indicators, weights, thresholds and policy floors"],
        ["test_server.py", "API creation, graph/impact/architecture/simulation/monitor endpoints"],
        ["test_tiers.py", "File tier classification"],
    ],
    widths=[1.7, 5.1], font=9,
)
code("$ python -m pytest -q\n72 passed, 1 warning in 10.13s")
h2("8.2 Live monitoring acceptance checks")
table(
    ["Scenario", "Observed result"],
    [
        ["Save an edited file", "Links 2 → 3; history records \u201cSaved auth.py\u201d; version 0 → 1"],
        ["Create a file", "File count 4 files"],
        ["Rename a file", "Old node removed, new node present; no stale node"],
        ["Delete a file", "File count decreases; links removed"],
        ["Write inside node_modules", "Ignored; file count unchanged"],
        ["Pause, edit, resume", "Version frozen while paused; increments after resume"],
        ["Reanalyze", "Missed changes reconciled; event recorded"],
        ["Rapid saves", "Debounced (250 ms) into one analysis"],
        ["Invalid URL / missing folder", "Clean 4xx error message"],
        ["Path traversal on /source", "404"],
    ],
    widths=[2.2, 4.6], font=9,
)
h2("8.3 UI and build verification")
bullets([
    "`tsc --noEmit` completes cleanly.",
    "`vite build` completes cleanly.",
    "All routes rendered under headless Chrome with DOM checks: home, overview, architecture levels, impact screen, "
    "activity, health, guided demo and the original Sigma graph route.",
    "Screenshots used in this document were captured from the live server.",
    "CLI verified with UTF-8 console encoding (a pre-existing Windows console limitation for non-UTF-8 code pages).",
])
h2("8.4 Results")
para("The project delivers a working end-to-end pipeline: repository ingestion, static analysis, business-domain "
     "visualisation, impact and risk analysis, simulation, live monitoring, history and reports. All existing engine "
     "features remain available through the API and CLI, while the new UI provides a clearer, domain-oriented path "
     "from a business question to a concrete list of affected files and tests.")

# ================================================================== 9 LIMITATIONS
page_break()
h1("9. Limitations and Future Scope")
h2("9.1 Current limitations")
bullets([
    "Static analysis cannot see dependencies created at runtime (reflection, plugin loading, string-based imports); "
    "manual edges can fill some gaps.",
    "Domain grouping is heuristic unless `domains:` is configured.",
    "Python has the richest parser support; other languages depend on tree-sitter accuracy or a reduced fallback.",
    "Risk is a heuristic prioritisation aid, not a probability of failure.",
    "History is local SQLite with a 300-event cap per project.",
    "Live monitoring via the browser folder picker uses polling, while local-path projects use the faster backend "
    "watcher.",
])
h2("9.2 Future scope")
bullets([
    "Broader tree-sitter language coverage and call-graph accuracy.",
    "Richer architecture rule packs and policy-as-code checks.",
    "Team-shared history and dashboards with authentication.",
    "Editor inline annotations and quick-fix previews.",
    "Better layout algorithms for very large domains and clustering of related modules.",
    "Calibration of risk weights using historical defect data.",
])

# ================================================================== 10 CONCLUSION
h1("10. Conclusion and References")
para("Blast Radius demonstrates that change-impact analysis can be both rigorous and understandable. By combining "
     "static dependency analysis, reverse reachability, an explainable risk model and a business-domain presentation "
     "layer, it lets developers see the consequences of a change before making it. The architecture is deliberately "
     "modular and safe: the engine is pure Python, storage is local, simulations are in memory, and optional AI "
     "enrichment never sends code by default. With 72 passing tests, a clean production build and verified live "
     "monitoring, the system is ready for demonstration and further extension.")
h2("References")
for ref in [
    "[1] FastAPI documentation — https://fastapi.tiangolo.com/",
    "[2] NetworkX documentation — https://networkx.org/",
    "[3] Python `ast` module — https://docs.python.org/3/library/ast.html",
    "[4] tree-sitter — https://tree-sitter.github.io/tree-sitter/",
    "[5] watchfiles — https://github.com/samuelcolvin/watchfiles",
    "[6] React documentation — https://react.dev/",
    "[7] Vite documentation — https://vite.dev/",
    "[8] Sigma.js and graphology — https://www.sigmajs.org/ , https://graphology.github.io/",
    "[9] SARIF specification — https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html",
    "[10] pytest documentation — https://docs.pytest.org/",
]:
    p = doc.add_paragraph(ref)
    p.paragraph_format.space_after = Pt(4)

# ================================================================== 11 REVIEW
page_break()
h1("11. Review Submission Points (for review)")
para("The following four points summarise the stage-wise deliverables of the project. Each point lists where the "
     "evidence can be found in this document and in the repository.")
for num, title, desc, evidence in [
    ("1.", "Design Stage (System Architecture and UML Diagrams)",
     "The complete design of the system, starting from the problem and design principles. It documents the four-layer "
     "architecture (presentation, API, analysis engine, data), every component's responsibility, the shared analysis "
     "pipeline, the SQLite history schema, the business-domain hierarchy, the risk-scoring model and the "
     "user-interface information architecture.",
     "Figures 4.1\u20134.9: system architecture, analysis pipeline, ER diagram, domain hierarchy, use-case diagram, "
     "class diagram, sequence diagram for analysis, sequence diagram for live monitoring and UI navigation. "
     "Source files: `src/blast_radius/engine/project.py`, `architecture.py`, `risk.py`, `server/app.py`, `store.py`."),
    ("2.", "Data Collection",
     "All data the system ingests and how it is obtained: repository sources from GitHub URLs, local folders, ZIP "
     "uploads and bundled samples; ignore/noise filtering; language parsing of Python and other languages; internal "
     "imports and external libraries; git change history and churn; tests; configuration (`blast.yml`, `.blastignore`); "
     "business-domain mapping; persistence of projects and events in SQLite, plus privacy and data-quality controls.",
     "Section 5 (tables 5.1\u20135.9 and sample datasets); configuration example `src/blast_radius/samples/bank_demo/blast.yml`; "
     "parsers under `src/blast_radius/engine/lang/`, `sources.py`, `analysis.py`, `tests_map.py` and `server/store.py`."),
    ("3.", "Implementation on User Interface",
     "The implemented React/TypeScript interface with a professional dark theme: GitHub-first home, project shell with "
     "live monitoring badge, overview dashboard, progressive architecture canvas (domain \u2192 module \u2192 file "
     "\u2192 function) with breadcrumbs/search/inspector/zoom, sentence-first impact screen with ripple timeline, "
     "heatmap, path viewer and before/after comparison, three-step guided demo, activity/history and reports, health "
     "and settings screens.",
     "Section 6 with Figures 6.1\u20136.14 (actual application screenshots); code under `ui/src/` and "
     "`ui/src/business/` including `architecture/` canvas components."),
    ("4.", "Code Implementation",
     "The complete implementation of the backend engine, API, live monitoring, simulation, reporting, CLI, editor "
     "extension and automation. It explains each module, the key algorithms (reverse BFS impact, 12-indicator risk "
     "scoring with policy floors, architecture aggregation, in-memory simulation, debounced watchfiles monitoring), "
     "the REST/WebSocket interface, configuration, security/safety measures, build instructions and the verification "
     "results (72 passing tests, clean TypeScript/Vite build, live-monitoring acceptance checks).",
     "Section 7 (repository layout, engine modules, endpoints, frontend files, config, CLI/CI) and Section 8 (tests). "
     "Primary files: `src/blast_radius/engine/*.py`, `server/app.py`, `server/simulate.py`, `server/store.py`, "
     "`cli.py`, `tests/`, `.github/` and `vscode-extension/`."),
]:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(f"{num} {title}")
    r.bold = True
    r.font.size = Pt(13)
    r.font.color.rgb = NAVY
    para(desc)
    pe = doc.add_paragraph()
    re = pe.add_run("Evidence: ")
    re.bold = True
    re.font.size = Pt(9.5)
    re.font.color.rgb = CYAN
    re2 = pe.add_run(evidence)
    re2.font.size = Pt(9.5)
    re2.font.color.rgb = GREY
    pe.paragraph_format.space_after = Pt(12)
para("— End of document —", italic=True, color=GREY, align=WD_ALIGN_PARAGRAPH.CENTER)

OUT.parent.mkdir(parents=True, exist_ok=True)
doc.save(OUT)
print("saved", OUT, OUT.stat().st_size)
