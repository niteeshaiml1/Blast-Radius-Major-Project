"""Consolidate navigation to four destinations and mount the monitoring badge."""
import io

P = r"C:\Users\nitee\Downloads\Blast-Radius-main\Blast-Radius-main\ui\src\business\BusinessApp.tsx"
t = io.open(P, encoding="utf-8").read()
out = []


def sub(old, new, label):
    global t
    if old not in t:
        out.append("MISS " + label)
        return
    t = t.replace(old, new, 1)
    out.append("ok   " + label)


sub(
    """import type { Architecture } from "./types";""",
    """import type { Architecture } from "./types";
import MonitorBadge from "./MonitorBadge";""",
    "import badge",
)

sub(
    """type Section = "overview" | "architecture" | "impact" | "history" | "reports" | "health";""",
    """type Section = "overview" | "architecture" | "impact" | "activity" | "health";""",
    "section type",
)

sub(
    """const SECTIONS: { id: Section; label: string }[] = [
  { id: "overview", label: "Project overview" },
  { id: "architecture", label: "Business architecture" },
  { id: "impact", label: "Change impact" },
  { id: "history", label: "Change history" },
  { id: "reports", label: "Reports" },
  { id: "health", label: "Architecture health" },
];""",
    """const SECTIONS: { id: Section; label: string }[] = [
  { id: "overview", label: "Overview" },
  { id: "architecture", label: "Explore architecture" },
  { id: "impact", label: "Analyze a change" },
  { id: "activity", label: "History & reports" },
];""",
    "nav list",
)

sub(
    """    const s = location.hash.split("/")[3] as Section | undefined;
    return s && ["overview", "architecture", "impact", "history", "reports", "health"].includes(s) ? s : "overview";""",
    """    const raw = location.hash.split("/")[3];
    const s = raw === "history" || raw === "reports" ? "activity" : raw as Section | undefined;
    return s && ["overview", "architecture", "impact", "activity", "health"].includes(s) ? s : "overview";""",
    "deep link mapping",
)

sub(
    """      <main className="biz-main">""",
    """      <main className="biz-main">
        <div className="page-head">
          <MonitorBadge projectId={id} onChanged={() => load()} />
          {section === "health" && <button className="biz-btn sm" onClick={() => go("overview")}>← Back to overview</button>}
        </div>""",
    "monitor badge mount",
)

sub(
    """        {section === "history" && <HistoryView projectId={id} arch={arch} onOpen={(r) => { setReport(r); go("reports"); }} />}
        {section === "reports" && (
          <ReportsView projectId={id} arch={arch} report={report} onOpen={setReport} onGoImpact={() => go("impact")} />
        )}""",
    """        {section === "activity" && (
          <ActivityView projectId={id} arch={arch} report={report} onReport={setReport} onGoImpact={() => go("impact")} />
        )}""",
    "activity section",
)

sub(
    """import HistoryView from "./History";""",
    """import ActivityView from "./Activity";""",
    "activity import",
)

sub(
    """        <button className="ghostbtn" onClick={() => setSettings(true)}>Settings</button>""",
    """        <button className="ghostbtn" onClick={() => go("health")}>Health</button>
        <button className="ghostbtn" onClick={() => setSettings(true)}>Settings</button>""",
    "health button",
)

io.open(P, "w", encoding="utf-8", newline="\n").write(t)
print("\n".join(out))
