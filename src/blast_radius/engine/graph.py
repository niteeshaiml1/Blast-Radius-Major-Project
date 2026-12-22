"""Dependency graphs and their metrics. Edge A -> B means "A depends on B" (A imports or calls B)."""
from __future__ import annotations

import networkx as nx


def build_file_graph(analysis: dict) -> nx.DiGraph:
    g = nx.DiGraph()
    for path, f in analysis["files"].items():
        g.add_node(path, language=f.get("language"), lines=f.get("lines", 0), classes=len(f.get("classes", [])),
                   functions=len(f.get("functions", [])), error=f.get("error"))
    for e in analysis["edges"]:
        if e["source"] not in g or e["target"] not in g:
            continue
        if g.has_edge(e["source"], e["target"]):
            d = g[e["source"]][e["target"]]
            d["types"] = sorted(set(d["types"]) | {e["type"]})
            if e.get("symbol") and len(d["symbols"]) < 8 and e["symbol"] not in d["symbols"]:
                d["symbols"].append(e["symbol"])
        else:
            g.add_edge(e["source"], e["target"], types=[e["type"]], status=e["status"],
                       symbols=[e["symbol"]] if e.get("symbol") else [], line=e.get("line", 0))
    return g


def build_symbol_graph(analysis: dict) -> nx.DiGraph:
    g = nx.DiGraph()
    for sid, s in analysis["symbols"].items():
        g.add_node(sid, file=s["file"], name=s["name"], qualname=s["qualname"], kind=s["kind"],
                   start=s["start"], end=s["end"])
    for e in analysis["symbol_edges"]:
        if e["source"] not in g or e["target"] not in g:
            continue
        if g.has_edge(e["source"], e["target"]):
            d = g[e["source"]][e["target"]]
            d["types"] = sorted(set(d["types"]) | {e["type"]})
            if d["status"] == "weak" and e["status"] != "weak":
                d["status"] = e["status"]
        else:
            g.add_edge(e["source"], e["target"], types=[e["type"]], status=e["status"])
    return g


def strong_only(g: nx.DiGraph) -> nx.DiGraph:
    """The same graph without name-matched (weak) edges."""
    h = nx.DiGraph()
    h.add_nodes_from(g.nodes(data=True))
    h.add_edges_from((u, v, d) for u, v, d in g.edges(data=True) if d.get("status") != "weak")
    return h


def compute_metrics(g: nx.DiGraph) -> dict:
    n = g.number_of_nodes()
    cent = nx.degree_centrality(g) if n > 1 else {x: 0.0 for x in g}
    sccs = sorted((sorted(c) for c in nx.strongly_connected_components(g) if len(c) > 1), key=lambda c: (-len(c), c))
    cond = nx.condensation(g)
    depth_scc: dict[int, int] = {}
    for c in reversed(list(nx.topological_sort(cond))):
        depth_scc[c] = 1 + max((depth_scc[s] for s in cond.successors(c)), default=-1)
    depth = {node: depth_scc[cond.graph["mapping"][node]] for node in g}
    # Blast size of every file = how many files (transitively) depend on it. Cheap on a condensation DAG.
    reach_scc: dict[int, set] = {}
    for c in nx.topological_sort(cond):
        acc = set(cond.nodes[c]["members"])
        for pred in cond.predecessors(c):
            acc |= reach_scc[pred]
        reach_scc[c] = acc
    nodes = {}
    for node in sorted(g):
        blast = len(reach_scc[cond.graph["mapping"][node]]) - 1
        nodes[node] = {"fan_in": g.in_degree(node), "fan_out": g.out_degree(node),
                       "degree_centrality": round(cent[node], 4), "dependency_depth": depth[node],
                       "blast_size": blast}
    blasts = [v["blast_size"] for v in nodes.values()]
    return {
        "nodes": nodes,
        "circular_dependencies": sccs,
        "stats": {
            "files": n, "edges": g.number_of_edges(),
            "avg_fan_in": round(sum(v["fan_in"] for v in nodes.values()) / n, 3) if n else 0,
            "max_dependency_depth": max(depth.values(), default=0),
            "max_blast": max(blasts, default=0),
            "blast_surface": sum(blasts),
            "cycles": len(sccs),
        },
    }


def hotspots(metrics: dict, k: int = 8) -> list[dict]:
    rows = sorted(metrics["nodes"].items(), key=lambda kv: (-kv[1]["blast_size"], -kv[1]["fan_in"], kv[0]))
    return [{"file": f, **m} for f, m in rows[:k] if m["blast_size"] > 0]


def folder_of(path: str) -> str:
    return path.rsplit("/", 1)[0] if "/" in path else "."
