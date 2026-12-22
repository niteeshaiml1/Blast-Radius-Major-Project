"""Python analyzer, graph metrics and reverse BFS (ported from the prototype's core tests)."""
import networkx as nx
import pytest

from blast_radius.engine.analysis import analyze
from blast_radius.engine.config import load
from blast_radius.engine.graph import build_file_graph, compute_metrics
from blast_radius.engine.impact import file_impact, reverse_bfs
from blast_radius.engine.sources import load_folder
from conftest import sample

UTILS, BASE, USER = "app/utils.py", "app/models/base.py", "app/models/user.py"
BILL, NOTIF, STAND = "app/services/billing.py", "app/services/notifications.py", "tools/standalone.py"


@pytest.fixture(scope="module")
def an():
    return analyze(load_folder(sample("sample_python_project"), load(None)))


@pytest.fixture(scope="module")
def g(an):
    return build_file_graph(an)


@pytest.fixture(scope="module")
def m(g):
    return compute_metrics(g)


def test_discovery_and_imports(an):
    assert UTILS in an["files"] and len(an["files"]) >= 10
    assert any(e["source"] == USER and e["target"] == UTILS and e["type"] == "IMPORTS" for e in an["edges"])


def test_class_function_extraction(an):
    u = an["files"][USER]
    assert u["classes"][0]["name"] == "User" and u["classes"][0]["bases"] == ["BaseModel"]
    assert an["files"]["app/services/user_service.py"]["functions"][0]["params"] == ["name"]


def test_inherits_calls_instantiates(an):
    types = {(e["source"], e["target"], e["type"]) for e in an["edges"]}
    assert (USER, BASE, "INHERITS") in types
    assert (USER, UTILS, "CALLS") in types
    assert ("app/services/user_service.py", USER, "INSTANTIATES") in types
    assert ("app/services/order_service.py", "app/models/order.py", "INSTANTIATES") in types


def test_edge_direction_and_fan(g, m):
    assert g.has_edge(USER, UTILS) and not g.has_edge(UTILS, USER)
    assert m["nodes"][UTILS]["fan_in"] == 1 and m["nodes"][USER]["fan_out"] == 2
    assert m["nodes"][BASE]["fan_in"] == 2


def test_cycle_detection(m):
    assert [BILL, NOTIF] in m["circular_dependencies"]


def test_blast_size_metric(g, m):
    for f in (UTILS, BASE, STAND):
        assert m["nodes"][f]["blast_size"] == file_impact(g, [f])["affected_count"]


def test_malformed_file_does_not_crash():
    a = analyze({"ok.py": "x = 1\n", "bad.py": "def (:\n"})
    assert len(a["errors"]) == 1 and "ok.py" in a["files"]


def test_blast_direct_transitive(g):
    b = file_impact(g, [UTILS])
    assert b["direct"] == [USER]
    assert "app/main.py" in b["indirect"] and b["depth"] >= 3
    assert b["paths"]["app/main.py"][-1] == UTILS and b["paths"]["app/main.py"][0] == "app/main.py"


def test_leaf_and_disconnected(g):
    assert file_impact(g, ["app/main.py"])["affected_count"] == 0
    assert file_impact(g, [STAND])["affected_count"] == 0


def test_cycle_safe_and_multiple(g):
    b = file_impact(g, [BILL])
    assert b["direct"] == [NOTIF] and b["affected_count"] == 1
    multi = file_impact(g, [BILL, UTILS])
    assert NOTIF in multi["direct"] and USER in multi["direct"]


def test_max_depth(g):
    b = file_impact(g, [UTILS], max_depth=1)
    assert b["indirect"] == [] and b["direct"] == [USER]


def test_reverse_traversal_explicit():
    d = nx.DiGraph()
    d.add_edge("A", "B")  # A depends on B
    assert reverse_bfs(d, ["B"])["hops"] == {"A": 1}
    assert reverse_bfs(d, ["A"])["hops"] == {}


def test_broken_import_detected():
    a = analyze({"pkg/__init__.py": "", "pkg/a.py": "def f():\n    pass\n", "pkg/b.py": "from pkg.a import g\n"})
    assert any(b["kind"] == "missing_name" and b["file"] == "pkg/b.py" for b in a["broken_references"])


def test_function_level_calls():
    a = analyze({"m.py": "def helper():\n    return 1\n", "n.py": "from m import helper\n\ndef use():\n    return helper()\n"})
    assert any(e["source"] == "n.py::use" and e["target"] == "m.py::helper" and e["type"] == "CALLS" for e in a["symbol_edges"])
