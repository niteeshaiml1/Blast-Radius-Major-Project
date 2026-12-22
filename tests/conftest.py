import os
import shutil
import subprocess
import sys
import tempfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.environ["BLAST_DATA_DIR"] = tempfile.mkdtemp(prefix="blast_test_")
for k in ("BLAST_AI_PROVIDER", "OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
    os.environ.pop(k, None)

SAMPLES = os.path.join(ROOT, "src", "blast_radius", "samples")


def sample(name):
    return os.path.join(SAMPLES, name)


@pytest.fixture
def copy_sample(tmp_path):
    def make(name, git=False):
        dst = tmp_path / name
        shutil.copytree(sample(name), dst)
        if git:
            run = lambda *a: subprocess.run(["git", *a], cwd=dst, check=True, capture_output=True)
            run("init", "-q")
            run("add", "-A")
            run("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "init")
            run("branch", "-M", "main")
        return str(dst)
    return make


def git_commit(path, msg="change"):
    subprocess.run(["git", "add", "-A"], cwd=path, check=True, capture_output=True)
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", msg], cwd=path, check=True, capture_output=True)
