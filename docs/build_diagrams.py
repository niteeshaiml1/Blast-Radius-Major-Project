"""Generate the architecture / UML diagrams used in the complete project document."""
from __future__ import annotations

import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent / "diagrams"
OUT.mkdir(parents=True, exist_ok=True)

NAVY = "#0B2A4A"
CYAN = "#0E7490"
BLUE = "#1D4ED8"
LIGHT = "#EAF3F9"
LIGHT2 = "#F4F7FA"
GREEN = "#166534"
AMBER = "#B45309"
GREY = "#475569"
BORDER = "#94A3B8"
WHITE = "#FFFFFF"
RED = "#B91C1C"
PURPLE = "#5B21B6"

FONTS = "C:/Windows/Fonts"


def f(size, bold=False, mono=False, italic=False):
    if mono:
        name = "consola.ttf"
    elif bold:
        name = "segoeuib.ttf"
    elif italic:
        name = "segoeuii.ttf"
    else:
        name = "segoeui.ttf"
    return ImageFont.truetype(os.path.join(FONTS, name), size)


def wrap(draw, text, font, maxw):
    lines = []
    for raw in text.split("\n"):
        words, cur = raw.split(" "), ""
        for w in words:
            trial = (cur + " " + w).strip()
            if draw.textlength(trial, font=font) <= maxw or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
    return lines


def box(d, x, y, w, h, title, body="", *, fill=WHITE, outline=BORDER, tcolor=NAVY,
        title_size=22, body_size=17, radius=14, lw=2, mono_body=False, align="center",
        bold_title=True, pad=14):
    d.rounded_rectangle([x, y, x + w, y + h], radius=radius, fill=fill, outline=outline, width=lw)
    tf = f(title_size, bold=bold_title)
    bf = f(body_size, mono=mono_body)
    yy = y + pad
    for line in wrap(d, title, tf, w - 2 * pad):
        tw = d.textlength(line, font=tf)
        d.text((x + (w - tw) / 2 if align == "center" else x + pad, yy), line, font=tf, fill=tcolor)
        yy += title_size + 5
    if body:
        yy += 3
        for line in wrap(d, body, bf, w - 2 * pad):
            tw = d.textlength(line, font=bf)
            d.text((x + (w - tw) / 2 if align == "center" else x + pad, yy), line, font=bf, fill=GREY)
            yy += body_size + 5


def label(d, x, y, text, size=17, color=GREY, bold=False, anchor="la"):
    d.text((x, y), text, font=f(size, bold=bold), fill=color, anchor=anchor)


