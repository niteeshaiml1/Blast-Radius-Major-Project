# Blast Radius — Automated Code Architecture & Blast-Radius Visualizer

> **Before you change code, see what it could break.**
>
> Blast Radius reads a codebase *without running it*, maps how files and functions depend on one
> another, and tells you — in plain language — what a change could break, how risky it is, why, and
> what to test.

A B.Tech major project. Local-first, offline, free, static-analysis only.

---

## Table of contents

1. [What the product does](#1-what-the-product-does)
2. [Quick start](#2-quick-start)
3. [The interface, screen by screen](#3-the-interface-screen-by-screen)
   - [3.1 Projects home](#31-projects-home)
   - [3.2 Project overview](#32-project-overview)
   - [3.3 Business architecture — level 1: domains](#33-business-architecture--level-1-domains)
   - [3.4 Level 2: modules](#34-level-2-modules)
   - [3.5 Level 3: files](#35-level-3-files)
   - [3.6 Level 4: functions](#36-level-4-functions)
   - [3.7 Change impact — the signature screen](#37-change-impact--the-signature-screen)
   - [3.8 Impact heatmap](#38-impact-heatmap)
   - [3.9 Dependency paths](#39-dependency-paths)
   - [3.10 Before / after comparison](#310-before--after-comparison)
   - [3.11 Change history](#311-change-history)
   - [3.12 Impact report](#312-impact-report)
   - [3.13 Architecture health](#313-architecture-health)
4. [How it works internally](#4-how-it-works-internally)
5. [The risk score](#5-the-risk-score)
6. [Configuration (`blast.yml`)](#6-configuration-blastyml)
7. [Architecture of the codebase](#7-architecture-of-the-codebase)
8. [API reference](#8-api-reference)
9. [Testing and verification](#9-testing-and-verification)
10. [Known limits](#10-known-limits)

---

## 1. What the product does

Most tools show you a dependency graph. A dependency graph of a real project is a hairball: hundreds of
files, framework imports with the same visual weight as your own business code, and no vocabulary that a
project manager or an examiner can follow.

Blast Radius answers four questions, in this order:

| Question | Where the answer lives |
|---|---|
| What does this system look like, in business terms? | **Business architecture** (domain → module → file → function) |
| What happens if I change this? | **Change impact** — a sentence first, then the evidence |
| Why is that component affected? | Real dependency paths, shown node by node |
| What must I do before merging? | Tests to run, risk score with every point explained |

Everything you see is derived from a real parse of real source files. Nothing is mocked.

---

## 2. Quick start

```powershell
# from the folder that contains the repo
.\venv\Scripts\blast.exe serve
```

Then open **http://127.0.0.1:8765**.

Other ways in:

| How | Command |
|---|---|
| One-click Windows | double-click `start.bat` (creates its own `.venv`) |
| Any OS, by hand | `pip install -e .` then `blast serve` |
| Command line only | `blast whatif . src/auth.py` · `blast diff . --base main` · `blast analyze .` |
| Docker | `CODE_DIR=/path/to/project docker compose up` |

Requirements: **Python 3.10+**. The dashboard ships pre-built; Node is only needed to change the UI.

---

## 3. The interface, screen by screen

### 3.1 Projects home

![Projects home](screenshots/01-home.png)

Where every analysis starts. You can open a **local folder**, a **GitHub URL**, a **ZIP**, or one of the
five bundled samples (bank, shop, library, notes, orders). Previously opened projects stay listed.

---

### 3.2 Project overview

![Project overview](screenshots/02-overview.png)

The landing screen after loading a project — deliberately **not** a graph.

- **KPI row** — files analysed, business areas, dependency links (resolved vs name-guessed), architecture issues.
- **"What this project looks like"** — a summary paragraph generated from counted facts, e.g.
  *"bank_demo is organised into 8 business areas: Customer Accounts, Shared, Administration … The largest is
  Customer Accounts (5 files) … Changes inside Shared would ripple widest: 4 files in other areas reference it."*
- **Domain cards** — click any card to jump straight into that area of the architecture map.
- **Business capabilities** — capabilities inferred from verb-like function names (`apply_loan`,
  `calculate_interest`), each with its file, function and caller count.
- **Project health** — cycles, broken references, uncovered widely-used files, external packages hidden.
- **Guided demo** — a 7-step walkthrough for the viva that uses the real sample and the real engine.

---

### 3.3 Business architecture — level 1: domains

![Level 1 — business domains](screenshots/03-domains.png)

The architecture map. Nodes are **business areas**, not files.

- **Large, data-carrying nodes.** Every domain node shows four live counters — modules, files, incoming
  dependencies, outgoing dependencies — so the map is readable without opening anything.
- **A balanced grid fills the canvas.** For small graphs (up to 12 nodes) the layout is a balanced 2–4
  column grid with evenly spaced cells, so nodes are big and never bunch into one strip.
- Arrow **A → B** means "at least one file in A imports a file in B". Thickness scales with the number of
  aggregated imports, a pill prints the count, and dashed arrows are name-matched ("possible") links.
- Hover a node to dim everything unrelated and highlight its direct neighbours.
- The **inspector** on the right shows a stat strip (modules / files / in / out), incoming and outgoing
  counts, the specific neighbours and any impact state. With nothing selected it shows level statistics
  (nodes, dependencies, confirmed vs possible, most-depended-on component) instead of an empty panel.
- **Search** jumps to any domain, module, file or function and lands you at the right level.
- **Legend** toggles possible links and reveals the hidden external packages (kept out of the map on purpose).

### 3.4 Level 2: modules

![Level 2 — modules](screenshots/04-modules.png)

Click a domain to see its modules only. Cross-domain context appears as dashed **context nodes** rather
than expanding unrelated areas — the view stays readable while you keep the connection you came for.
The header carries a **level chip** (Level 2 · Modules) so you always know where you are.

Breadcrumbs at the top always take you back up a level.

### 3.5 Level 3: files

![Level 3 — files](screenshots/05-files.png)

Click a module to see its files and their real file-to-file dependencies. Files outside the module appear
as context so no dependency is silently dropped.

### 3.6 Level 4: functions

![Level 4 — functions](screenshots/06-functions.png)

Click a file to see its functions and the **actual call edges the parser found**. Cross-file callers are
shown as context nodes. Relations the engine cannot resolve are not drawn — they are never invented.

---

### 3.7 Change impact — the signature screen

![Change impact](screenshots/07-impact-sentence.png)

Pick a file or a function (or run a simulation) and the **first thing you get is a sentence**:

> *Changing **loans.py** may affect **Administration (1 file), Tests (1 file)** because these components
> depend on its functionality.*

Under it, in order:

| Section | What it shows |
|---|---|
| **Impact summary** | the generated sentence plus files affected, business areas, depth and analysis time |
| **Risk assessment** | a 168 px gauge, the classification, and horizontal bars showing the points each signal contributed |
| **Blast radius** | four large counters: direct, indirect, business areas, maximum depth |
| **Ripple flow** | Changed → Direct → Indirect → Extended as columns, with play, step, show-all, reset and a speed slider |
| **Evidence** | why each component is affected, the real chain (`handle_loan ← apply_loan`), recommended actions and tests |

**Simulation** lives right here: choose a file, choose an operation — modify, break a reference, remove an
import, add an import, delete — and run it. Simulations happen on an in-memory copy; the project is
restored immediately afterwards, so **your files are never touched**.

---

### 3.8 Impact heatmap

![Impact heatmap](screenshots/08-impact-heatmap.png)

Business areas as tiles, sized by file count and coloured by impact: grey = untouched, amber = indirect,
red = direct, cyan = the component that changed. Click a tile to list the affected files and their hop
numbers, and analyse any of them in one click.

### 3.9 Dependency paths

![Dependency paths](screenshots/09-impact-paths.png)

Select any affected file and see the exact chain the engine used, node by node:

```
loans.py  ←  handle_loan  ←  api.py
```

Read right-to-left. This is the difference between "trust me" and "here is the evidence".

### 3.10 Before / after comparison

![Before and after](screenshots/10-impact-before-after.png)

Side-by-side domain cards: **BEFORE** the change and **AFTER** with predicted impact colouring. Explicitly
labelled as a dependency-based prediction, not proof of runtime failure.

### 3.11 Change history

![Change history](screenshots/11-history.png)

Every save, simulation and comparison stored in SQLite with its risk level, score and number of affected
files. Open any entry to see the report as it was.

### 3.12 Impact report

![Impact report](screenshots/12-report.png)

A single document: changed components, affected components with domain and hop, business capabilities
affected, tests recommended, broken references left behind, and the risk score with the explanation.

Exports: **Markdown**, **JSON**, **SARIF** (GitHub code scanning) and **Save as PDF** via the browser's
print-to-PDF using a dedicated print stylesheet.

### 3.13 Architecture health

![Architecture health](screenshots/13-health.png)

Technical findings kept separate from the change-impact story, so they never clutter it: circular
dependencies, broken references, highest blast-radius files, files with no covering test, orphans, and
violations of the layering rules declared in `blast.yml`.

---

## 4. How it works internally

```
[project folder | git repo | zip | GitHub URL]
        │
        ▼
  sources.py     read files, obey .gitignore / .blastignore, enforce size limits
        │
        ▼
  lang/python.py (Python ast)      lang/generic.py (tree-sitter: JS, TS, JSX, TSX, Java, Go)
  lang/link.py   resolve imports → real paths (relative, packages, TS path aliases, Java packages, Go modules)
        │
        ▼
  analysis.py    files, symbols, edges, broken references
        │
        ├─► graph.py     two NetworkX graphs: file graph and call graph (+ metrics, cycles, blast size)
        │
        ├─► impact.py    reverse BFS = the ripple; "confirmed" vs "possible" kept apart
        │
        ├─► risk.py      12 weighted signals + safety floors → 0–100 + level
        │
        ├─► discuss      explain.py (offline plain English), report.py (MD / JSON / SARIF)
        │
        └─► architecture.py  business domains, modules, aggregated edges, capabilities, health
        │
        ▼
  server/app.py (FastAPI, /api/v2, WebSocket) ──► dashboard (React 19 + Sigma.js)
```

**Nothing is executed.** Python files are parsed with `ast`, other languages with tree-sitter. The tool
never imports, installs or runs the code it analyses.

**Reverse BFS.** When `B` changes, everything pointing at `B` may be affected, then everything pointing at
those, and so on. The number of steps is the *depth* of the ripple.

**Confirmed vs possible.** `A → B` is confirmed when the import resolves exactly. A call like `x.save()`
where the receiver type is unknown produces a *possible* link: shown purple/dashed, counted at half weight,
never allowed to inflate the score.

**The architecture layer is presentation only.** `engine/architecture.py` reads the file graph and the
metrics, then aggregates. It does not change a single edge, and it never feeds the impact or risk engine.
That is why grouping by business domain cannot make the numbers wrong.

---

## 5. The risk score

Twelve signals, each normalised to 0–1, combined as a weighted average
(`score = 100 × Σ(w·s) / Σw`, default Σw = 23):

| Signal | Plain meaning | Weight |
|---|---|---|
| `direct_ratio` | share of files that use the changed code directly | 2.0 |
| `transitive_ratio` | share of files reached by the whole ripple | 3.0 |
| `fan_in` | how many files import the changed file | 2.0 |
| `fan_out` | how many files the changed file imports | 0.5 |
| `depth` | longest affected chain vs the project's deepest chain | 1.0 |
| `centrality` | how connected the changed file is | 1.0 |
| `cycle` | the file sits in a circular dependency | 1.5 |
| `symbol_ratio` | share of functions affected | 3.0 |
| `criticality` | critical code (auth/payment/…) changed or affected | 3.0 |
| `broken_refs` | the change leaves a dangling import or syntax error | 4.0 |
| `untested` | no test reaches the changed code | 1.5 |
| `churn` | file edited and bug-fixed often in the last 90 days | 1.0 |

Share-based signals pass through a **square root** — the first few affected files matter most. Safety
floors can only *raise* the level (a broken reference ⇒ Critical, regardless of the average).

| Score | Level |
|---|---|
| 0–19 | Low |
| 20–39 | Moderate |
| 40–59 | High |
| 60–100 | Critical |

The score is a guide to where to look, not a probability of runtime failure. Every point is itemised in
the UI so you can check it.

---

## 6. Configuration (`blast.yml`)

Put it at the project root. Every key is optional; `blast init` writes a commented copy.

```yaml
# Business areas shown in the dashboard (presentation only, never affects the score)
domains:
  Customer Accounts: ["bank/models/**", "bank/services/balance.py"]
  Loans:             ["bank/services/loans.py"]
  Administration:    ["bank/admin.py", "bank/api.py"]

critical_patterns: [auth, payment, checkout]
thresholds: {moderate: 25, high: 45, critical: 65}
ignore: ["generated/**"]

rules:
  - name: UI must not use the database directly
    from: "src/ui/**"
    to: "src/db/**"

manual_edges:
  - {from: "app/plugins/loader.py", to: "app/plugins/stripe.py", reason: "loaded by name at run time"}

ai:
  provider: ollama          # none | ollama | openai | anthropic
  model: llama3.2
  base_url: http://localhost:11434
```

Without a `domains:` block, domains are inferred from the folder structure (package boundaries, common
root, generic folder names like `src`/`lib`/`main` skipped).

---

## 7. Architecture of the codebase

```
src/blast_radius/
  engine/
    architecture.py   business domains, modules, aggregated edges, capabilities, health   ← presentation
    analysis.py       parse everything, produce files/symbols/edges
    graph.py          NetworkX file graph + call graph, metrics, cycles
    impact.py         reverse BFS, confirmed/possible, per-function impact
    risk.py           12 signals, safety floors, levels
    delta.py          change detection, line and symbol level
    analysis.py       hotspots, cycles, orphans
    rules.py          architecture rules
    tiers.py          structural tiers inferred from dependency depth
    tests_map.py      which tests reach the changed code
    explain.py        plain-English explanation (offline)
    report.py         Markdown / JSON / SARIF
    config.py         blast.yml load, save, defaults
    ai.py             ollama / openai / anthropic clients
    lang/             python.py (ast), generic.py (tree-sitter), link.py (import resolution)
  server/             FastAPI app, live watching, WebSocket, SQLite store, simulations
  cli.py              blast serve | whatif | diff | analyze | init | hook
  samples/            five demo projects (bank, shop, library, notes, orders)

ui/src/
  business/           the product interface
    BusinessApp.tsx   shell + navigation
    Overview.tsx      project overview
    Architecture.tsx  architecture explorer container
    architecture/     canvas, layout, aggregation, chrome, CSS
    Impact.tsx        change impact + simulator
    ImpactPanels.tsx  ripple timeline, heatmap, path viewer, before/after
    History.tsx · Reports.tsx · Health.tsx · GuidedDemo.tsx
  ProjectView.tsx     the original Sigma.js graph view (#/g/{id})
  panels/             impact, file, history, architecture, tiers panels

tests/                72 pytest tests (engine, languages, server, CLI, risk, tiers)
vscode-extension/     status-bar badge extension
examples/             GitHub PR-check workflow, git pre-push hook
docs/                 this document, how-it-works, configuration, risk-score
```

---

## 8. API reference

All under `/api/v2`. The server binds to `127.0.0.1` and validates the `Host` header.

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | version, tree-sitter availability |
| GET | `/samples` | bundled sample projects |
| GET/POST/DELETE | `/projects` | list / open (folder, sample, GitHub, files) / remove |
| POST | `/projects/upload` | open a ZIP |
| GET | `/projects/{pid}/graph` | raw file graph, metrics, cycles, tiers |
| GET | `/projects/{pid}/architecture` | **business domains, modules, aggregated edges, capabilities, health** |
| GET | `/projects/{pid}/function-graph?file=` | **functions of one file + their call edges** |
| GET | `/projects/{pid}/functions?path=` | functions of a file |
| GET | `/projects/{pid}/callgraph` | direct callers/callees of a file or symbol |
| GET | `/projects/{pid}/source?path=` | file contents |
| POST | `/projects/{pid}/impact` | what-if analysis for files and/or symbols |
| POST | `/projects/{pid}/diff` | impact of everything changed since a git ref |
| POST | `/projects/{pid}/simulate` | in-memory simulation (`kind`, `file`, `other`) |
| POST | `/projects/{pid}/live` | start/stop file watching |
| GET | `/projects/{pid}/events` | history |
| GET | `/projects/{pid}/report` | Markdown / JSON / SARIF export |
| GET/PUT | `/projects/{pid}/config` | blast.yml |

CLI: `blast serve | whatif | diff | analyze | init | hook`. Exit codes: `0` fine, `1` risk at or above
`--fail-on`, `2` error.

---

## 9. Testing and verification

```powershell
.\venv\Scripts\python.exe -m pytest -q          # 72 passed
cd ui; npx tsc --noEmit                         # clean
cd ui; npm run build                            # clean
```

Verified by hand on:

| Scenario | Result |
|---|---|
| Bank sample (18 files, 8 areas) | all four architecture levels render from real edges |
| This repository (105 files, 4 areas) | domain and module levels render in ~2 s |
| Circular dependencies | layout falls back to rank 0, never collapses |
| Many external imports | 55 packages detected, hidden by default, listed on toggle |
| Missing `domains:` config | grouping inferred from folders, no error |
| Simulation | breaks/re-adds edges in memory, project restored afterwards (verified links unchanged) |
| Old Sigma route `#/g/{id}` | still working |

---

## 10. Known limits

- **Static analysis only.** Dynamic calls (reflection, `getattr`, plugin registries, `eval`) cannot be seen.
  Those appear as "possibly affected", never as fact.
- **External libraries are listed, not drawn.** The engine resolves imports *into* the project, not
  package→file edges, so drawing library nodes would mean inventing edges. They are shown as a side list.
- **The architecture grouping is heuristic** unless `domains:` is configured. It is presentational, so a
  wrong grouping never changes a number — but it can change how the map reads.
- **PDF export uses the browser's print dialog**, not a server-side generator.
- **Function-level view** shows intra-file calls plus a capped set of cross-file context nodes.
- The score is a prioritisation aid, not a guarantee that something will or will not break.

---

*Blast Radius · MIT licence · runs entirely on your machine · your code never leaves it.*
