import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api";
import type { Architecture } from "./types";
import type { Impact } from "../types";
import ArchitectureCanvas from "./architecture/ArchitectureCanvas";
import {
  ArchitectureBreadcrumbs, ArchitectureInspector, ArchitectureLegend, ArchitectureToolbar,
} from "./architecture/ArchitectureChrome";
import { buildVisibleGraph, locate, type FunctionGraph } from "./architecture/buildVisibleGraph";
import type { VNode } from "./architecture/graphTypes";
import "./architecture/architecture.css";

interface Props {
  projectId: string;
  arch: Architecture;
  initialDomain?: string;
  initialModule?: string;
  initialFile?: string;
  impact?: Impact | null;
  onWhatIf: (fileOrSymbol: string) => void;
}

type Level = 1 | 2 | 3 | 4;

export default function ArchitectureExplorer({ projectId, arch, initialDomain, initialModule, initialFile, impact, onWhatIf }: Props) {
  const [domainId, setDomainId] = useState<string | undefined>(initialDomain);
  const [moduleId, setModuleId] = useState<string | undefined>(initialModule);
  const [file, setFile] = useState<string | undefined>(initialFile);
  const [funcGraph, setFuncGraph] = useState<FunctionGraph | null>(null);
  const [hovered, setHovered] = useState<string | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [cmd, setCmd] = useState<{ type: "in" | "out" | "fit" | "reset"; n: number } | null>(null);
  const [showPossible, setShowPossible] = useState(true);
  const [showExternal, setShowExternal] = useState(false);
  const [q, setQ] = useState("");
  const cmdN = useRef(0);

  const domain = arch.domains.find((d) => d.id === domainId);
  const mod = domain?.modules.find((m) => m.id === moduleId);

  const level: Level = file ? 4 : mod ? 3 : domain ? 2 : 1;

  useEffect(() => {
    if (!file) { setFuncGraph(null); return; }
    let alive = true;
    api.functionGraph(projectId, file).then((g) => { if (alive) setFuncGraph(g as FunctionGraph); }).catch(() => setFuncGraph(null));
    return () => { alive = false; };
  }, [file, projectId]);

  const graph = useMemo(() => {
    if (file && funcGraph) return buildVisibleGraph(arch, { level: 4, file }, funcGraph);
    if (file && !funcGraph) return { nodes: [], edges: [] };
    return buildVisibleGraph(arch, { level, domainId, moduleId });
  }, [arch, level, domainId, moduleId, file, funcGraph]);

  const nodeById = useMemo(() => new Map(graph.nodes.map((n) => [n.id, n])), [graph]);
  const active = (hovered && nodeById.get(hovered)) || (selected && nodeById.get(selected)) || null;

  const reset = () => { setDomainId(undefined); setModuleId(undefined); setFile(undefined); setSelected(null); };

  const openNode = (n: VNode) => {
    setSelected(n.id);
    if (n.kind === "domain") { setDomainId(n.id); setModuleId(undefined); setFile(undefined); }
    else if (n.kind === "module") { setModuleId(n.id); setFile(undefined); }
    else if (n.kind === "file") { setFile(n.id); }
  };

  const trail = [
    { label: "Business architecture", onClick: () => reset() },
    ...(domain ? [{ label: domain.name, onClick: () => { setModuleId(undefined); setFile(undefined); } }] : []),
    ...(mod ? [{ label: mod.name, onClick: () => setFile(undefined) }] : []),
    ...(file ? [{ label: file.split("/").pop() || file }] : []),
  ];

  const results = useMemo(() => {
    const s = q.trim().toLowerCase();
    if (!s) return [];
    const out: { label: string; hint: string; go: () => void }[] = [];
    for (const d of arch.domains) {
      if (d.name.toLowerCase().includes(s) && out.length < 12)
        out.push({ label: d.name, hint: `${d.file_count} files`, go: () => { setDomainId(d.id); setModuleId(undefined); setFile(undefined); } });
    }
    for (const d of arch.domains) for (const m of d.modules) {
      if ((m.name.toLowerCase().includes(s) || `${d.name} / ${m.name}`.toLowerCase().includes(s)) && out.length < 12)
        out.push({ label: `${d.name} / ${m.name}`, hint: `${m.files.length} files`, go: () => { setDomainId(d.id); setModuleId(m.id); setFile(undefined); } });
    }
    for (const f of arch.files) {
      if (f.path.toLowerCase().includes(s) && out.length < 12) {
        const d = arch.domains.find((x) => x.modules.some((m) => m.files.includes(f.path)));
        const m = d?.modules.find((mm) => mm.files.includes(f.path));
        if (d && m) out.push({ label: f.path, hint: `${d.name} / ${m.name}`, go: () => { setDomainId(d.id); setModuleId(m.id); setFile(f.path); } });
      }
    }
    for (const c of arch.capabilities) {
      if (c.function.toLowerCase().includes(s) && out.length < 16) {
        const d = arch.domains.find((x) => x.modules.some((m) => m.files.includes(c.file)));
        const m = d?.modules.find((mm) => mm.files.includes(c.file));
        if (d && m) out.push({ label: c.function, hint: `${d.name} / ${m.name}`, go: () => { setDomainId(d.id); setModuleId(m.id); setFile(c.file); } });
      }
    }
    return out;
  }, [q, arch]);

  const jump = (x: ReturnType<typeof locate>) => {
    if (!x) return;
    setDomainId(x.domainId); setModuleId(x.moduleId); setFile(x.file); setQ("");
  };

  const bump = (type: "in" | "out" | "fit" | "reset") => setCmd({ type, n: ++cmdN.current });

  return (
    <div className="arch-wrap">
      <div className="arch-top">
        <div className="arch-title">
          <h1>Business architecture</h1>
          <p>
            <span className="arch-levelchip">Level {level} &middot; {level === 1 ? "Business domains" : level === 2 ? "Modules" : level === 3 ? "Files" : "Functions"}</span>{" "}
            {arch.overview.files} files &middot; {arch.overview.domains} business areas &middot; external libraries hidden
          </p>
        </div>
        <div className="arch-search">
          <input value={q} placeholder="Search domains, modules, files, functionsâ€¦" onChange={(e) => setQ(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter") { jump(locate(arch, q)); } }} />
          {results.length > 0 && (
            <div className="arch-results">
              {results.map((r, i) => (
                <button key={i} onClick={() => { r.go(); setQ(""); }}>
                  <b>{r.label}</b><span>{r.hint}</span>
                </button>
              ))}
            </div>
          )}
        </div>
        <ArchitectureToolbar onZoom={(t) => bump(t)} onFit={() => bump("fit")} onReset={() => bump("reset")} />
      </div>

      <ArchitectureBreadcrumbs trail={trail} onGo={(i) => {
        if (i === 0) reset();
        else if (i === 1) { setModuleId(undefined); setFile(undefined); }
        else if (i === 2) setFile(undefined);
      }} />

      <div className="arch-body">
        <div className="arch-stage">
          <ArchitectureCanvas graph={graph} selected={selected} hovered={hovered} onHover={setHovered}
            onOpen={openNode} cmd={cmd} impact={impact || null} showPossible={showPossible}
            activeId={hovered || selected} />

          <ArchitectureLegend showPossible={showPossible} showExternal={showExternal}
            onTogglePossible={() => setShowPossible((v) => !v)} onToggleExternal={() => setShowExternal((v) => !v)} />

          {showExternal && (
            <div className="arch-ext">
              <h4>External libraries ({arch.external.length})</h4>
              <div className="arch-ext-list">
                {arch.external.slice(0, 24).map((e) => (
                  <span key={e.name} className="ext-chip" title={`${e.files} files`}>{e.name}</span>
                ))}
                {arch.external.length === 0 && <span className="biz-note">None detected.</span>}
              </div>
              <p className="biz-note">Hidden from the map on purpose â€” they are not part of your business logic.</p>
            </div>
          )}
        </div>

        <ArchitectureInspector node={active} graph={graph} arch={arch} impact={impact || null} onOpen={openNode}
          level={level === 1 ? "Business domains" : level === 2 ? "Modules" : level === 3 ? "Files" : "Functions"} />
      </div>

      {file && (
        <div className="arch-actions">
          <button className="arch-btn primary" onClick={() => onWhatIf(file)}>Analyse a change to this file â†’</button>
          <button className="arch-btn" onClick={() => setFile(undefined)}>â† Back to files</button>
        </div>
      )}
    </div>
  );
}





