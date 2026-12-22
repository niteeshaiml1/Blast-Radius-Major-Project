import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import type { ProjectInfo, Report } from "../types";
import Settings from "../Settings";
import Overview from "./Overview";
import ArchitectureExplorer from "./Architecture";
import Impact from "./Impact";
import Health from "./Health";
import ActivityView from "./Activity";
import type { Architecture } from "./types";
import MonitorBadge from "./MonitorBadge";
import "./business.css";
import "./home.css";

type Section = "overview" | "architecture" | "impact" | "activity" | "health";

const SECTIONS: { id: Section; label: string }[] = [
  { id: "overview", label: "Overview" },
  { id: "architecture", label: "Explore architecture" },
  { id: "impact", label: "Analyze a change" },
  { id: "activity", label: "History & reports" },
];

interface Props { id: string; onHome: () => void; onAdvanced: () => void }

export default function BusinessApp({ id, onHome, onAdvanced }: Props) {
  const [arch, setArch] = useState<Architecture | null>(null);
  const [info, setInfo] = useState<ProjectInfo | null>(null);
  const [section, setSection] = useState<Section>(() => {
    const raw = location.hash.split("/")[3];
    const s = raw === "history" || raw === "reports" ? "activity" : raw as Section | undefined;
    return s && ["overview", "architecture", "impact", "activity", "health"].includes(s) ? s : "overview";
  });
  const [domainFocus, setDomainFocus] = useState<string | undefined>();
  const [target, setTarget] = useState<{ files?: string[]; symbols?: string[] } | null>(() => {
    const q = new URLSearchParams(location.search).get("target");
    return q ? { files: [q] } : null;
  });
  const [report, setReport] = useState<Report | null>(null);
  const [settings, setSettings] = useState(() => new URLSearchParams(location.search).get("settings") === "1");
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    api.project(id).then(setInfo).catch((e) => setError(e.message));
    api.architecture(id).then(setArch).catch((e) => setError(e.message));
  }, [id]);

  useEffect(() => { load(); }, [load]);

  const go = (s: Section, domain?: string) => {
    setDomainFocus(domain);
    setSection(s);
    window.scrollTo({ top: 0 });
  };

  const openImpact = (fileOrSymbol: string) => {
    if (fileOrSymbol.includes("::")) setTarget({ symbols: [fileOrSymbol] });
    else setTarget({ files: [fileOrSymbol] });
    go("impact");
  };

  if (error && !arch) {
    return (
      <div className="biz">
        <div className="biz-top"><div className="biz-brand" onClick={onHome}><span className="biz-mark" />Blast Radius</div></div>
        <div className="biz-main"><div className="biz-card">{error}</div></div>
      </div>
    );
  }

  if (!arch) {
    return <div className="biz"><div className="loading">Analysing projectâ€¦</div></div>;
  }

  return (
    <div className="biz">
      <header className="biz-top">
        <div className="biz-brand" onClick={onHome} title="All projects">
          <span className="biz-mark" />Blast Radius
        </div>
        <nav>
          {SECTIONS.map((s) => (
            <button key={s.id} className={section === s.id ? "on" : ""} onClick={() => go(s.id)}>{s.label}</button>
          ))}
        </nav>
        <div className="spacer" />
        <span className="meta" title={info?.root || info?.name}>{info?.name}</span>
        <button className="ghostbtn" onClick={() => { load(); }} title="Re-analyse the project">Refresh</button>
        <button className="ghostbtn" onClick={() => go("health")}>Health</button>
        <button className="ghostbtn" onClick={() => setSettings(true)}>Settings</button>
        <button className="ghostbtn" onClick={onAdvanced} title="The original Sigma.js dependency map">Graph view</button>
      </header>

      <main className="biz-main">
        <div className="page-head">
          <MonitorBadge projectId={id} onChanged={() => load()} />
          {section === "health" && <button className="biz-btn sm" onClick={() => go("overview")}>← Back to overview</button>}
        </div>
        {section === "overview" && <Overview arch={arch} onGo={(s, d) => go(s as Section, d)} projectId={id} onWhatIf={openImpact} />}
        {section === "architecture" && (
          <ArchitectureExplorer key={domainFocus || "root"} projectId={id} arch={arch} initialDomain={domainFocus || new URLSearchParams(location.search).get("domain") || undefined}
            initialModule={new URLSearchParams(location.search).get("module") || undefined}
            initialFile={new URLSearchParams(location.search).get("file") || undefined}
            impact={report?.impact || null} onWhatIf={openImpact} />
        )}
        {section === "impact" && (
          <Impact projectId={id} arch={arch} initialTarget={target} onReport={setReport} onGoReports={() => go("activity")} />
        )}
        {section === "activity" && (
          <ActivityView projectId={id} arch={arch} report={report} onReport={setReport} onGoImpact={() => go("impact")} />
        )}
        {section === "health" && <Health arch={arch} onWhatIf={openImpact} />}
      </main>

      {settings && (
        <Settings projectId={id} onClose={() => setSettings(false)}
          onSaved={() => { setSettings(false); load(); }} />
      )}
    </div>
  );
}









