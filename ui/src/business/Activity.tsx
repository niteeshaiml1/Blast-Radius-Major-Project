import { useState } from "react";
import type { Architecture } from "./types";
import type { Report } from "../types";
import HistoryView from "./History";
import ReportsView from "./Reports";

interface Props {
  projectId: string;
  arch: Architecture;
  report: Report | null;
  onReport: (r: Report) => void;
  onGoImpact: () => void;
}

/** One destination for "History & reports": two tabs over the same recorded analyses. */
export default function ActivityView({ projectId, arch, report, onReport, onGoImpact }: Props) {
  const [tab, setTab] = useState<"history" | "report">("history");

  return (
    <div className="biz-grid" style={{ gap: 16 }}>
      <div className="biz-head" style={{ marginBottom: 0 }}>
        <div>
          <h1>History &amp; reports</h1>
          <p>Every analysis Blast Radius has recorded for this project, and the report for the selected one.</p>
        </div>
      </div>

      <div className="seg">
        <button className={tab === "history" ? "on" : ""} onClick={() => setTab("history")}>Change history</button>
        <button className={tab === "report" ? "on" : ""} onClick={() => setTab("report")}>Impact report</button>
      </div>

      {tab === "history"
        ? <HistoryView projectId={projectId} arch={arch} onOpen={(r) => { onReport(r); setTab("report"); }} />
        : <ReportsView projectId={projectId} arch={arch} report={report} onOpen={onReport} onGoImpact={onGoImpact} />}
    </div>
  );
}
