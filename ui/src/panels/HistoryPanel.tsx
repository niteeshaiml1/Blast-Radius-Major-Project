import type { EventRow } from "../types";
import { LevelBadge, timeAgo } from "../ui";

const ICON: Record<string, string> = { save: "💾", simulated: "🧪", diff: "🔀", whatif: "❓", initial: "📂" };

interface Props { events: EventRow[]; current?: number; onOpen: (seq: number) => void; onClear: () => void }

export default function HistoryPanel({ events, current, onOpen, onClear }: Props) {
  if (!events.length) return <div className="muted">No events yet.</div>;
  return (
    <>
      <div className="row"><span className="grow small muted">Every save, change check and simulation is kept here, even after a restart.</span>
        <button className="btn small ghost danger" onClick={onClear}>Clear</button></div>
      <ul className="list">
        {events.map((e) => (
          <li key={e.seq} className={"click" + (e.seq === current ? " sel" : "")} onClick={() => onOpen(e.seq)}
            style={e.seq === current ? { background: "var(--accent-soft)" } : undefined}>
            <div className="row">
              <span aria-hidden>{ICON[e.kind] || "•"}</span>
              <span className="grow ellipsis" title={e.label}>{e.label}</span>
              {e.kind !== "initial" && <LevelBadge level={e.level} />}
            </div>
            <div className="row tiny muted" style={{ paddingLeft: 24 }}>
              <span>{timeAgo(e.time)}</span>
              {e.kind !== "initial" && <span>· {e.affected} affected · {e.score}/100</span>}
              {e.verdict && e.verdict !== "unchanged" && <span className={`tag ${e.verdict}`}>{e.verdict}</span>}
            </div>
          </li>
        ))}
      </ul>
    </>
  );
}
