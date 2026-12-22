"""Command line: `blast serve`, `blast analyze`, `blast whatif`, `blast diff`, `blast init`, `blast hook`.

Exit codes for CI: 0 = fine, 1 = risk at or above --fail-on, 2 = usage or input error.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from . import __version__


def _project(path):
    from .engine.project import Project
    return Project.from_folder(path)


def _emit(text: str, out: str | None):
    if out:
        with open(out, "w", encoding="utf-8") as fh:
            fh.write(text)
        print(f"Wrote {out}", file=sys.stderr)
    else:
        sys.stdout.write(text + ("\n" if not text.endswith("\n") else ""))


def _gate(level: str, fail_on: str) -> int:
    from .engine.risk import level_rank
    if not fail_on or fail_on.lower() == "none":
        return 0
    return 1 if level_rank(level) >= level_rank(fail_on) else 0


def cmd_serve(a):
    import uvicorn
    if a.data_dir:
        os.environ["BLAST_DATA_DIR"] = a.data_dir
    url = f"http://127.0.0.1:{a.port}"
    print(f"\n  Blast Radius {__version__} is running at {url}\n  Press Ctrl+C to stop.\n", file=sys.stderr)
    if not a.no_browser:
        import threading
        import webbrowser
        threading.Timer(1.2, lambda: webbrowser.open(url + (f"/?open={a.path}" if a.path else ""))).start()
    if a.host not in ("127.0.0.1", "localhost", "::1"):
        os.environ["BLAST_ALLOW_REMOTE"] = "1"
        print("  Listening beyond this computer: anyone who can reach this port can read the projects you open.\n", file=sys.stderr)
    uvicorn.run("blast_radius.server.app:app", host=a.host, port=a.port, log_level="warning")
    return 0


def cmd_analyze(a):
    from .engine.graph import hotspots
    p = _project(a.path)
    g = p.graph_payload()
    if a.format == "json":
        _emit(json.dumps(g, indent=2, default=str), a.output)
        return 0
    st = g["stats"]
    lines = [f"# Blast Radius: {p.name}", "",
             f"{st['files']} files, {st['edges']} dependency links, {st['cycles']} circular groups, "
             f"languages: {', '.join(f'{k} ({v})' for k, v in g['languages'].items())}. Analyzed in {g['analysis_ms']} ms.", "",
             "## Files with the largest blast radius", "", "| File | Files affected if it changes | Used by (fan-in) |", "|---|---|---|"]
    for h in hotspots(p.metrics, 15):
        lines.append(f"| `{h['file']}` | {h['blast_size']} | {h['fan_in']} |")
    if g["cycles"]:
        lines += ["", "## Circular dependencies", ""] + [f"- {' ↔ '.join(c)}" for c in g["cycles"][:20]]
    if g["broken_references"]:
        lines += ["", "## Broken references", ""] + [f"- `{b['file']}` line {b['line']}: {b['detail']}" for b in g["broken_references"][:30]]
    if g["rule_violations"]:
        lines += ["", "## Architecture rules broken", ""] + [f"- {v['rule']}: `{v['source']}` → `{v['target']}`" for v in g["rule_violations"][:30]]
    if g["errors"]:
        lines += ["", "## Files that could not be parsed", ""] + [f"- `{e['file']}`: {e['error']}" for e in g["errors"][:30]]
    _emit("\n".join(lines), a.output)
    return 0


def cmd_whatif(a):
    from .engine.report import render
    p = _project(a.path)
    files = [f.replace("\\", "/") for f in a.targets if "::" not in f]
    symbols = [f.replace("\\", "/") for f in a.targets if "::" in f]
    unknown = [f for f in files if f not in p.fg] + [s for s in symbols if s not in p.sg]
    if unknown:
        print("Not found in the project: " + ", ".join(unknown), file=sys.stderr)
        return 2
    r = p.what_if(files=files, symbols=symbols, max_depth=a.max_depth, use_ai=not a.no_ai)
    _emit(render(r, a.format), a.output)
    return _gate(r["risk"]["level"], a.fail_on)


def cmd_diff(a):
    from .engine.report import render
    p = _project(a.path)
    r = p.diff(a.base, use_ai=not a.no_ai)
    _emit(render(r, a.format), a.output)
    fail_on = a.fail_on if a.fail_on is not None else p.cfg.get("fail_on", "critical")
    code = _gate(r["risk"]["level"], fail_on)
    if code:
        print(f"Blast Radius: {r['risk']['level']} risk is at or above the --fail-on level ({fail_on}).", file=sys.stderr)
    return code


def cmd_init(a):
    from .engine import config
    path = os.path.join(a.path, config.CONFIG_FILE)
    if os.path.exists(path) and not a.force:
        print(f"{path} already exists (use --force to overwrite).", file=sys.stderr)
        return 2
    example = os.path.join(os.path.dirname(__file__), "blast.example.yml")
    with open(example, encoding="utf-8") as src, open(path, "w", encoding="utf-8") as dst:
        dst.write(src.read())
    print(f"Created {path}")
    return 0


HOOK = """#!/bin/sh
# Installed by `blast hook install`: warns before pushing a risky change.
blast diff . --format md --fail-on {level} --no-ai > /dev/null 2>&1
status=$?
if [ $status -eq 1 ]; then
  echo "Blast Radius: this push is {level} risk or above. Run 'blast diff .' to see why, or push with --no-verify." >&2
  exit 1
