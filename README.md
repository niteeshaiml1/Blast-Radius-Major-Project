# Blast Radius

**Before you change code, see what it could break.**

Blast Radius reads your project (without running it), draws a map of which files and functions use which, and when
you change something it tells you, in plain words:

- **what could break** (which files, which functions, how far the ripple goes),
- **how risky the change is** (a score from 0 to 100: Low, Moderate, High, Critical),
- **why** (every point of the score is explained),
- **what to do** (which tests to run, who should review).

It is free, open source and runs on your own computer. Your code never leaves it.

![Dashboard: a change to authorization.py ripples through the project](docs/images/live.png)

![Business architecture: domains → modules → files → functions](docs/screenshots/03-domains.png)

**Read the full illustrated guide: [docs/PRODUCT-GUIDE.md](docs/PRODUCT-GUIDE.md)** — every screen, how the
architecture map works, the risk score, the API and the known limits.

## How it works (in one picture)

```mermaid
flowchart LR
    A[Your code<br/>folder, git repo, zip<br/>or GitHub link] --> B[Read every file<br/>Python ast + tree-sitter<br/>no code is run]
    B --> C[Map of links<br/>file A uses file B<br/>function f calls g]
    S[You save a file<br/>or open a branch] --> D
    C --> D[Follow the links<br/>backwards from<br/>what changed]
    D --> E[Risk score 0-100<br/>12 signals, all explained]
    E --> F[Dashboard, VS Code,<br/>git hook or<br/>pull-request comment]
```

Think of dominoes: if `utils.py` falls, every file that leans on it may fall too, and every file leaning on *those*.
Blast Radius finds all the dominoes before you push.

## Start it

You need **Python 3.10 or newer**. Nothing else (the dashboard comes pre-built).

| Your computer | Do this |
| --- | --- |
| Windows | double-click `start.bat` |
| macOS / Linux | run `./start.sh` |
| Any, by hand | `pip install -e .` then `blast serve` |

Your browser opens at http://127.0.0.1:8765. Pick a **sample project** to look around, or open one of your own folders.

## What you can do

| Feature | What it means |
| --- | --- |
| **Live mode** | Edit and save a file in your editor; the map lights up with the ripple a moment later. |
| **What if?** | Click a file or function and ask "what breaks if I change this?" before touching it. |
| **Changes since main** | Everything on your branch compared with `main`, like a pull-request review. |
| **Report card** | After a refactor: did the architecture get better or worse? (bigger or smaller radii, new cycles) |
| **Tests to run** | Which test files reach the changed code, and a warning when none do. |
| **Architecture rules** | "UI code must not use the database" written in `blast.yml`; breaking it is flagged. |
| **Broken references** | Renamed a function others still import? Shown straight away, risk goes to Critical. |
| **History** | Every save and check is kept so you can go back and compare. |
| **Simulate** | Demo button: fake an edit, a new import or a rename to see the result (files on disk are not touched). |
| **Reports** | Download Markdown, JSON or SARIF (for GitHub code scanning). |
| **Explanations** | Built-in plain English (free, offline). Optionally a local AI with Ollama, or any API you choose. |

Languages: **Python, JavaScript, TypeScript (incl. JSX/TSX and path aliases), Java, Go.**

## Other ways to use it

```bash
blast whatif . src/utils.py                 # what breaks if this file changes?
blast whatif . "src/auth.py::login"         # ...or this one function?
blast diff . --base main                    # everything changed on this branch
blast diff . --format sarif -o blast.sarif  # for GitHub code scanning
blast analyze .                             # hotspots, cycles, broken imports
blast init                                  # create blast.yml with every setting explained
blast hook install --fail-on critical       # stop risky pushes (git pre-push hook)
```

Exit codes for scripts: `0` fine, `1` risk at or above `--fail-on`, `2` error.

- **GitHub pull-request check**: copy [`examples/blast-radius-pr-check.yml`](examples/blast-radius-pr-check.yml) into `.github/workflows/`.
  Every pull request gets a comment with the score and explanation.
- **VS Code**: a status-bar badge with the risk of your last save. See [`vscode-extension/`](vscode-extension/README.md).
- **Docker**: `CODE_DIR=/path/to/your/project docker compose up`, then open `/work` in the dashboard.

## Settings

Put a `blast.yml` in your project (`blast init` writes one with comments), or use the âš™ï¸ button in the dashboard.
See [docs/configuration.md](docs/configuration.md). How the score is worked out: [docs/risk-score.md](docs/risk-score.md).

## Honest limits

Blast Radius reads code, it does not run it. It cannot see links made at run time (plugins loaded by name, `eval`,
reflection, dependency injection containers). When it is not sure which function a call goes to, it says
**"possibly affected"** (purple) instead of guessing. You can add links it cannot see with `manual_edges` in `blast.yml`.
The score is a guide to where to look, not a promise that something will or will not break.

## Project layout

```
src/blast_radius/
  engine/        reads code, builds the map, works out impact and risk (no web code here)
    lang/        python.py (ast), generic.py (tree-sitter for JS/TS/Java/Go), link.py (resolves imports)
  server/        FastAPI app, live file watching, WebSocket, SQLite history
  cli.py         the `blast` command
  samples/       five small demo projects
ui/              React + TypeScript dashboard (Sigma.js graph); builds into server/static
vscode-extension/
examples/        GitHub pull-request check and git hook
docs/            how it works, settings, risk score
tests/           pytest
```

## For developers

```bash
pip install -e ".[dev]"
pytest -q                 # engine, languages, server and CLI tests
ruff check src tests
cd ui && npm install && npm run dev     # dashboard with hot reload on :5173 (start `blast serve` too)
npm run build                           # rebuild src/blast_radius/server/static
```

More detail on the design: [docs/how-it-works.md](docs/how-it-works.md).

Everything used is free and open source: Python, FastAPI, networkx, tree-sitter, watchfiles, SQLite, React, Vite,
Sigma.js and graphology.

