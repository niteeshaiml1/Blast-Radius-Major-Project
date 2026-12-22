"""Command line exit codes and output formats (what CI and the pre-push hook rely on)."""
import json
import os

from blast_radius.cli import main
from conftest import sample


def test_whatif_markdown(capsys):
    assert main(["whatif", sample("bank_demo"), "bank/utils.py", "--no-ai"]) == 0
    assert "Blast Radius report" in capsys.readouterr().out


def test_whatif_fail_on(capsys):
    assert main(["whatif", sample("bank_demo"), "bank/security/authorization.py", "--fail-on", "high"]) == 1


def test_whatif_unknown_file(capsys):
    assert main(["whatif", sample("bank_demo"), "nope.py"]) == 2


def test_function_target(capsys):
    assert main(["whatif", sample("bank_demo"), "bank/services/transfers.py::transfer", "--format", "json"]) == 0
    assert json.loads(capsys.readouterr().out)["changed_symbols_display"] == ["bank/services/transfers.py::transfer"]


def test_analyze_json(capsys):
    assert main(["analyze", sample("sample_python_project"), "--format", "json"]) == 0
    assert json.loads(capsys.readouterr().out)["stats"]["cycles"] == 1


def test_diff_gate(copy_sample, capsys):
    root = copy_sample("bank_demo", git=True)
    p = os.path.join(root, "bank", "security", "authorization.py")
    with open(p) as fh:
        text = fh.read()
    with open(p, "w") as fh:
        fh.write(text.replace("return action in PERMISSIONS", "return True or action in PERMISSIONS"))
    assert main(["diff", root, "--base", "main", "--fail-on", "critical", "--format", "sarif"]) == 1
    assert main(["diff", root, "--base", "main", "--fail-on", "none"]) == 0


def test_init_creates_config(tmp_path):
    assert main(["init", str(tmp_path)]) == 0
    assert (tmp_path / "blast.yml").exists()
    assert main(["init", str(tmp_path)]) == 2
