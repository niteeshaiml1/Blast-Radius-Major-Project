# How Blast Radius works

## The big picture

```mermaid
flowchart TB
    subgraph Browser["Dashboard (React + Sigma.js)"]
      G[Graph with ripple] --- P[Impact, File, History,<br/>Architecture panels]
    end
    subgraph Server["Local server (FastAPI, 127.0.0.1 only)"]
      W[watchfiles<br/>notices saves] --> PR[Project]
      API[REST /api/v2] --> PR
      PR --> DB[(SQLite<br/>projects + history)]
      PR -- WebSocket push --> Browser
    end
    subgraph Engine["Engine (plain Python, no web code)"]
      PA[Parse: ast / tree-sitter] --> L[Link imports and calls]
      L --> GR[Graphs: files and functions<br/>networkx]
      GR --> IM[Impact: reverse search]
      IM --> RS[Risk score + explanation]
    end
    PR --> Engine
    CLI[blast CLI, git hook,<br/>GitHub check] --> Engine
    VS[VS Code extension] --> API
```

## 1. Reading the code (no running it)

- **Python** uses Python's own `ast` module.
- **JavaScript, TypeScript, Java, Go** use **tree-sitter**, the same fast parser editors use. If tree-sitter is not
  installed, a simpler pattern-based reader takes over (less exact, still useful).
- For each file we collect: what it imports, which functions and classes it defines, which functions it calls.
- Results are cached by file contents, so after a save only that one file is read again.

## 2. Linking

Imports are turned into real file paths: relative imports, Python packages, TypeScript `paths` aliases (`@/x`),
`index.ts` files, Java packages, Go module paths. Calls are matched to the function they reach:

- **Confirmed**: we know exactly which function (it was imported, or it is in the same file or class).
- **Possible**: only the method name matches (e.g. `x.save()` where we do not know what `x` is).

## 3. Two maps (graphs)

- **File map**: an arrow `A → B` means "A uses B".
- **Function map**: an arrow `f → g` means "f calls g".

## 4. Impact = walking the arrows backwards

When `B` changes, everything that points at `B` might be affected, then everything pointing at those, and so on
(breadth-first search on the reversed graph). The number of steps is the **depth** of the ripple.
When we know which lines changed, we start from the changed **functions**, which is much more precise than whole files.

## 5. Risk score

Twelve signals, a weighted average and a few safety floors. See [risk-score.md](risk-score.md).

## 6. Live mode

`watchfiles` gets a signal from the operating system when a file is saved. The server works out which lines
changed, reruns only what is needed (usually a few milliseconds), stores the result in history and pushes it
to the dashboard over a WebSocket. The dashboard plays the ripple, one step every 0.75 seconds.

## 7. Safety

- The server only listens on `127.0.0.1` and refuses requests addressed to other host names.
- It never runs, imports or installs the code it reads.
- Zip uploads are checked for path tricks and zip bombs; huge files are skipped.
- Simulations change an in-memory copy only, never your files.
