# Blast Radius — Full Project Brief

> **Purpose of this document:** hand-off context for an outside assistant/agent ("creative partner") so it can propose
> new features and improvements. It describes what the project *is today*, how it works technically, what already
> exists, what we already discussed, and what is deliberately **not yet built**. Everything below is factual and was
> verified by running the app and reading the source.

---

## 1. One-line summary

**Blast Radius** is a local, offline static-analysis tool that reads a codebase *without running it*, builds a map of
which files/functions depend on which, and — when something changes — shows **what could break, how far the ripple
goes, how risky it is (0–100), why, and what to do about it**.

Tagline: *"Before you change code, see what it could break."*

- Version 1.0.0 · MIT licence · author "Sai" · Python 3.10+
- Currently being used/adopted as a **college major project** (2-semester scope, needs a demoable novelty).
- Runs entirely on the user's machine: `http://127.0.0.1:8765`. Code never leaves the computer.

---

## 2. What problem it solves

Changing `loans.py` in a large codebase can silently break `finance`, `admin`, `reporting`… Developers usually find
out after CI fails or after users complain. Blast Radius answers, *before* the edit is committed:

1. **What** could break (which files, which functions, how deep the ripple goes),
2. **How risky** the change is (score 0–100 → Low / Moderate / High / Critical),
3. **Why** (every point of the score is itemised and explained),
4. **What to do** (which tests to run, which code is untested, who should review).

Analogies used in the docs: dominoes; "blast radius" of a bomb.

---

## 3. Screenshots

### 3.1 Opening screen (project picker)
![Home screen](images/02-home.png)

Sample project loaded — file dependency graph, 18 files, 18 links (bank demo):
![Bank demo graph](images/01-graph.png)

### 3.2 Official screenshots (from the repo README, `docs/images/`)

Live mode: a save ripples through the project, one hop at a time.
![Live ripple](images/04-live-ripple.png)

Diff view — everything changed on the current branch vs `main`.
![Diff view](images/05-diff-view.png)

Dark theme.
![Dark theme](images/06-dark-theme.png)

Settings (`blast.yml`) editor.
![Settings](images/07-settings.png)

Mobile layout.
![Mobile](images/08-mobile.png)

---

## 4. Feature inventory (all working today)

| # | Feature | What it does |
|---|---|---|
| 1 | **File graph** | Node = file, edge `A → B` = "A uses B". Interactive, pan/zoom. |
| 2 | **Function graph** | Node = function, edge `f → g` = "f calls g". |
| 3 | **Impact / "what if"** | Reverse BFS from a file or `file.py::function`; hop-by-hop ripple animation (0.75 s per hop). |
| 4 | **Live mode** | `watchfiles` watches the folder; on save, computes changed lines, recomputes only what is needed, pushes to dashboard over WebSocket. |
| 5 | **Risk score** | 12 signals → weighted average → 0–100 + safety floors. Fully itemised ("Why this score"). |
| 6 | **Diff vs base** | Everything changed on the branch vs `main`/any ref, like a PR review. |
| 7 | **Tests-to-run** | Which test files reach the changed code; warns when **none** do. |
| 8 | **Architecture rules** | `blast.yml` rules like "UI must not use the DB"; violations are flagged with the offending edge. |
| 9 | **Broken references** | Renamed/removed function other files still import → detected, risk forced to Critical. |
| 10 | **History** | Every save/check stored in SQLite (`~/.blast-radius`), comparable over time. |
| 11 | **Report card** | After a refactor: did the architecture improve (smaller radii, fewer cycles)? |
| 12 | **Simulate** | In-memory fake edits (edit / add import / remove import / break reference) — files on disk untouched. Demo-friendly. |
| 13 | **Reports** | Download Markdown, JSON, or SARIF (GitHub code scanning). |
| 14 | **Explanations** | Built-in offline plain-English generator; optionally Ollama (local) or OpenAI/Anthropic-compatible. Only *facts* are sent, never source code. |
| 15 | **Multiple entry points** | Web dashboard, CLI (`blast`), VS Code extension (status-bar badge), git pre-push hook, GitHub Action, Docker. |
| 16 | **5 sample projects** | `bank_demo` (Python), `library_java`, `notes_go`, `sample_python_project`, `shop_ts`. |
| 17 | **Self-hosting** | It analyses its own repository successfully. |

