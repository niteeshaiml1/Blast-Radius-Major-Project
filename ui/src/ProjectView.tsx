import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, subscribe, type WsMessage } from "./api";
import type { EventRow, GraphData, ProjectInfo, Report, SearchItem } from "./types";
import GraphView, { depthMap, fitCamera } from "./GraphView";
import FileTree from "./FileTree";
import ImpactPanel from "./panels/ImpactPanel";
import HistoryPanel from "./panels/HistoryPanel";
import ArchitecturePanel from "./panels/ArchitecturePanel";
import TierPanel from "./panels/TierPanel";
import FilePanel from "./panels/FilePanel";
import FindAndBlast from "./FindAndBlast";
import InspectionDrawer from "./InspectionDrawer";
import Settings from "./Settings";
import { LevelBadge, Menu, Spinner, Toasts, type Toast } from "./ui";
import { isWatchingPicked, stopWatching } from "./picker";

const STEP_MS = 750;
const ALL = 99;

interface Props { id: string; onHome: () => void; dark: boolean; toggleTheme: () => void }

export default function ProjectView({ id, onHome, dark, toggleTheme }: Props) {
  const [info, setInfo] = useState<ProjectInfo | null>(null);
  const [data, setData] = useState<GraphData | null>(null);
  const [report, setReport] = useState<Report | null>(null);
  const [pinned, setPinned] = useState(false); // looking at an older event: don't jump to new ones
  const [events, setEvents] = useState<EventRow[]>([]);
  const [visibleDepth, setVisibleDepth] = useState(ALL);
  const [focus, setFocus] = useState(false);
  const [selected, setSelected] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [tab, setTab] = useState<"impact" | "file" | "history" | "arch" | "tiers">("impact");
  const [findOpen, setFindOpen] = useState(false);
  const [inspecting, setInspecting] = useState<SearchItem | null>(null);
  const [revealId, setRevealId] = useState<string | null>(null);
  const [toasts, setToasts] = useState<Toast[]>([]);
  const [connected, setConnected] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [git, setGit] = useState<Awaited<ReturnType<typeof api.git>> | null>(null);
  const [langOff, setLangOff] = useState<Set<string>>(new Set());
  const [hideTests, setHideTests] = useState(false);
  const [settings, setSettings] = useState(false);
  const [version, setVersion] = useState(0);
  const timer = useRef<number | undefined>(undefined);
  const searchRef = useRef<HTMLInputElement>(null);
  const pinnedRef = useRef(pinned);
  pinnedRef.current = pinned;

  const toast = useCallback((t: Omit<Toast, "id">) => {
    const tid = Date.now() + Math.random();
    setToasts((x) => [...x.slice(-3), { ...t, id: tid }]);
    window.setTimeout(() => setToasts((x) => x.filter((y) => y.id !== tid)), 7000);
  }, []);

  const loadGraph = useCallback(() => api.graph(id).then((g) => { setData(g); setVersion((v) => v + 1); }), [id]);
  const loadEvents = useCallback(() => api.events(id).then(setEvents).catch(() => {}), [id]);

  const ripple = useCallback((r: Report) => {
    window.clearInterval(timer.current);
    const max = Math.max(r.impact.depth, 1);
    if (!r.impact.changed.length) { setVisibleDepth(ALL); return; }
    let d = 0;
    setVisibleDepth(0);
    timer.current = window.setInterval(() => {
      d += 1;
      if (d > max) { setVisibleDepth(ALL); window.clearInterval(timer.current); } else setVisibleDepth(d);
    }, STEP_MS);
  }, []);

  const show = useCallback((r: Report, animate = true) => {
    setReport(r);
    setTab((t) => (t === "history" || t === "arch" ? t : "impact"));
    if (animate) ripple(r); else setVisibleDepth(ALL);
  }, [ripple]);

  // initial load
  useEffect(() => {
    let alive = true;
    setError(null);
    api.project(id).then((p) => {
      if (!alive) return;
      setInfo(p);
      if (p.is_git) api.git(id).then(setGit).catch(() => {});
    }).catch((e) => setError(e.message));
    loadGraph().catch((e) => setError(e.message));
    api.events(id).then(async (ev) => {
      if (!alive) return;
      setEvents(ev);
      const latest = ev.find((e) => e.kind !== "initial");
      if (latest) show(await api.event(id, latest.seq), false);
    }).catch(() => {});
    return () => { alive = false; window.clearInterval(timer.current); };
  }, [id, loadGraph, show]);

  // live events over WebSocket
  useEffect(() => {
    const stop = subscribe(id, (m: WsMessage) => {
      if (m.type === "event") {
        const r = m.report;
        loadEvents();
        const structural = !!(r.delta && (r.delta.edges_added.length || r.delta.edges_removed.length)) ||
          ((r.notes?.files as { status: string }[] | undefined) || []).some((f) => f.status !== "M") || r.kind === "initial";
        if (structural || r.kind === "initial") loadGraph();
        else setVersion((v) => v + 1);
        if (r.kind === "initial") return;
        if (!pinnedRef.current) show(r);
        toast({ title: r.label, body: r.explanation.headline, level: r.risk.level, onClick: () => { setPinned(false); show(r); } });
      } else if (m.type === "status") {
        setInfo((p) => (p ? { ...p, watching: m.live } : p));
      } else if (m.type === "error") {
        toast({ title: "Live update problem", body: m.message });
      }
    }, setConnected);
    return stop;
  }, [id, loadEvents, loadGraph, show, toast]);

  useEffect(() => () => { if (!isWatchingPicked(id)) return; stopWatching(); }, [id]);

  // keyboard shortcuts
  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      const typing = (e.target as HTMLElement)?.closest("input, textarea, select");
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setFindOpen(true); }
      else if (e.key === "/" && !typing) { e.preventDefault(); searchRef.current?.focus(); }
      else if (e.key === "Escape" && !typing) { setSelected(null); setSearch(""); setInspecting(null); }
      else if (e.key === " " && !typing && report) { e.preventDefault(); ripple(report); }
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [report, ripple]);

  const act = async (key: string, fn: () => Promise<Report | void>, record = true) => {
    setBusy(key); setError(null);
    try {
      const r = await fn();
      if (r) { setPinned(false); show(r); setTab("impact"); if (record) loadEvents(); }
    } catch (e) { setError((e as Error).message); } finally { setBusy(null); }
  };

  const whatIf = (files: string[], symbols: string[] = []) => act("whatif", () => api.impact(id, files, symbols), false);

  // Find & Blast: locate, isolate the impact, and inspect.
  const handlePick = useCallback(async (item: SearchItem) => {
    setInspecting(item);
    setSelected(item.file);
    setRevealId(item.file);
    setFocus(true);
    if (item.kind === "file") await whatIf([item.file]);
    else await whatIf([], [item.id]);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  const openEvent = async (seq: number) => {
    const r = await api.event(id, seq);
    const latest = events[0]?.seq;
    setPinned(seq !== latest);
    show(r);
  };

  const depths = useMemo(() => depthMap(report), [report]);
  const nodeById = useMemo(() => new Map((data?.nodes || []).map((n) => [n.id, n])), [data]);
  const languages = useMemo(() => Object.keys(data?.languages || {}), [data]);
  const hidden = useCallback((nid: string) => {
    const n = nodeById.get(nid);
    if (!n) return false;
    return langOff.has(n.language) || (hideTests && n.test);
  }, [nodeById, langOff, hideTests]);
  const visibleNodes = useMemo(() => (data?.nodes || []).filter((n) => !hidden(n.id)), [data, hidden]);

  const select = (nid: string | null) => {
    setSelected(nid);
    if (nid) setTab("file");
  };

  if (error && !data) return (
    <div className="home"><div className="error-box">{error}</div><button className="btn" onClick={onHome}>← Back</button></div>
  );

  const canLive = info?.kind === "folder";
  const sel = selected ? nodeById.get(selected) : undefined;

  return (
    <>
      <header className="topbar">
        <div className="logo" onClick={onHome} role="link" tabIndex={0} onKeyDown={(e) => e.key === "Enter" && onHome()} title="All projects">
          <span className="logo-mark" />Blast Radius</div>
        <div className="grow ellipsis" style={{ minWidth: 80 }}>
          <strong>{info?.name}</strong> <span className="small muted">{info?.root}</span>
        </div>
        {canLive && (
          <button className="btn ghost" title={info?.watching ? "Saves in your editor update the map. Click to pause." : "Click to watch the folder for saves"}
            onClick={async () => { const r = await api.live(id, !info?.watching); setInfo({ ...info!, watching: r.live }); }}>
            <span className={"live-dot" + (info?.watching && connected ? " on" : "")} />{info?.watching ? (connected ? "Live" : "Reconnecting…") : "Paused"}
          </button>
        )}
        {!canLive && isWatchingPicked(id) && <span className="row small"><span className="live-dot on" />Live (browser)</span>}
        {busy && <Spinner />}
        {info?.is_git && (
          <Menu label="🔀 Changes" disabled={!!busy}>{(close) => (<>
            <div className="tiny muted" style={{ padding: "4px 10px" }}>Function-level impact of everything that changed (committed or not) since:</div>
            <button onClick={() => { close(); act("diff", () => api.diff(id)); }}>Where this branch started ({git?.default_base?.slice(0, 12) || "main"})</button>
            <button onClick={() => { close(); act("diff", () => api.diff(id, "HEAD")); }}>Last commit (uncommitted work only{git?.uncommitted ? `, ${git.uncommitted.length} files` : ""})</button>
            {(git?.branches || []).filter((b) => b !== git?.branch).slice(0, 12).map((b) => (
              <button key={b} onClick={() => { close(); act("diff", () => api.diff(id, b)); }}>{b}</button>
            ))}
          </>)}</Menu>
        )}
        <Menu label="🧪 Simulate" disabled={!!busy}>{(close) => (<>
          <div className="tiny muted" style={{ padding: "4px 10px" }}>A scripted edit in memory only; your files are not touched.</div>
          {Object.entries(info?.simulations || {}).map(([k, label]) => (
            <button key={k} onClick={() => { close(); act("sim", () => api.simulate(id, k)); }}>{label}</button>
          ))}
        </>)}</Menu>
        <button className="btn" title="Re-read every file" disabled={!!busy} onClick={() => act("refresh", async () => { await api.refresh(id); await loadGraph(); setReport(null); })}>⟳</button>
        <button className="btn" onClick={() => setFindOpen(true)} title="Find a file or function (Ctrl/Cmd+K)">🔎 Find & Blast</button>
        <button className="btn" onClick={() => setSettings(true)} title="Settings">⚙️</button>
        <button className="btn ghost" onClick={toggleTheme} title="Light / dark" aria-label="Toggle theme">{dark ? "☀️" : "🌙"}</button>
      </header>

      <div className="layout">
        <aside className="sidebar">
          <div className="side-head">
            <input ref={searchRef} className="input" placeholder="Search files  ( / )" value={search} onChange={(e) => setSearch(e.target.value)} aria-label="Search files" />
            <div className="row" style={{ flexWrap: "wrap", gap: 4 }}>
              {languages.length > 1 && languages.map((l) => (
                <span key={l} className={"chip" + (langOff.has(l) ? "" : " on")} role="button" tabIndex={0}
                  onClick={() => { const s = new Set(langOff); s.has(l) ? s.delete(l) : s.add(l); setLangOff(s); }}>{l}</span>
              ))}
              <span className={"chip" + (hideTests ? "" : " on")} role="button" tabIndex={0} onClick={() => setHideTests(!hideTests)}>tests</span>
            </div>
          </div>
          {data ? <FileTree nodes={visibleNodes} depths={depths} visibleDepth={visibleDepth} selected={selected} onSelect={select} filter={search} revealId={revealId} />
            : <div style={{ padding: 12 }}><Spinner /></div>}
        </aside>

        <main className="stage">
          {data && data.nodes.length > 0 && (
            <GraphView data={data} report={report} visibleDepth={visibleDepth} focus={focus} selected={selected} search={search}
              hidden={hidden} onSelect={select} dark={dark} />
          )}
          {data && data.nodes.length === 0 && <div className="empty-graph">No supported source files in this project.</div>}
          {report && report.impact.changed.length > 0 && (
            <div className="overlay banner card">
              <div className="row"><LevelBadge level={report.risk.level} /><strong className="ellipsis grow">{report.label}</strong></div>
              {pinned && <div className="tiny muted" style={{ marginTop: 4 }}>Viewing an earlier event · <a href="#" onClick={async (e) => { e.preventDefault(); if (events[0]) await openEvent(events[0].seq); setPinned(false); }}>back to latest</a></div>}
            </div>
          )}
          <div className="overlay controls">
            {report && report.impact.changed.length > 0 && <>
              <button className="btn small" onClick={() => ripple(report)} title="Replay the ripple (space)">▶ Play ripple</button>
              <button className="btn small" onClick={() => { window.clearInterval(timer.current); setVisibleDepth((d) => (d >= ALL ? 0 : d + 1 > report.impact.depth ? ALL : d + 1)); }}>
                Step {visibleDepth >= ALL ? "" : `(${visibleDepth})`}</button>
              <button className={"btn small" + (focus ? " primary" : "")} onClick={() => setFocus(!focus)} title="Hide files the change does not reach">Focus</button>
              <button className="btn small" onClick={() => { setReport(null); setPinned(false); }}>Clear</button>
            </>}
            <button className="btn small" onClick={fitCamera} title="Fit the whole map">⤢ Fit</button>
          </div>
          <div className="overlay legend card">
            <span><i className="dot changed" />Changed</span><span><i className="dot direct" />Uses it directly</span>
            <span><i className="dot indirect" />Uses it indirectly</span><span><i className="dot possible" />Possibly (name match)</span>
            <span><i className="dot safe" />Not affected</span><span className="muted">Bigger dot = more files depend on it · A → B: A uses B</span>
          </div>
        </main>

        <aside className="panel">
          <nav className="tabs" role="tablist">
            {([["impact", "Impact"], ["file", "File"], ["history", `History${events.length ? ` (${events.length})` : ""}`], ["arch", "Architecture"], ["tiers", "Tiers"]] as const).map(([k, l]) => (
              <button key={k} role="tab" aria-selected={tab === k} className={"tab" + (tab === k ? " on" : "")} onClick={() => setTab(k)}>{l}</button>
            ))}
          </nav>
          <div className="panel-body">
            {error && <div className="error-box small">{error}</div>}
            {info?.config_errors && info.config_errors.length > 0 && <div className="error-box small">blast.yml was ignored: {info.config_errors.join("; ")}</div>}
            {tab === "impact" && <ImpactPanel report={report} projectId={id} busy={!!busy} onPick={(f) => setSelected(f)} />}
            {tab === "file" && (sel ? <FilePanel projectId={id} node={sel} report={report} onWhatIf={whatIf} version={version} />
              : <div className="muted">Click a file on the map or in the list to see its details and run "What if this changes?".</div>)}
            {tab === "history" && <HistoryPanel events={events} current={report?.seq} onOpen={openEvent}
              onClear={async () => { await api.clearEvents(id); loadEvents(); }} />}
            {tab === "arch" && data && <ArchitecturePanel data={data} onPick={(f) => { setSelected(f); }} onWhatIf={(f) => whatIf([f])} />}
            {tab === "tiers" && data && <TierPanel data={data} selected={selected} revealId={revealId} onPick={(f) => setSelected(f)} onWhatIf={(f) => whatIf([f])} />}
          </div>
        </aside>
      </div>
      {settings && <Settings projectId={id} onClose={() => setSettings(false)} onSaved={() => { loadGraph(); api.project(id).then(setInfo); toast({ title: "Settings applied" }); }} />}
      {findOpen && <FindAndBlast projectId={id} onClose={() => setFindOpen(false)} onPick={handlePick} />}
      {inspecting && (
        <InspectionDrawer projectId={id} target={inspecting} node={nodeById.get(inspecting.file)}
          onClose={() => setInspecting(null)} onWhatIf={whatIf} onNavigate={handlePick} />
      )}
      <Toasts items={toasts} dismiss={(tid) => setToasts((x) => x.filter((y) => y.id !== tid))} />
    </>
  );
}
