# Blast Radius for VS Code

A small badge in the status bar tells you how risky your last save was, for example `⚠ High 47 · 12 files`.
Right-click inside a function and pick **What breaks if I change this function?** to see the list of files and tests.

It only talks to the Blast Radius app on your own computer, so start that first:

```bash
blast serve --no-browser      # in a terminal, from anywhere
```

## Try it without publishing

```bash
cd vscode-extension
npm install
npm run compile
```

Then open this folder in VS Code and press **F5**. A new VS Code window opens with the extension loaded.

To make an installable file: `npm run package`, then in VS Code run **Extensions: Install from VSIX…**.

## Settings

| Setting | Default | Meaning |
| --- | --- | --- |
| `blastRadius.serverUrl` | `http://127.0.0.1:8765` | Where `blast serve` is running |