CLI surface:

```
blast serve                    # dashboard on 127.0.0.1:8765
blast whatif . path/file.py    # what breaks if this changes?
blast whatif . "path/file.py::func"
blast diff . --base main       # impact of a branch, --format sarif -o out.sarif
blast analyze .                # hotspots, cycles, broken imports
blast init                     # write blast.yml with every setting explained
blast hook install --fail-on critical   # git pre-push gate
```
Exit codes: `0` fine, `1` risk ≥ `--fail-on`, `2` error.

---

## 5. How it works (technical, verified against source)

```
[project folder | git repo | zip | GitHub URL]
        │
        ▼
  engine/sources.py   → read files, obey .gitignore/.blastignore, size limits
        │
        ▼
  engine/lang/python.py (ast)      engine/lang/generic.py (tree-sitter: JS/TS/JSX/TSX/Java/Go)
        │                          engine/lang/link.py  (resolve imports → real paths)
        ▼
  engine/graph.py     → two networkx graphs: file graph + call graph
        │
        ├─────────────► engine/analysis.py (hotspots, cycles, orphans)
        │
        ▼
  engine/impact.py    → reverse BFS = ripple, with depth, confirmed vs "possibly affected"
        │
        ▼
  engine/risk.py      → 12 signals → score + level + reasons (safety floors)
        │
        ▼
  engine/explain.py   → plain-language text (offline, optional AI)
  engine/report.py    → Markdown / JSON / SARIF
        │
        ▼
  server/app.py (FastAPI, REST /api/v2) ──WebSocket──► ui (React 19 + Sigma.js)
  server/store.py (SQLite history)        server/simulate.py
```

**Key facts**

- **Nothing is executed.** Python files are parsed with `ast`; other languages with tree-sitter. No imports of the
  analysed code, no installation, no running.
- **Confirmed vs possible links.** `A → B` is *confirmed* when the import is resolvable; calls on unknown receivers
  (`x.save()`) produce *possible* links (shown purple), counted at half weight so common method names don't inflate
  the score.
- **Impact = reverse traversal.** When `B` changes, everything pointing at `B` may be affected, then everything
  pointing at those, … (BFS on the reversed graph). Depth = number of hops.
- **Precision when lines are known.** If changed lines are known (live mode / diff), the walk starts from the changed
  *functions*, not the whole file.
- **Caching.** Parse results are cached by file content → a save re-reads one file (milliseconds).
- **Safety.** Server binds 127.0.0.1 only, rejects other Host headers, never runs analysed code, zip uploads are
  sanitised (path traversal, zip bombs), simulations are in-memory only.

### Risk score in detail

Twelve signals, each normalised 0–1, then a weighted average (`score = 100 × Σ(w·s) / Σw`, default Σw = 23):

| Signal | Meaning | Weight |
|---|---|---|
| `direct_ratio` | share of files using the changed code directly | 2.0 |
| `transitive_ratio` | share of files reached by the whole ripple | 3.0 |
| `fan_in` | how many files import the changed file | 2.0 |
| `fan_out` | how many files the changed file imports | 0.5 |
| `depth` | longest affected chain vs deepest chain in project | 1.0 |
| `centrality` | how connected the changed file is | 1.0 |
| `cycle` | changed file sits in a circular dependency | 1.5 |
| `symbol_ratio` | share of functions affected | 3.0 |
| `criticality` | critical code (auth/payment/…) changed (1) or affected (0.6) | 3.0 |
| `broken_refs` | change leaves a dangling import / syntax error | 4.0 |
| `untested` | no test reaches the changed code | 1.5 |
| `churn` | file edited & bug-fixed often in last 90 days (git) | 1.0 |

