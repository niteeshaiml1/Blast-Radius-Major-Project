"""Risk score: transparent, monotonic, configurable, with policy floors."""
from blast_radius.engine import config
from blast_radius.engine.project import Project
from conftest import sample


def proj(**over):
    return Project.from_files("t", {
        "core.py": "def base():\n    return 1\n",
        "a.py": "from core import base\n\ndef fa():\n    return base()\n",
        "b.py": "from a import fa\n\ndef fb():\n    return fa()\n",
        "leaf.py": "def alone():\n    return 0\n",
        "tests/test_b.py": "from b import fb\n\ndef test_fb():\n    assert fb() == 1\n",
    })


def test_score_matches_contributions_and_bounds():
    p = proj()
    r = p.what_if(files=["core.py"])["risk"]
    assert 0 <= r["score"] <= 100
    assert abs(sum(c["points"] for c in r["contributions"].values()) - r["base_score"]) < 0.2


def test_more_impact_means_more_risk():
    p = proj()
    assert p.what_if(files=["core.py"])["risk"]["score"] > p.what_if(files=["leaf.py"])["risk"]["score"]


def test_untested_indicator():
    p = proj()
    tested = p.what_if(files=["core.py"])
    untested = p.what_if(files=["leaf.py"])
    assert tested["tests"]["to_run"] == ["tests/test_b.py"]
    assert untested["risk"]["contributions"]["untested"]["normalized"] == 1.0
    assert tested["risk"]["contributions"]["untested"]["normalized"] == 0.0


def test_critical_floor_and_custom_patterns():
    p = proj()
    p.cfg = config.load(None, {"critical_patterns": ["core"]})
    r = p.what_if(files=["core.py"])["risk"]
    assert r["level"] in ("High", "Critical") and any(o["applied"] for o in r["overrides"])


def test_weights_can_isolate_one_indicator():
    p = proj()
    zero = {k: 0 for k in config.DEFAULTS["weights"]}
    p.cfg = config.load(None, {"weights": {**zero, "untested": 1}})
    assert p.what_if(files=["leaf.py"])["risk"]["score"] == 100


def test_invalid_config_falls_back_to_defaults():
    cfg = config.load(None, {"weights": {"cycle": -1}})
    assert cfg["config_errors"] and cfg["weights"]["cycle"] == config.DEFAULTS["weights"]["cycle"]


def test_bank_authorization_is_critical():
    p = Project.from_folder(sample("bank_demo"))
    r = p.what_if(files=["bank/security/authorization.py"])
    assert r["risk"]["level"] == "Critical"
    assert "tests/test_transfers.py" in r["tests"]["to_run"]
    assert r["explanation"]["headline"].startswith("Critical risk")
