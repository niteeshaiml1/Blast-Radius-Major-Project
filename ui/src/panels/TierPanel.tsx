import { useEffect, useMemo, useState } from "react";
import type { GraphData } from "../types";
import { short } from "../ui";

const DEFAULT_SHOWN = 15;

interface Props { data: GraphData; selected: string | null; revealId?: string | null; onPick: (file: string) => void; onWhatIf: (file: string) => void }

export default function TierPanel({ data, selected, revealId, onPick, onWhatIf }: Props) {
  const tiers = data.tiers?.tiers || [];
  const nodeById = useMemo(() => new Map(data.nodes.map((n) => [n.id, n])), [data]);
  const [expanded, setExpanded] = useState<Set<string>>(new Set());

  useEffect(() => {
    if (!revealId) return;
    const tierId = data.tiers?.node_tier?.[revealId];
    if (tierId) setExpanded((s) => (s.has(tierId) ? s : new Set(s).add(tierId)));
  }, [revealId, data]);

  if (!tiers.length) return <div className="muted small">Not enough files to infer architecture tiers.</div>;

  return (
    <>
      <div className="small muted">
        Horizontal layers inferred from how deep each file's dependency chain runs, not from folder names.
        Top = entrypoints that pull in the most; bottom = leaves nothing else depends on.
      </div>
      {tiers.map((t) => {
        const isOpen = expanded.has(t.id);
        const shown = isOpen ? t.files : t.files.slice(0, DEFAULT_SHOWN);
        const hidden = t.files.length - shown.length;
        return (
          <div key={t.id} className="section card pad" style={{ padding: 10 }}>
            <div className="row" style={{ marginBottom: 6 }}>
              <strong className="grow">{t.label}</strong>
              <span className="tiny muted" title="dependency depth range in this tier">depth {t.depth_range[0]}-{t.depth_range[1]}</span>
              <span className="tiny muted">{t.files.length} file{t.files.length === 1 ? "" : "s"}</span>
            </div>
            <ul className="list">
              {shown.map((f) => {
                const n = nodeById.get(f);
                return (
                  <li key={f} className={"row click" + (selected === f ? " sel" : "")} data-path={f}
                    onClick={() => onPick(f)} title={f}>
                    <span className="ellipsis grow">{short(f)}</span>
                    {n && n.blast_size > 0 && <span className="tiny muted" title="files affected if it changes">{n.blast_size}</span>}
                    <button className="btn small" onClick={(e) => { e.stopPropagation(); onWhatIf(f); }}>What if?</button>
                  </li>
                );
              })}
            </ul>
            {hidden > 0 && (
              <button className="btn small ghost" onClick={() => setExpanded((s) => new Set(s).add(t.id))}>
                Show {hidden} more
              </button>
            )}
            {isOpen && t.files.length > DEFAULT_SHOWN && (
              <button className="btn small ghost" onClick={() => setExpanded((s) => { const n = new Set(s); n.delete(t.id); return n; })}>
                Show fewer
              </button>
            )}
          </div>
        );
      })}
    </>
  );
}