def arrow(d, p1, p2, color=NAVY, width=3, dashed=False, head=13):
    x1, y1 = p1
    x2, y2 = p2
    if dashed:
        import math
        dist = math.hypot(x2 - x1, y2 - y1)
        n = int(dist // 14)
        for i in range(n):
            if i % 2 == 0:
                a = i / n
                b = min(1.0, (i + 1) / n)
                d.line([(x1 + (x2 - x1) * a, y1 + (y2 - y1) * a), (x1 + (x2 - x1) * b, y1 + (y2 - y1) * b)],
                       fill=color, width=width)
    else:
        d.line([p1, p2], fill=color, width=width)
    import math
    ang = math.atan2(y2 - y1, x2 - x1)
    a1 = ang + math.pi * 0.85
    a2 = ang - math.pi * 0.85
    d.polygon([(x2, y2),
               (x2 + head * math.cos(a1), y2 + head * math.sin(a1)),
               (x2 + head * math.cos(a2), y2 + head * math.sin(a2))], fill=color)


def poly_arrow(d, pts, color=NAVY, width=3, dashed=False):
    for i in range(len(pts) - 2):
        if dashed:
            arrow(d, pts[i], pts[i + 1], color, width, dashed=True, head=1)
        else:
            d.line([pts[i], pts[i + 1]], fill=color, width=width)
    arrow(d, pts[-2], pts[-1], color, width, dashed=dashed)


def base(w, h, title, subtitle=""):
    img = Image.new("RGB", (w, h), WHITE)
    d = ImageDraw.Draw(img)
    d.text((w / 2, 34), title, font=f(36, bold=True), fill=NAVY, anchor="ma")
    if subtitle:
        d.text((w / 2, 86), subtitle, font=f(19), fill=GREY, anchor="ma")
    d.line([(60, 118), (w - 60, 118)], fill="#D7E1EA", width=2)
    return img, d


# --------------------------------------------------------------------------- 1. system architecture
def system_architecture():
    W, H = 1700, 1200
    img, d = base(W, H, "System Architecture of Blast Radius",
                  "Static, offline-first analysis: an empty repository is zero-risk to run, and analysed code is never executed")
    # presentation
    d.rounded_rectangle([50, 140, W - 50, 330], radius=18, fill=LIGHT2, outline="#CBD5E1", width=2)
    label(d, 72, 154, "1 · PRESENTATION LAYER", 18, CYAN, True)
    y = 195
    box(d, 70, y, 500, 115, "Web UI — React 19 + TypeScript + Vite",
        "Home · Overview · Business Architecture canvas · Impact · Activity · Health", fill=WHITE)
    box(d, 590, y, 320, 115, "VS Code Extension", "Open, re-analyse and see\nlive change awareness", fill=WHITE)
    box(d, 930, y, 300, 115, "CLI — blast", "serve · analyze · whatif · diff\ninit · hook", fill=WHITE)
    box(d, 1250, y, 380, 115, "GitHub Action / Git hooks", "PR and pre-push quality gates\n(report + fail-on)", fill=WHITE)

    # API layer
    d.rounded_rectangle([50, 360, W - 50, 585], radius=18, fill=LIGHT, outline="#CBD5E1", width=2)
    label(d, 72, 374, "2 · API LAYER — FastAPI + Uvicorn (asynchronous, WebSocket-capable)", 18, CYAN, True)
    y = 420
    box(d, 70, y, 420, 140, "REST API  /api/...",
        "projects · graph · architecture · function-graph\nimpact · simulate · monitor · report · config", fill=WHITE)
    box(d, 510, y, 350, 140, "WebSocket  /ws",
        "analysis started / completed / failed\nevents · impact updates", fill=WHITE)
    box(d, 880, y, 350, 140, "Live Watcher",
        "watchfiles · 250 ms debounce\npause / resume / reanalyze", fill=WHITE)
    box(d, 1250, y, 380, 140, "Static UI host + samples",
        "serves the built Vite bundle\nand bundled demo repositories", fill=WHITE)

    # Engine
    d.rounded_rectangle([50, 620, W - 50, 1000], radius=18, fill="#F8FAFC", outline="#CBD5E1", width=2)
    label(d, 72, 634, "3 · ANALYSIS ENGINE — pure Python, deterministic, no network calls required", 18, CYAN, True)
    y1, y2 = 680, 855
    xs1 = [70, 372, 674, 976, 1278]
    names = [
        ("sources.py", "File discovery · ignore rules\n.gitignore / .blastignore"),
        ("analysis.py", "Python AST + tree-sitter\nsymbols, imports, calls"),
        ("graph.py", "NetworkX dependency graph\nfan-in / fan-out / cycles"),
        ("impact.py", "Reverse BFS\nconfirmed vs possible impact"),
        ("architecture.py", "Domains · modules · capabilities\nexternal imports · health"),
    ]
    for x, (t, b) in zip(xs1, names):
        box(d, x, y1, 285, 145, t, b, fill=WHITE, mono_body=False, title_size=21, body_size=16)
    xs2 = [70, 312, 554, 796, 1038, 1280]
    names2 = [
        ("risk.py", "12 weighted indicators +\npolicy floors → 0–100"),
        ("explain.py", "Plain-language explanation\n(offline or LLM)"),
        ("report.py", "Markdown · JSON · SARIF\n+ printable PDF"),
        ("delta.py", "Diff two snapshots\n(history change view)"),
        ("tests_map.py", "Which tests to run for\naffected code"),
        ("rules.py", "Architecture rule violations\nand critical patterns"),
    ]
    for x, (t, b) in zip(xs2, names2):
        box(d, x, y2, 225, 125, t, b, fill=WHITE, title_size=19, body_size=15)
    label(d, 72, 640 + 360, "All engines share one Project object and a cached AnalysisResult; rebuilds are incremental per file where possible.", 16, GREY)

    # storage
    d.rounded_rectangle([50, 1035, W - 50, 1170], radius=18, fill=LIGHT2, outline="#CBD5E1", width=2)
    label(d, 72, 1049, "4 · DATA & STORAGE", 18, CYAN, True)
    y = 1085
    box(d, 70, y, 380, 70, "SQLite history", "~/.blast-radius/blast.db · projects + events", title_size=19, body_size=15, fill=WHITE)
    box(d, 470, y, 380, 70, "In-memory project cache", "Project objects, graphs, architecture", title_size=19, body_size=15, fill=WHITE)
    box(d, 870, y, 380, 70, "Target repository + Git", "analysed source files and history", title_size=19, body_size=15, fill=WHITE)
    box(d, 1270, y, 360, 70, "Simulation snapshots", "in-memory only, restored after run", title_size=19, body_size=15, fill=WHITE)

    # vertical arrows between layers
    for x in (320, 720, 1120, 1520):
        arrow(d, (x, 310), (x, 358), width=3)
        arrow(d, (x, 565), (x, 618), width=3)
    arrow(d, (300, 995), (300, 1033), width=3)
    arrow(d, (1200, 995), (1200, 1033), width=3)
    label(d, 1520, 336, "HTTP / WS", 15, GREY)
    label(d, 1520, 592, "in-process calls", 15, GREY)
    img.save(OUT / "01-system-architecture.png")


# --------------------------------------------------------------------------- 2. pipeline
def analysis_pipeline():
    W, H = 1700, 620
    img, d = base(W, H, "Static Analysis Pipeline",
                  "Every request that needs fresh data runs through the same deterministic sequence")
    stages = [
        ("Repository", "GitHub URL · local folder\nZIP upload · demo sample", LIGHT2),
        ("sources.py", "language detection\nignore rules · noise dirs", LIGHT),
        ("analysis.py", "AST + tree-sitter\nsymbols · imports · calls", LIGHT),
        ("graph.py", "nodes = files\nedges = imports", LIGHT),
        ("impact.py", "reverse BFS from changed\nfile / function", LIGHT),
        ("risk.py", "12 indicators + floors\nscore 0–100", LIGHT),
        ("explain / report", "sentence-first impact\nMD · JSON · SARIF · PDF", "#FEF3C7"),
    ]
    x, y, w, h, gap = 50, 200, 200, 160, 26
    for i, (t, b, fill) in enumerate(stages):
        box(d, x, y, w, h, t, b, fill=fill, title_size=21, body_size=15)
        if i < len(stages) - 1:
            arrow(d, (x + w, y + h / 2), (x + w + gap, y + h / 2))
        x += w + gap
    # inputs under sources/analysis/graph
    box(d, 290, 430, 300, 100, "Inputs: config + ignore",
        "blast.yml · .gitignore · .blastignore · domains", title_size=18, body_size=14, fill=WHITE)
    arrow(d, (350, 428), (350, 365), dashed=True, color=GREY)
    box(d, 610, 430, 320, 100, "Inputs: git history",
        "changed files vs branch · churn in last 90 days", title_size=18, body_size=14, fill=WHITE)
    arrow(d, (700, 428), (700, 365), dashed=True, color=GREY)
    box(d, 950, 430, 380, 100, "Inputs: tests + critical patterns",
        "test files reaching changed code · auth/payment words", title_size=18, body_size=14, fill=WHITE)
    arrow(d, (1100, 428), (1100, 365), dashed=True, color=GREY)
    label(d, W / 2, 572, "The same pipeline powers file-level impact, function-level impact, git-diff analysis, simulation, reports and the UI.",
          16, GREY, anchor="ma")
    img.save(OUT / "02-analysis-pipeline.png")


# --------------------------------------------------------------------------- 3. hierarchy
def hierarchy():
    W, H = 1700, 860
    img, d = base(W, H, "Business-Domain Hierarchy",
                  "The flat file graph is presented as Domain → Module → File → Function, with aggregated edges at every level")
    box(d, 560, 145, 420, 62, "Project · bank_demo", "root folder after common-path trimming", title_size=22, body_size=14)
    domains = [
        (60, "Customer Accounts", "accounts · models · security"),
        (430, "Loans", "loan services · models"),
        (800, "Finance & Security", "authorization · finance"),
        (1170, "Administration", "admin · API · config"),
    ]
    for x, t, b in domains:
        box(d, x, 260, 310, 92, t, b, fill=LIGHT, title_size=21, body_size=14)
        arrow(d, (770, 207), (x + 155, 258), color=NAVY)
    # modules under Customer Accounts
    mods = [(30, "accounts", "balance.py, transfers.py"), (330, "models", "account.py, user.py"), (630, "security", "authorization.py")]
    for x, t, b in mods:
        box(d, x, 405, 265, 92, "module · " + t, b, fill=WHITE, title_size=19, body_size=14)
        arrow(d, (215 + (x - 30) * 0.9, 354), (x + 132, 403), color=NAVY)
    files = [(30, "balance.py", "get_balance, apply_interest"), (330, "transfers.py", "transfer, validate"), (630, "authorization.py", "require_admin, check_role")]
    for x, t, b in files:
        box(d, x, 550, 265, 92, t, b, fill=WHITE, title_size=19, body_size=14)
        arrow(d, (x + 132, 499), (x + 132, 548), color=NAVY)
    funcs = [(30, "get_balance()", "size 208×76 · no edges yet"), (330, "transfer()", "function graph (limit 16)"), (630, "require_admin()", "critical pattern: auth")]
    for x, t, b in funcs:
        box(d, x, 695, 265, 76, t, b, fill="#ECFDF5", outline="#86EFAC", title_size=17, body_size=13)
        arrow(d, (x + 132, 644), (x + 132, 693), color=NAVY)
    # explanation panel
    x0 = 960
    d.rounded_rectangle([x0, 400, 1650, 790], radius=16, fill=LIGHT2, outline="#CBD5E1", width=2)
    label(d, x0 + 24, 418, "How the view is constructed", 22, NAVY, True)
    notes = [
        "1. Domain mapping: explicit `domains:` globs in blast.yml win; otherwise folder heuristics.",
        "2. Edge aggregation: file edges are summed per module and per domain (weight, confirmed, possible).",
        "3. Layout: balanced grid for ≤ 12 nodes; layered barycenter layout for larger graphs.",
        "4. Progressive drill-down: Domain → Module → File → Function, with breadcrumbs and deep links.",
        "5. Inspector: each node shows file count, links, dependants, risk hotspot and a one-line summary.",
        "6. External libraries are listed separately, never mixed into the business graph.",
    ]
    yy = 456
    for n in notes:
        for line in wrap(d, n, f(16), 1650 - x0 - 50):
            d.text((x0 + 26, yy), line, font=f(16), fill=GREY)
            yy += 24
        yy += 8
    img.save(OUT / "03-domain-hierarchy.png")


# --------------------------------------------------------------------------- 4. use case
def use_cases():
    W, H = 1700, 1020
    img, d = base(W, H, "UML Use-Case Diagram", "Actors and the capabilities exposed by Blast Radius")
    d.rounded_rectangle([360, 150, 1330, 960], radius=22, fill="#F8FAFC", outline="#CBD5E1", width=2)
    label(d, 845, 168, "Blast Radius — System Boundary", 22, CYAN, True, anchor="ma")

    def actor(x, y, name, role):
        d.ellipse([x - 22, y - 70, x + 22, y - 26], outline=NAVY, width=4, fill=WHITE)
        d.line([(x, y - 26), (x, y + 34)], fill=NAVY, width=4)
        d.line([(x - 46, y - 4), (x + 46, y - 4)], fill=NAVY, width=4)
        d.line([(x, y + 34), (x - 36, y + 92)], fill=NAVY, width=4)
        d.line([(x, y + 34), (x + 36, y + 92)], fill=NAVY, width=4)
        label(d, x, y + 104, name, 18, NAVY, True, anchor="ma")
        label(d, x, y + 130, role, 14, GREY, anchor="ma")

    actor(140, 470, "Developer", "primary actor")
    actor(140, 800, "Reviewer / Auditor", "reads reports")
    actor(1540, 420, "VS Code / File system", "source of edits")
    actor(1540, 740, "CI / Git hooks", "automated gate")

    def uc(y, text, x=470, w=370, fill=LIGHT):
        d.ellipse([x, y, x + w, y + 88], fill=fill, outline=CYAN, width=2)
        for i, line in enumerate(wrap(d, text, f(16, bold=False), w - 70)):
            tw = d.textlength(line, font=f(16))
            d.text((x + w / 2 - tw / 2, y + 30 - (len(wrap(d, text, f(16), w - 70)) - 1) * 9 + i * 20), line, font=f(16), fill=NAVY)

    left = [
        (200, "Connect repository\n(GitHub · folder · ZIP · demo)"),
        (330, "Explore business architecture\n(domain → module → file → function)"),
        (460, "Analyze a change /\nsimulate what-if"),
        (590, "Monitor live file edits"),
        (720, "Review history & reports"),
        (850, "Check architecture health"),
    ]
    right = [
        (265, "Explain impact and risk score"),
        (495, "Generate MD · JSON · SARIF · PDF"),
    ]
    for y, t in left:
        uc(y, t)
    for y, t in right:
        uc(y, t, x=860, w=380, fill="#FEF3C7")

    # actor associations
    for y, _ in left[:4]:
        d.line([(190, 520), (470, y + 44)], fill=BORDER, width=2)
    d.line([(190, 830), (470, 764)], fill=BORDER, width=2)
    d.line([(190, 830), (470, 894)], fill=BORDER, width=2)
    d.line([(1540, 490), (1190, 440)], fill=BORDER, width=2)
    d.line([(1540, 490), (1240, 309)], fill=BORDER, width=2)
    d.line([(1540, 800), (1240, 539)], fill=BORDER, width=2)
    d.line([(1540, 800), (1240, 359)], fill=BORDER, width=2)
    # include arrows
    arrow(d, (840, 470), (860, 539), dashed=True, color=GREY)
    arrow(d, (840, 560), (860, 539), dashed=True, color=GREY)
    label(d, 845, 512, "«include»", 14, GREY, anchor="ma")
    label(d, 845, 572, "«include»", 14, GREY, anchor="ma")
    label(d, W / 2, 990, "Dashed arrows are «include» relationships; solid lines associate actors with use cases.", 15, GREY, anchor="ma")
    img.save(OUT / "04-use-case.png")


# --------------------------------------------------------------------------- 5. class
def class_diagram():
    W, H = 1700, 1240
    img, d = base(W, H, "UML Class Diagram — Core Backend Model",
                  "The classes and data objects that carry a request from HTTP/WebSocket to the engine and back")

    def cls(x, y, w, h, name, attrs=(), methods=(), fill=WHITE, stereo=""):
        d.rounded_rectangle([x, y, x + w, y + h], radius=12, fill=fill, outline=NAVY, width=2)
        d.rectangle([x, y, x + w, y + 38], fill=NAVY)
        d.text((x + w / 2, y + 8), name, font=f(18, bold=True), fill=WHITE, anchor="ma")
        yy = y + 48
        if stereo:
            d.text((x + 12, yy), stereo, font=f(13, italic=True), fill=GREY)
            yy += 20
        for a in attrs:
            for line in wrap(d, a, f(14, mono=True), w - 24):
                d.text((x + 12, yy), line, font=f(14, mono=True), fill="#1E293B")
                yy += 18
        if attrs and methods:
            d.line([(x + 10, yy + 4), (x + w - 10, yy + 4)], fill=BORDER, width=1)
            yy += 12
        for m in methods:
            for line in wrap(d, m, f(14, mono=True), w - 24):
                d.text((x + 12, yy), line, font=f(14, mono=True), fill="#0F172A")
                yy += 18

    cls(60, 160, 370, 250, "FastAPI app (app.py)",
        ["+ projects: dict[str, Project]", "+ live: dict[str, Live]", "+ store: Store", "+ hub: Hub"],
        ["+ create_project(req)", "+ impact(pid, req)", "+ simulate(pid, req)", "+ report(pid, seq)", "+ monitor_control(pid, action)"])
    cls(520, 160, 400, 290, "Project (project.py)",
        ["- root: Path", "- cfg: dict", "- files: dict[str, SourceFile]", "- graph: nx.DiGraph", "- arch: dict | None"],
        ["+ rebuild()", "+ impact(file, kind, other)", "+ architecture() -> dict", "+ function_graph(file, limit=16)", "+ refresh_file(path)"])
    cls(1010, 160, 330, 220, "Store (store.py)",
        ["- path: str", "- _lock: Lock", "- _db: sqlite3.Connection"],
        ["+ add_project(...) -> id", "+ add_event(pid, event)", "+ projects()", "+ events(pid)", "+ delete_project(pid)"])
    cls(1420, 160, 230, 220, "Live (app.py)",
        ["+ analyzing: bool", "+ paused: bool", "+ last_file: str", "+ version: int"],
        ["+ watch()", "+ control(pause)", "+ status()"])

    cls(60, 520, 310, 190, "ProjectConfig", ["- ignore: list[str]", "- domains: dict", "- weights: dict", "- thresholds: dict", "- critical_patterns: list"],
        ["+ load(root)", "+ validate(cfg)"])
    cls(420, 520, 320, 190, "SourceFile", ["- path: str", "- language: str", "- text: str", "- symbols: list[Symbol]", "- imports: list[Import]"], [])
    cls(800, 520, 330, 190, "ImpactAnalyzer (impact.py)", ["- graph: nx.DiGraph", "- metrics: dict"], ["+ reverse_bfs(changed)", "+ analyze(level)", "+ direct / indirect / paths"])
    cls(1190, 520, 300, 190, "RiskAssessor (risk.py)", ["- weights: dict", "- thresholds: dict"], ["+ assess(metrics, impact)", "+ level_of(score)", "+ overrides / reasons"], fill="#FEF3C7")

    cls(60, 800, 310, 160, "SourceAnalyzer (analysis.py)", ["- analyzers: python, generic"], ["+ analyze(sources)", "+ merge results"])
    cls(420, 800, 320, 160, "GraphBuilder (graph.py)", ["- nodes", "- edges", "- cycles"], ["+ build(analysis)", "+ metrics()"])
    cls(800, 800, 330, 160, "ArchitectureBuilder", ["- domains_cfg", "- files"], ["+ build(project) -> dict", "+ _domain_of(path)", "+ _agg_edges(edges)"], fill="#ECFDF5")
    cls(1190, 800, 300, 160, "ReportBuilder (report.py)", ["- format: md | json | sarif"], ["+ build(project, event)", "+ explain(impact, risk)"], fill="#ECFDF5")

    cls(420, 1050, 620, 130, "Simulator (simulate.py)",
        ["+ simulate(project, kind, file, other)", "+ _targeted(kind, file, other)", "snapshots sources, mutates an in-memory copy, rebuilds, restores"],
        fill="#F5F3FF")

    # relations
    arrow(d, (430, 280), (518, 280), color=BLUE)
    label(d, 474, 252, "manages", 14, BLUE, anchor="ma")
    arrow(d, (920, 280), (1008, 280), color=BLUE)
    label(d, 964, 252, "persists", 14, BLUE, anchor="ma")
    poly_arrow(d, [(240, 410), (240, 460), (1418, 460), (1418, 382)], color=BLUE, dashed=True)
    label(d, 1000, 438, "polls status / toggles pause · resume · reanalyze", 14, BLUE, anchor="ma")
    arrow(d, (620, 450), (200, 520), color=BLUE)
    label(d, 390, 468, "has 1", 14, BLUE, anchor="ma")
    arrow(d, (720, 450), (580, 518), color=BLUE)
    label(d, 680, 468, "contains *", 14, BLUE, anchor="ma")
    arrow(d, (830, 450), (960, 518), color=BLUE)
    label(d, 906, 470, "runs", 14, BLUE, anchor="ma")
    arrow(d, (1130, 615), (1188, 615), color=BLUE)
    label(d, 1159, 588, "scores", 14, BLUE, anchor="ma")
    arrow(d, (560, 710), (560, 798), color=BLUE)
    arrow(d, (600, 710), (620, 798), color=BLUE)
    label(d, 600, 746, "parses", 14, BLUE)
    arrow(d, (900, 710), (900, 798), color=BLUE)
    label(d, 930, 746, "traverses", 14, BLUE)
    arrow(d, (1200, 710), (1050, 798), color=BLUE)
    label(d, 1140, 746, "formats", 14, BLUE)
    # simulator relations
    poly_arrow(d, [(420, 1115), (30, 1115), (30, 330), (58, 330)], color=PURPLE, dashed=True)
    label(d, 36, 1060, "in-memory snapshot / restore", 14, PURPLE)
    poly_arrow(d, [(730, 1050), (730, 960), (730, 960)], color=PURPLE, dashed=True)
    label(d, 750, 1000, "calls impact on mutated copy", 14, PURPLE)
    label(d, 60, 1205, "Solid arrows = association / dependency; dashed arrows = runtime interaction. Fields prefixed + public, - private.",
          15, GREY)
    img.save(OUT / "05-class-diagram.png")


# --------------------------------------------------------------------------- 6. sequence: analyze change
def sequence_analysis():
    W, H = 1750, 1060
    img, d = base(W, H, "UML Sequence Diagram — Analyse a Change",
                  "From a selected file and change kind to the sentence-first impact result")
    actors = [
        ("Developer", 120), ("Web UI", 360), ("FastAPI", 610), ("Project", 860),
        ("Impact\nAnalyzer", 1110), ("Risk\nAssessor", 1350), ("Report +\nSQLite", 1590),
    ]
    for name, x in actors:
        box(d, x - 95, 150, 190, 64, name, title_size=18, lw=2, radius=10)
        d.line([(x, 214), (x, H - 90)], fill="#94A3B8", width=2)
        # dashed effect
        for yy in range(230, H - 100, 16):
            d.line([(x, yy), (x, yy + 8)], fill=WHITE, width=2)

    def msg(y, x1, x2, text, n, color=NAVY):
        arrow(d, (x1, y), (x2, y), color=color)
        d.ellipse([min(x1, x2) - 0, y - 11, min(x1, x2) - 0 + 24, y + 11], fill=WHITE, outline=color, width=1)
        d.text((min(x1, x2) + 12, y), str(n), font=f(13, bold=True), fill=color, anchor="mm")
        label(d, (x1 + x2) / 2, y - 22, text, 15, GREY, anchor="ma")

    msgs = [
        (260, 120, 360, "choose file + change kind (edit / delete / rename / simulate)", 1),
        (330, 360, 610, "POST /impact  or  POST /simulate", 2),
        (400, 610, 860, "project.impact(file, kind, other)", 3),
        (470, 860, 1110, "reverse BFS over dependency graph (and function graph)", 4),
        (540, 1110, 860, "direct, indirect, depth, paths, suggested tests", 5, CYAN),
        (610, 610, 1350, "risk.assess(metrics, impact, cfg, tests, churn)", 6),
        (680, 1350, 610, "score 0–100, level, contributions, overrides, reasons", 7, CYAN),
        (750, 610, 1590, "report.build() + store.add_event()", 8),
        (820, 610, 360, "JSON: impact + risk + explanation + report", 9, CYAN),
        (890, 360, 120, "render: sentence-first summary, timeline, heatmap, paths", 10, CYAN),
    ]
    for y, x1, x2, t, n, *rest in msgs:
        msg(y, x1, x2, t, n, rest[0] if rest else NAVY)
    # activation bars
    for x, y0, y1 in [(360, 250, 910), (610, 320, 840), (860, 390, 565), (1110, 460, 560),
                      (1350, 600, 700), (1590, 740, 770)]:
        d.rectangle([x - 6, y0, x + 6, y1], fill="#BFDBFE", outline=BLUE, width=1)
    d.rounded_rectangle([60, 960, W - 60, 1035], radius=12, fill=LIGHT2, outline="#CBD5E1", width=1)
    label(d, 80, 975, "Notes: simulation runs the same sequence on a mutated in-memory copy, then restores the original sources.",
          15, GREY)
    label(d, 80, 1000, "Every response includes the analysed snapshot so results stay consistent with the code that was read.",
          15, GREY)
    img.save(OUT / "06-sequence-analyze-change.png")


# --------------------------------------------------------------------------- 7. sequence: live monitoring
def sequence_live():
    W, H = 1700, 900
    img, d = base(W, H, "UML Sequence Diagram — Live Repository Monitoring",
                  "Save a file in VS Code → watcher debounces → project rebuilds → WebSocket notifies the browser")
    actors = [("VS Code /\nfile system", 150), ("watchfiles\nwatcher", 500), ("Project\n(engine)", 850),
              ("Hub +\nWebSocket", 1180), ("Browser UI\nMonitorBadge", 1490)]
    for name, x in actors:
        box(d, x - 110, 145, 220, 64, name, title_size=18, lw=2, radius=10)
        d.line([(x, 209), (x, H - 80)], fill="#94A3B8", width=2)
        for yy in range(225, H - 90, 16):
            d.line([(x, yy), (x, yy + 8)], fill=WHITE, width=2)

    def msg(y, x1, x2, text, n, color=NAVY):
        arrow(d, (x1, y), (x2, y), color=color)
        d.ellipse([min(x1, x2), y - 11, min(x1, x2) + 24, y + 11], fill=WHITE, outline=color, width=1)
        d.text((min(x1, x2) + 12, y), str(n), font=f(13, bold=True), fill=color, anchor="mm")
        label(d, (x1 + x2) / 2, y - 22, text, 15, GREY, anchor="ma")

    rows = [
        (255, 150, 500, "file saved / created / renamed / deleted", 1),
        (325, 500, 500, "filter path: NOISE_DIRS, .gitignore, .blastignore, blast.yml ignore", 2),
        (395, 500, 850, "validated change batch (debounce 250 ms)", 3),
        (465, 500, 1180, "broadcast analysis started (file, version)", 4),
        (535, 1180, 1490, "WS {type: analysis, state: started}", 5, CYAN),
        (605, 850, 850, "Project.rebuild(): re-parse changed file, refresh graph/architecture", 6),
        (675, 850, 1180, "broadcast analysis completed (version, file count)", 7),
        (745, 1180, 1490, "WS {type: analysis, state: completed}", 8, CYAN),
        (800, 1490, 1490, "badge 'updated' + silent refresh", 9),
    ]
    for y, x1, x2, t, n, *rest in rows:
        if x1 == x2:
            d.arc([x1 - 90, y - 30, x1 + 40, y + 16], 0, 180, fill=NAVY, width=2)
            arrow(d, (x1 - 90, y - 7), (x1 - 45, y - 20), color=NAVY)
            d.ellipse([x1 - 12, y - 11, x1 + 12, y + 11], fill=WHITE, outline=NAVY, width=1)
            d.text((x1, y), str(n), font=f(13, bold=True), fill=NAVY, anchor="mm")
            label(d, x1 + 50, y - 22, t, 15, GREY)
        else:
            msg(y, x1, x2, t, n, rest[0] if rest else NAVY)
    for x, y0, y1 in [(500, 245, 410), (850, 385, 620), (1180, 455, 760), (1490, 525, 815)]:
        d.rectangle([x - 6, y0, x + 6, y1], fill="#BFDBFE", outline=BLUE, width=1)
    d.rounded_rectangle([60, 850, W - 60, 890], radius=8, fill=LIGHT2, outline="#CBD5E1", width=1)
    label(d, 80, 862, "Pause freezes analysis while the watcher keeps draining; resume + reanalyze reconciles every missed change.",
          15, GREY)
    img.save(OUT / "07-sequence-live-monitoring.png")


# --------------------------------------------------------------------------- 8. ER
def er_diagram():
    W, H = 1500, 700
    img, d = base(W, H, "Database Design — SQLite History Store",
                  "Two tables in ~/.blast-radius/blast.db keep projects and their event history across restarts")
    # projects table
    d.rounded_rectangle([80, 170, 700, 630], radius=14, fill=WHITE, outline=NAVY, width=2)
    d.rectangle([80, 170, 700, 226], fill=NAVY)
    d.text((390, 180), "projects", font=f(22, bold=True), fill=WHITE, anchor="ma")
    rows = [("id", "TEXT", "PRIMARY KEY"), ("name", "TEXT", "NOT NULL"), ("kind", "TEXT", "github | folder | zip"),
            ("root", "TEXT", "local folder path"), ("source_ref", "TEXT", "GitHub URL / upload reference"),
            ("created", "REAL", "creation time"), ("opened", "REAL", "last opened"), ("live", "INTEGER", "1 if live watching"),
            ("files", "BLOB", "gzip(JSON) uploaded snapshot")]
    for i, (n, t, note) in enumerate(rows):
        y = 240 + i * 42
        if i % 2 == 0:
            d.rectangle([82, y - 6, 698, y + 30], fill=LIGHT2)
        d.text((100, y), n, font=f(16, bold=True, mono=True), fill=NAVY)
        d.text((260, y), t, font=f(15, mono=True), fill=GREY)
        d.text((390, y), note, font=f(14), fill=GREY)
    # events table
    d.rounded_rectangle([820, 170, 1420, 630], radius=14, fill=WHITE, outline=CYAN, width=2)
    d.rectangle([820, 170, 1420, 226], fill=CYAN)
    d.text((1120, 180), "events", font=f(22, bold=True), fill=WHITE, anchor="ma")
    rows2 = [("project_id", "TEXT", "FK → projects.id"), ("seq", "INTEGER", "per-project sequence"),
             ("time", "REAL", "event time"), ("kind", "TEXT", "initial | impact | diff | simulation | live"),
             ("label", "TEXT", "human label"), ("level", "TEXT", "Low / Moderate / High / Critical"),
             ("score", "REAL", "risk score 0–100"), ("affected", "INTEGER", "affected file count"),
             ("verdict", "TEXT", "summary verdict"), ("report", "BLOB", "gzip(JSON) full result")]
    for i, (n, t, note) in enumerate(rows2):
        y = 236 + i * 38
        if i % 2 == 0:
            d.rectangle([822, y - 5, 1418, y + 27], fill=LIGHT2)
        d.text((840, y), n, font=f(16, bold=True, mono=True), fill=NAVY)
        d.text((1000, y), t, font=f(15, mono=True), fill=GREY)
        d.text((1130, y), note, font=f(14), fill=GREY)
    # relation
    poly_arrow(d, [(700, 330), (760, 330), (760, 280), (818, 280)], color=BLUE)
    label(d, 718, 300, "1", 20, BLUE, True)
    label(d, 790, 250, "N", 20, BLUE, True)
    label(d, 760, 350, "one project has many events (max 300 kept)", 15, BLUE)
    label(d, W / 2, 670, "BLOBs are gzip-compressed JSON; the schema is created with CREATE TABLE IF NOT EXISTS on startup.",
          15, GREY, anchor="ma")
    img.save(OUT / "08-er-diagram.png")


# --------------------------------------------------------------------------- 9. UI navigation
def ui_navigation():
    W, H = 1700, 660
    img, d = base(W, H, "User-Interface Information Architecture",
                  "Four primary destinations, with drill-down, reports and settings reachable from the project shell")
    box(d, 60, 180, 320, 120, "Home", "GitHub URL · local folder · ZIP upload\ntry demo · recent projects", fill=LIGHT, title_size=23)
    box(d, 470, 180, 340, 120, "Project shell", "MonitorBadge · Health · Settings\noriginal Sigma graph view", fill=WHITE, title_size=23)
    arrow(d, (382, 240), (468, 240))
    tabs = [(60, "Overview", "plain-language summary · risk hotspots\nrecent activity · guided demo launch", LIGHT),
            (430, "Explore architecture", "Domain → Module → File → Function\nbreadcrumbs · search · inspector", LIGHT),
            (800, "Analyze a change", "file / function impact · what-if simulation\nsentence-first result", LIGHT),
            (1170, "History & reports", "event timeline · saved reports\nPDF export · downloads", LIGHT)]
    for x, t, b, fill in tabs:
        box(d, x, 390, 330, 145, t, b, fill=fill, title_size=22, body_size=15)
        d.line([(x + 165, 390), (x + 165, 340)], fill=BORDER, width=2)
        d.line([(640, 300), (x + 165, 300)], fill=BORDER, width=2)
        d.line([(640, 300), (640, 340)], fill=BORDER, width=2)
    d.rounded_rectangle([1510, 380, 1650, 545], radius=12, fill="#FEF3C7", outline=AMBER, width=2)
    label(d, 1580, 398, "Side", 18, AMBER, True, anchor="ma")
    label(d, 1580, 428, "Health", 16, NAVY, anchor="ma")
    label(d, 1580, 456, "Settings", 16, NAVY, anchor="ma")
    label(d, 1580, 484, "Original", 16, NAVY, anchor="ma")
    label(d, 1580, 510, "graph", 16, NAVY, anchor="ma")
    label(d, W / 2, 600, "Deep links: #/p/{id}?domain=...&module=...&file=...  ·  ?target=file  ·  ?panel=timeline|heatmap|paths|compare",
          15, GREY, anchor="ma")
    img.save(OUT / "09-ui-navigation.png")


if __name__ == "__main__":
    system_architecture()
    analysis_pipeline()
    hierarchy()
    use_cases()
    class_diagram()
    sequence_analysis()
    sequence_live()
    er_diagram()
    ui_navigation()
    for p in sorted(OUT.glob("*.png")):
        print(p.name, p.stat().st_size)
