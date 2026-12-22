import type { Architecture } from "../types";
import type { Impact } from "../../types";
import type { VGraph, VNode } from "./graphTypes";

export function ArchitectureToolbar({ onZoom, onFit, onReset }: {
  onZoom: (t: "in" | "out") => void; onFit: () => void; onReset: () => void;
}) {
  return (
    <div className="arch-tool">
      <button className="arch-btn" onClick={() => onZoom("in")} title="Zoom in">+</button>
      <button className="arch-btn" onClick={() => onZoom("out")} title="Zoom out">âˆ’</button>
      <button className="arch-btn" onClick={onFit} title="Fit to screen">Fit</button>
      <button className="arch-btn" onClick={onReset} title="Reset view">Reset</button>
    </div>
  );
}

export function ArchitectureBreadcrumbs({ trail, onGo }: { trail: { label: string; onClick?: () => void }[]; onGo: (i: number) => void }) {
  return (
    <div className="arch-crumbs">
      {trail.map((t, i) => (
        <span key={i} className="arch-crumb-item">
          {i > 0 && <span className="arch-sep">/</span>}
          {t.onClick ? <button onClick={() => onGo(i)}>{t.label}</button> : <span className="arch-cur">{t.label}</span>}
        </span>
      ))}
    </div>
  );
}

export function ArchitectureLegend({ showPossible, showExternal, onTogglePossible, onToggleExternal }: {
  showPossible: boolean; showExternal: boolean; onTogglePossible: () => void; onToggleExternal: () => void;
}) {
  return (
    <div className="arch-legend">
      <span className="lg"><i className="lg-box domain" /> domain</span>
      <span className="lg"><i className="lg-box module" /> module</span>
      <span className="lg"><i className="lg-box file" /> file</span>
      <span className="lg"><i className="lg-box function" /> function</span>
      <span className="lg"><i className="lg-line" /> confirmed</span>
      <span className="lg"><i className="lg-line dashed" /> possible</span>
      <label className="lg toggle"><input type="checkbox" checked={showPossible} onChange={onTogglePossible} /> possible links</label>
      <label className="lg toggle"><input type="checkbox" checked={showExternal} onChange={onToggleExternal} /> external libraries</label>
    </div>
  );
}

function Row({ k, v }: { k: string; v: string | number }) {
  return <div className="ins-row"><span>{k}</span><b>{v}</b></div>;
}

export function ArchitectureInspector({ node, graph, arch, impact, onOpen, level }: {
  node: VNode | null; graph: VGraph; arch: Architecture; impact: Impact | null; onOpen: (n: VNode) => void;
  level: string;
}) {
  if (!node) {
    const confirmed = graph.edges.reduce((a, e) => a + e.confirmed, 0);
    const possible = graph.edges.reduce((a, e) => a + e.possible, 0);
    const busiest = [...graph.nodes].sort((a, b) =>
      graph.edges.filter((e) => e.target === b.id).length - graph.edges.filter((e) => e.target === a.id).length)[0];
    return (
      <aside className="arch-inspector">
        <div className="ins-head"><span className="ins-kind">summary</span><h4>{level}</h4></div>
        <p className="ins-empty">Hover a node to inspect it, click to drill in. Drag the canvas to pan, scroll to zoom.</p>
        <div className="ins-sep" />
        <Row k="Nodes at this level" v={graph.nodes.length} />
        <Row k="Dependencies" v={graph.edges.length} />
        <Row k="Confirmed links" v={confirmed} />
        <Row k="Possible links" v={possible} />
        <Row k="External packages" v={arch.external.length} />
        {busiest && <>
          <div className="ins-sep" />
          <h4>Most depended on</h4>
          <Row k={busiest.label} v={`${graph.edges.filter((e) => e.target === busiest.id).length} incoming`} />
        </>}
        <div className="ins-sep" />
        <h4>Legend</h4>
        <Row k="Solid arrow" v="resolved import" />
        <Row k="Dashed arrow" v="name match only" />
        <Row k="Thicker edge" v="more links" />
      </aside>
    );
  }

  const incoming = graph.edges.filter((e) => e.target === node.id);
  const outgoing = graph.edges.filter((e) => e.source === node.id);
  const name = (id: string) => graph.nodes.find((n) => n.id === id)?.label || id;
  const impKey = (node.meta as { path?: string } | undefined)?.path || node.label;
  const impState = impact?.changed.includes(impKey) ? "changed"
    : impact?.direct.includes(impKey) ? "direct"
    : impact?.indirect.includes(impKey) ? "indirect"
    : impact?.possible.includes(impKey) ? "possible" : null;

  return (
    <aside className="arch-inspector">
      <div className="ins-head">
        <span className={`ins-kind k-${node.kind}`}>{node.kind}</span>
        <h4 title={node.label}>{node.label}</h4>
      </div>
      {node.sub && <p className="ins-sub">{node.sub}</p>}
      {impState && <div className={`ins-impact i-${impState}`}>{impState} by the selected change</div>}

      {node.kind !== "function" && node.stats && (
        <div className="ins-stats">
          {node.stats.map(([k, v]) => <div key={k} className="ins-stat"><b>{v}</b><span>{k}</span></div>)}
        </div>
      )}
      <div className="ins-sep" />
      <Row k="Incoming" v={incoming.length} />
      <Row k="Outgoing" v={outgoing.length} />
      {impact && node.kind !== "function" && (
        <Row k="Hop from change" v={impact.hops[impKey] ?? "â€”"} />
      )}

      {outgoing.length > 0 && <>
        <div className="ins-sep" />
        <h4>Depends on</h4>
        <ul className="ins-list">
          {outgoing.slice(0, 8).map((e, i) => (
            <li key={i}>{name(e.target)} <span className="ins-count">{e.weight}</span></li>
          ))}
        </ul>
      </>}
      {incoming.length > 0 && <>
        <div className="ins-sep" />
        <h4>Used by</h4>
        <ul className="ins-list">
          {incoming.slice(0, 8).map((e, i) => (
            <li key={i}>{name(e.source)} <span className="ins-count">{e.weight}</span></li>
          ))}
        </ul>
      </>}

      {node.kind !== "function" && node.kind !== "context" && (
        <button className="arch-btn primary wide" onClick={() => onOpen(node)}>
          {node.kind === "domain" ? "Open modules â†’" : node.kind === "module" ? "Open files â†’" : "Open functions â†’"}
        </button>
      )}
    </aside>
  );
}

