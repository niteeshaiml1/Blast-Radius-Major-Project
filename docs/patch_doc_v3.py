"""Refresh the product document for the redesigned homepage, 4-item nav and live monitoring."""
import io

P = r"C:\Users\nitee\Downloads\Blast-Radius-main\Blast-Radius-main\docs\build_product_doc.py"
t = io.open(P, encoding="utf-8").read()
out = []


def sub(old, new, label):
    global t
    if old not in t:
        out.append("MISS " + label)
        return
    t = t.replace(old, new, 1)
    out.append("ok   " + label)


sub(
    '''    ("3.1", "Projects home"),''',
    '''    ("3.1", "Homepage"),''',
    "toc 3.1",
)
sub(
    '''    ("3.11", "Change history"),
    ("3.12", "Impact report"),
    ("3.13", "Architecture health"),''',
    '''    ("3.11", "Live monitoring"),
    ("3.12", "History & reports"),
    ("3.13", "Architecture health"),''',
    "toc 3.11-13",
)

sub(
    '''doc.add_heading("3.1  Projects home", level=2)
figure("01-home.png", "Figure 1 — Projects home: open a folder, a GitHub URL, a ZIP, or one of five bundled samples.")
para("Every analysis starts here. Previously opened projects remain listed so you can return to them "
     "without re-parsing.")''',
    '''doc.add_heading("3.1  Homepage", level=2)
figure("14-home.png", "Figure 1 — Homepage: one headline, one primary action, two quiet alternatives.")
para("The entry point states the product in one line — “Understand your code before you change it” — and offers a "
     "single primary action: paste a GitHub repository URL and press Analyze repository. The address is validated "
     "before anything is sent, and progress is reported in three stages: connecting, downloading, analysing.")
para("Two deliberately quieter alternatives sit underneath: open a local folder, or upload a ZIP. Both use the same "
     "analysis engine. A single “Try interactive demo” action loads the bundled banking sample, and recent projects "
     "appear as a compact list — not a wall of cards.")''',
    "home section",
)

sub(
    '''doc.add_heading("3.11  Change history", level=2)
figure("11-history.png", "Figure 11 — Change history: every save, simulation and comparison, stored in SQLite.")''',
    '''doc.add_heading("3.11  Live monitoring", level=2)
figure("15-overview.png", "Figure 11 — Project overview with the monitoring indicator in the header.")
para("When a project is opened from a local folder, the backend starts watching it. Saving a file in VS Code is "
     "detected, debounced, re-analysed and pushed to the browser over the existing WebSocket — no refresh, no "
     "re-upload.")
para("The header carries a small indicator only: a dot plus text such as “Watching project · up to date”, "
     "“Change detected · updating analysis…”, or “Analysis updated · 2 files changed”, with the most recently "
     "changed file beside it. Clicking it opens the controls: pause, resume and reanalyze, plus last analysis time "
     "and analysis version.")
para("What was verified end to end on a disposable project:")
table(
    ["Scenario", "Result"],
    [
        ("Save a file in the editor", "analysis reruns, dependency links update, history records the save"),
        ("Create a new source file", "file count increases, the new file joins the graph"),
        ("Rename a file", "old node disappears, new node appears — no stale nodes"),
        ("Delete a file", "the node and its links are removed"),
        ("Write inside node_modules or a venv", "ignored — file count unchanged"),
        ("Pause, edit, resume", "no analysis while paused; reanalyze reconciles the missed change"),
        ("Several saves in quick succession", "debounced into one analysis"),
    ],
    widths=[2.5, 4.3],
)
para("Watch exclusion is layered: the built-in noise list (.git, node_modules, venv, dist, build, caches, "
     "site-packages), then .gitignore/.blastignore, then the project's own ignore setting.")

doc.add_heading("3.12  History & reports", level=2)
figure("16-activity.png", "Figure 12 — History & reports: one destination with two tabs over the same recorded analyses.")''',
    "monitoring section",
)

sub(
    '''doc.add_heading("3.13  Architecture health", level=2)
figure("13-health.png", "Figure 13 — Architecture health: technical findings kept apart from the change-impact story.")''',
    '''doc.add_heading("3.13  Architecture health", level=2)
figure("13-health.png", "Figure 13 — Architecture health: technical findings kept apart from the change-impact story.")''',
    "health heading",
)

sub(
    '''doc.add_heading("Contents", level=1)''',
    '''doc.add_heading("Contents", level=1)''',
    "contents noop",
)

io.open(P, "w", encoding="utf-8", newline="\n").write(t)
print("\n".join(out))
