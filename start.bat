@echo off
REM One-click start for Windows: sets up a private Python environment the first time, then opens the dashboard.
cd /d "%~dp0"
if not exist .venv (
  echo First run: installing Blast Radius ^(needs Python 3.10 or newer^)...
  py -3 -m venv .venv || python -m venv .venv
  .venv\Scripts\python -m pip install --quiet --upgrade pip
  .venv\Scripts\pip install --quiet -e .
)
.venv\Scripts\blast serve %*