Share-based signals pass through **sqrt** (the first few affected files matter most). Safety floors can only raise the
level: broken refs → Critical; critical code changed & ≥25% project depends on it → Critical; etc.

Levels: `0–19 Low`, `20–39 Moderate`, `40–59 High`, `60–100 Critical` (configurable).

### Configuration (`blast.yml`)

`ignore`, `critical_patterns`, `thresholds`, `weights` (0 disables a signal), `test_patterns`,
`rules` (`{name, from, to}` architecture constraints), `manual_edges` (`{from, to, reason}` for dynamic links static
analysis can't see), `fail_on`, `ai` (`none|ollama|openai|anthropic`, `model`, `base_url`, `api_key_env`), `limits`.
Env: `BLAST_PORT`, `BLAST_DATA_DIR`, `BLAST_HOST`.

---

## 6. Codebase map (measured)

```
src/blast_radius/                 (56 Python files, ~3,900 lines)
  cli.py                          argparse CLI: serve/analyze/whatif/diff/init/hook
  engine/
    sources.py                    loading folders/zips/github, ignore rules
    project.py                    Project: caches parse, owns graphs, orchestrates
    graph.py                      FileGraph + call graph, helpers
    impact.py                     reverse BFS ripple, confirmed/possible
    risk.py                       12 signals, floors, levels
    delta.py                      line-level & symbol-level change detection
    analysis.py                   hotspots, cycles, orphans
    rules.py                      architecture rules
    tiers.py                      project "tiers"/grouping of files
    tests_map.py                  which tests reach changed code
    explain.py                    plain-English explanation (offline + AI hook)
    report.py                     Markdown / JSON / SARIF
    config.py                     blast.yml load/save/defaults
    ai.py                         ollama/openai/anthropic clients
    lang/python.py                ast-based parser
    lang/generic.py               tree-sitter parser for JS/TS/Java/Go (+regex fallback)
    lang/link.py                  import resolution (relative, packages, TS paths, Java, Go)
  server/app.py                   FastAPI, REST /api/v2, WebSocket, 26 routes
  server/store.py                 SQLite projects + history
  server/simulate.py              in-memory simulations
  server/static/                  pre-built dashboard (built from ui/)
  samples/                        5 demo projects

ui/src/                           (19 TS/TSX files, ~1,600 lines)
  App.tsx, Home.tsx, ProjectView.tsx, GraphView.tsx (Sigma.js), FileTree.tsx,
  panels/{Impact,File,History,Architecture,Tier}Panel.tsx, Settings.tsx,
  FindAndBlast.tsx, InspectionDrawer.tsx, api.ts, types.ts, ui.tsx

tests/                            (8 files, ~490 lines: cli, languages, project, python, risk, server, tiers)
vscode-extension/                 status-bar badge extension (TypeScript)
examples/                         PR-check GitHub workflow, pre-push hook
docs/                             how-it-works.md, configuration.md, risk-score.md
```

**Measured on itself:** 105 files → 144 file-links. **Bank demo sample:** 18 files → 18 links.
Environment used: Python 3.14.3, Windows 11, venv at `Downloads\Blast-Radius-main\venv`.

---

## 7. The problem we are trying to solve next (the *actual* motivation for this brief)

The tool outputs are **too complicated to look at**. Concretely:

- On a real project (105 files) the graph becomes a **hairball**: unreadable without tracing dozens of edges.
- **Library/framework imports have the same visual weight as business code** (FastAPI, React, stdlib, etc. pollute
  the picture). The user wants to see *their* system, not its dependencies.
- There is **no business-level vocabulary**. The user's mental model is domain-based, e.g. for a bank system:
  **Admin, Loans, Finance, Departments, Customers** — not `services/transfers.py`.
- The landing experience is a graph. There is no sentence-level summary ("changing X affects Loans and Finance") that
  a non-expert / examiner can understand in 5 seconds.
- For a college major project, the **novelty must be defensible** and the demo must be explainable to a panel.

---

## 8. Ideas already discussed (please extend, don't just repeat)

1. Classify **external/library** imports and collapse them into one grey cloud (hidden by default).
2. Default filters: hide tests, config, `__init__`, generated files.
3. **Progressive zoom: Domain → Module → File → Function** (aggregated boxes, edge weight = number of imports).
4. **Community/cluster detection** with auto-naming when no folders exist.
5. `blast.yml` **`domains:`** section mapping globs → business names (`loans`, `finance`, `admin`).
6. A **capability view** (Deposit, Withdraw, Approve Loan) derived from function names + domain config.
7. **Sentence-first output**: plain-English summary at the top, graph only as drill-down.
8. **Ripple as a table** (Hop 1 / 2 / 3 with columns) instead of a diagram.
9. Move **cycles and broken refs into separate lists** (they create most of the unreadable edges).
10. **Risk heatmap / treemap** by module.
11. **Diff-scoped graph** by default (subgraph reachable from changed files).
12. **Hover-path explanation** ("shown because admin.py imports loan_service …").
13. **One-page PDF export** with domain boxes + risk table (for the thesis/report figures).
14. **Guided demo mode** scripted on the bank sample for the viva.

**Our current shortlist to build first:** #1 + #3 + #7 (external-noise removal, zoom levels, sentence-first result).

---

## 9. Constraints for any new idea

- **Static only** — the tool must never execute, import, or install the analysed code.
- **Offline-first & free** — no paid services or API keys required for the core experience (Ollama optional).
- **Python ≥ 3.10**; avoid heavy new dependencies (current deps: fastapi, uvicorn, networkx, watchfiles, pyyaml,
  python-multipart, tree-sitter-language-pack).
- Must reuse the existing engine outputs (file graph, call graph, impact set, risk reasons) — not a rewrite.
- Must work on **Python + JS/TS + Java + Go** projects, at least gracefully.
- **Demoable and explainable** in a college viva; should produce figures/tables usable in a written report.
- Scope must fit roughly one semester of part-time work.

---

## 10. What we want from the creative partner

1. Evaluate the 14 ideas above: which give the biggest "understandability per unit of work"?
2. Propose **new** ideas, especially ones that turn a dependency hairball into something a *non-programmer* can read
   (e.g. a bank manager seeing "approving a loan touches Finance and Audit").
3. Suggest a **defensible novelty statement** for a major project (what makes this more than "another dependency
   graph viewer"?).
4. Suggest how to **validate** the improvement (e.g. time-to-answer a question, error rate, SUS score, comparison with
   an ungrouped graph) — something measurable that can go in a report.
5. Flag risks: what could make this look like a toy, or break on large projects.

---

## 11. Status snapshot (what we are doing right now)

- Project **runs** locally: `blast serve` → `http://127.0.0.1:8765`, using the pre-installed venv
  (`.\venv\Scripts\blast.exe serve` from `Downloads\Blast-Radius-main`).
- The repo is a **nested folder**: `Downloads\Blast-Radius-main\Blast-Radius-main` is the real repository.
- Two projects are currently open in the dashboard: the **bank demo** (18 files) and **Blast Radius itself**
  (105 files, 144 links) — the latter demonstrates the hairball problem.
- **Nothing has been implemented yet** from the ideas list. This brief is the input to the design discussion.
- Next decision: which ideas to build, then implement them in `engine/graph.py` (aggregation/labelling),
  `engine/config.py` (domains), `engine/explain.py` (narrative), `ui/src/GraphView.tsx` + `ui/src/panels/` (views).
