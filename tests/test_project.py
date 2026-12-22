"""Live saves, deletions, broken references, the refactor report card, git diff and reports."""
import json
import os

import pytest

from blast_radius.engine import report as report_mod
from blast_radius.engine.project import Project, changed_line_ranges
from blast_radius.engine.sources import SourceError, load_zip
from blast_radius.server.simulate import KINDS, simulate
from conftest import git_commit, sample

AUTH = "bank/security/authorization.py"


@pytest.fixture
def bank():
    return Project.from_folder(sample("bank_demo"))


def test_changed_line_ranges():
    assert changed_line_ranges("a\nb\nc\n", "a\nB\nc\n") == [(2, 2)]
    assert changed_line_ranges("a\nb\n", "a\nb\nc\n") == [(3, 3)]


def test_save_maps_to_function(bank):
    new = bank.sources[AUTH].replace("return action in PERMISSIONS", "return bool(action) and action in PERMISSIONS")
    r = bank.apply_changes({AUTH: new})
    assert r["changed_symbols_display"] == [AUTH + "::is_authorized"]
    assert r["impact"]["affected_count"] >= 5
    assert r["delta"]["verdict"] == "unchanged"


def test_unchanged_save_is_ignored(bank):
    assert bank.apply_changes({AUTH: bank.sources[AUTH]}) is None
    assert bank.apply_changes({"README.md": "hi"}) is None


def test_comment_only_save_has_no_impact(bank):
    r = bank.apply_changes({"bank/utils.py": bank.sources["bank/utils.py"] + "\n# just a note\n"})
    assert r["impact"]["affected_count"] == 0


def test_rename_breaks_importers(bank):
    ch, label = simulate(bank, "break_reference")
    r = bank.apply_changes(ch, label=label)
    assert r["broken"] and r["risk"]["level"] == "Critical"
    assert all(b["file"] in r["impact"]["direct"] for b in r["broken"])


def test_added_dependency_worsens_architecture(bank):
    ch, label = simulate(bank, "add_dependency")
    r = bank.apply_changes(ch, label=label)
    assert r["delta"]["verdict"] == "worsened" and r["delta"]["edges_added"]


def test_removed_dependency_improves_architecture(bank):
    ch, label = simulate(bank, "remove_dependency")
    r = bank.apply_changes(ch, label=label)
    assert r["delta"]["edges_removed"]


def test_every_simulation_runs(bank):
    for k in KINDS:
        ch, _ = simulate(bank, k)
        assert ch


def test_deleted_file_affects_its_importers(bank):
    r = bank.apply_changes({"bank/config.py": None})
    assert "bank/services/transfers.py" in r["impact"]["direct"] or "bank/services/transfers.py" in r["impact"]["changed"]
    assert any(b["file"] == "bank/services/transfers.py" for b in r["broken"])


def test_reports_render(bank):
    r = bank.what_if(files=[AUTH])
    md = report_mod.render(r, "md")
    assert "Critical risk" in md and "Tests to run" in md
    sarif = json.loads(report_mod.render(r, "sarif"))
    assert sarif["runs"][0]["results"]
    assert json.loads(report_mod.render(r, "json"))["risk"]["level"] == "Critical"


def test_git_diff(copy_sample):
    root = copy_sample("bank_demo", git=True)
    p = Project.from_folder(root)
    path = os.path.join(root, "bank", "services", "loans.py")
    with open(path, "a") as fh:
        fh.write("\n\ndef new_rule():\n    return 42\n")
    r = p.diff("main")
    assert "bank/services/loans.py::new_rule" in r["changed_symbols_display"]
    git_commit(root)
    r2 = p.diff("HEAD~1")
    assert r2["impact"]["changed"] == ["bank/services/loans.py"]


def test_diff_needs_git(bank):
    with pytest.raises(SourceError):
        bank.diff("main")


def test_rules_and_manual_edges():
    files = {"ui/view.py": "from db.store import save\n\ndef show():\n    save()\n", "db/store.py": "def save():\n    pass\n",
             "plugins/loader.py": "def load():\n    pass\n", "plugins/pay.py": "def go():\n    pass\n",
             "blast.yml": "rules:\n  - {name: no db in ui, from: 'ui/**', to: 'db/**'}\n"
                          "manual_edges:\n  - {from: plugins/loader.py, to: plugins/pay.py}\n"}
    p = Project.from_files("t", files)
    assert p.violations and p.violations[0]["rule"] == "no db in ui"
    assert p.fg.has_edge("plugins/loader.py", "plugins/pay.py")
    assert p.what_if(files=["db/store.py"])["rule_violations"]


def test_zip_is_safe():
    import io
    import zipfile
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("top/../../evil.py", "x = 1")
        z.writestr("top/ok.py", "x = 1")
        z.writestr("top/node_modules/lib.js", "x")
    files = load_zip(buf.getvalue(), {"limits": {}})
    assert list(files) == ["ok.py"]
    with pytest.raises(SourceError):
        load_zip(b"not a zip", {"limits": {}})


def test_refuses_home_folder():
    with pytest.raises(SourceError):
        Project.from_folder(os.path.expanduser("~"))
