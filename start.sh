#!/bin/sh
# One-click start for macOS / Linux: sets up a private Python environment the first time, then opens the dashboard.
set -e
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  echo "First run: installing Blast Radius (needs Python 3.10 or newer)..."
  python3 -m venv .venv
  .venv/bin/pip install --quiet --upgrade pip
  .venv/bin/pip install --quiet -e .
fi
exec .venv/bin/blast serve "$@"
