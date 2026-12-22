"""Dynamic tier inference, the search index and the direct (non-BFS) call-graph lookup."""
import pytest
from conftest import sample

from blast_radius.engine import tiers
from blast_radius.engine.project import Project

AUTH = "bank/security/authorization.py"


@pytest.fixture
def bank():
    return Project.from_folder(sample("bank_demo"))


# ------------------------------------------------------------------ infer_tiers (unit, synthetic graph)
def test_infer_tiers_orders_by_depth_not_name():
    nodes = {
        "x/weird_name.py": {"dependency_depth": 3, "blast_size": 5},
        "y/other.py": {"dependency_depth": 1, "blast_size": 2},
        "z/leafish.py": {"dependency_depth": 0, "blast_size": 0},
    }
    out = tiers.infer_tiers(nodes)
    assert out["node_tier"]["x/weird_name.py"] != out["node_tier"]["z/leafish.py"]
    ranks = {t["id"]: t["rank"] for t in out["tiers"]}
    assert ranks[out["node_tier"]["x/weird_name.py"]] < ranks[out["node_tier"]["z/leafish.py"]]
    top, bottom = out["tiers"][0], out["tiers"][-1]
    assert top["depth_range"][0] >= bottom["depth_range"][1]
    assert "x/weird_name.py" in top["files"] and "z/leafish.py" in bottom["files"]


def test_infer_tiers_empty():
    assert tiers.infer_tiers({}) == {"tiers": [], "node_tier": {}}


def test_infer_tiers_flat_project_is_one_tier():
    nodes = {f"f{i}.py": {"dependency_depth": 0, "blast_size": 0} for i in range(5)}
    out = tiers.infer_tiers(nodes)
    assert len(out["tiers"]) == 1
    assert len(out["tiers"][0]["files"]) == 5


def test_infer_tiers_files_sorted_by_blast_size_desc():
    nodes = {"a.py": {"dependency_depth": 0, "blast_size": 1}, "b.py": {"dependency_depth": 0, "blast_size": 9}}
    out = tiers.infer_tiers(nodes)
    assert out["tiers"][0]["files"] == ["b.py", "a.py"]


def test_label_hint_ignores_generic_root_words():
    # "app" is the whole project's root package, not a layer -- must not produce a hint
    nodes = {f"app/f{i}.py": {"dependency_depth": 0, "blast_size": 0} for i in range(4)}
    out = tiers.infer_tiers(nodes)
    assert "(" not in out["tiers"][0]["label"]


def test_label_hint_fires_on_a_real_layer_keyword():
    nodes = {f"services/f{i}.py": {"dependency_depth": 0, "blast_size": 0} for i in range(4)}
    out = tiers.infer_tiers(nodes)
    assert "services" in out["tiers"][0]["label"]


# ------------------------------------------------------------------ Project integration
def test_graph_payload_includes_tiers(bank):
    g = bank.graph_payload()
    assert g["tiers"]["tiers"]
    all_files = {f for t in g["tiers"]["tiers"] for f in t["files"]}
    assert all_files == set(bank.analysis["files"])
    assert set(g["tiers"]["node_tier"]) == all_files

    rank_of_tier = {t["id"]: t["rank"] for t in g["tiers"]["tiers"]}
    # a leaf util with nothing below it must not rank above the file that calls into it
    assert rank_of_tier[g["tiers"]["node_tier"][AUTH]] >= rank_of_tier[g["tiers"]["node_tier"]["bank/api.py"]]


def test_search_index_has_files_and_functions(bank):
    idx = bank.search_index()
    kinds = {i["kind"] for i in idx}
    assert "file" in kinds and "function" in kinds
    assert any(i["id"] == AUTH for i in idx)
    fn = next(i for i in idx if i["file"] == AUTH and i["kind"] != "file")
    assert fn["qualname"] and fn["line"] > 0


def test_call_graph_by_file_direct_only(bank):
    cg = bank.call_graph(file=AUTH)
    assert cg["kind"] == "file"
    upstream_ids = {u["id"] for u in cg["upstream"]}
    assert "bank/admin.py" in upstream_ids or "bank/services/transfers.py" in upstream_ids
    assert all(d["id"] != AUTH for d in cg["upstream"] + cg["downstream"])


def test_call_graph_by_symbol_matches_sg_edges(bank):
    sid = next(s for s in bank.sg.nodes if s.startswith(AUTH + "::") and bank.analysis["symbols"][s]["kind"] != "module")
    cg = bank.call_graph(symbol=sid)
    assert cg["kind"] == "function"
    assert {u["id"] for u in cg["upstream"]} == set(bank.sg.predecessors(sid))
    assert {d["id"] for d in cg["downstream"]} == set(bank.sg.successors(sid))