fi
exit 0
"""


def cmd_hook(a):
    from .engine.sources import git_toplevel
    top = git_toplevel(a.path)
    hook = os.path.join(top, ".git", "hooks", "pre-push")
    if a.action == "uninstall":
        if os.path.exists(hook) and "blast hook install" in open(hook, encoding="utf-8").read():
            os.remove(hook)
            print("Removed the pre-push hook.")
        return 0
    if os.path.exists(hook) and "blast hook install" not in open(hook, encoding="utf-8").read():
        print(f"{hook} already exists and was not created by Blast Radius; not touching it.", file=sys.stderr)
        return 2
    with open(hook, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(HOOK.format(level=a.fail_on))
    os.chmod(hook, 0o755)
    print(f"Installed {hook} (blocks pushes at {a.fail_on} risk or above).")
    return 0


def build_parser():
    ap = argparse.ArgumentParser(prog="blast", description="Blast Radius: see what your change will break before you push it.")
    ap.add_argument("--version", action="version", version=f"blast-radius {__version__}")
    sub = ap.add_subparsers(dest="cmd")

    s = sub.add_parser("serve", help="start the dashboard on http://127.0.0.1:8765")
    s.add_argument("path", nargs="?", help="folder to open right away")
    s.add_argument("--port", type=int, default=int(os.environ.get("BLAST_PORT", "8765")))
    s.add_argument("--host", default=os.environ.get("BLAST_HOST", "127.0.0.1"),
                   help="address to listen on (default 127.0.0.1; use 0.0.0.0 only inside Docker)")
    s.add_argument("--no-browser", action="store_true")
    s.add_argument("--data-dir", help="where projects and history are stored (default ~/.blast-radius)")
    s.set_defaults(fn=cmd_serve)

    s = sub.add_parser("analyze", help="summary of a codebase: hotspots, cycles, broken references")
    s.add_argument("path", nargs="?", default=".")
    s.add_argument("--format", choices=["md", "json"], default="md")
    s.add_argument("-o", "--output")
    s.set_defaults(fn=cmd_analyze)

    def common(s):
        s.add_argument("--format", choices=["md", "json", "sarif"], default="md")
        s.add_argument("-o", "--output")
        s.add_argument("--no-ai", action="store_true", help="use the built-in explanation even if AI is configured")

    s = sub.add_parser("whatif", help="what breaks if these files or functions change? (file.py or file.py::func)")
    s.add_argument("path")
    s.add_argument("targets", nargs="+")
    s.add_argument("--max-depth", type=int)
    s.add_argument("--fail-on", default="none")
    common(s)
    s.set_defaults(fn=cmd_whatif)

    s = sub.add_parser("diff", help="impact of everything changed since a git branch/commit (for CI and hooks)")
    s.add_argument("path", nargs="?", default=".")
    s.add_argument("--base", help="branch, tag or commit to compare with (default: merge base with main/master)")
    s.add_argument("--fail-on", choices=["low", "moderate", "high", "critical", "none"], default=None,
                   help="exit with code 1 at this risk level or above (default: fail_on in blast.yml, else critical)")
    common(s)
    s.set_defaults(fn=cmd_diff)

    s = sub.add_parser("init", help="create a blast.yml with every setting explained")
    s.add_argument("path", nargs="?", default=".")
    s.add_argument("--force", action="store_true")
    s.set_defaults(fn=cmd_init)

    s = sub.add_parser("hook", help="install or remove a git pre-push hook")
    s.add_argument("action", choices=["install", "uninstall"])
    s.add_argument("path", nargs="?", default=".")
    s.add_argument("--fail-on", choices=["moderate", "high", "critical"], default="critical")
    s.set_defaults(fn=cmd_hook)
    return ap


def main(argv=None) -> int:
    ap = build_parser()
    a = ap.parse_args(argv)
    if not getattr(a, "fn", None):
        a = ap.parse_args(["serve", *(argv or sys.argv[1:])])
    from .engine.sources import SourceError
    try:
        return a.fn(a)
    except SourceError as e:
        print(f"Blast Radius: {e}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
