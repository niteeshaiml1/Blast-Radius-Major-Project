import { useEffect, useRef, useState, type ReactNode } from "react";
import type { Level } from "./types";

export const LEVEL_COLOR: Record<Level, string> = { Low: "var(--lv-low)", Moderate: "var(--lv-moderate)", High: "var(--lv-high)", Critical: "var(--lv-critical)" };

export function LevelBadge({ level }: { level?: Level | null }) {
  if (!level) return null;
  return <span className={`badge lv-${level}`}>{level}</span>;
}

/** Half-circle gauge for the 0-100 risk score, with the level written underneath (not colour alone). */
export function Gauge({ score, level }: { score: number; level: Level }) {
  const r = 38, c = Math.PI * r, pct = Math.max(0, Math.min(100, score)) / 100;
  return (
    <svg className="gauge" viewBox="0 0 92 92" role="img" aria-label={`Risk ${score} out of 100, ${level}`}>
      <path d={`M8 56 A${r} ${r} 0 0 1 84 56`} fill="none" stroke="var(--panel-2)" strokeWidth="10" strokeLinecap="round" />
      <path d={`M8 56 A${r} ${r} 0 0 1 84 56`} fill="none" stroke={LEVEL_COLOR[level]} strokeWidth="10" strokeLinecap="round"
        strokeDasharray={`${c * pct} ${c}`} />
      <text x="46" y="54" textAnchor="middle" fontSize="20" fontWeight="700" fill="currentColor">{Math.round(score)}</text>
      <text x="46" y="78" textAnchor="middle" fontSize="11" fill="var(--muted)">/ 100</text>
    </svg>
  );
}

export function Spinner() { return <span className="spinner" aria-label="Loading" />; }

export function Menu({ label, children, disabled }: { label: ReactNode; children: (close: () => void) => ReactNode; disabled?: boolean }) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const h = (e: MouseEvent) => { if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("mousedown", h);
    return () => document.removeEventListener("mousedown", h);
  }, []);
  return (
    <div className="menu" ref={ref}>
      <button className="btn" disabled={disabled} onClick={() => setOpen(!open)} aria-expanded={open}>{label} ▾</button>
      {open && <div className="menu-list card">{children(() => setOpen(false))}</div>}
    </div>
  );
}

export interface Toast { id: number; title: string; body?: string; level?: Level; onClick?: () => void }

export function Toasts({ items, dismiss }: { items: Toast[]; dismiss: (id: number) => void }) {
  return (
    <div className="toasts" aria-live="polite">
      {items.map((t) => (
        <div key={t.id} className="toast card" onClick={() => { t.onClick?.(); dismiss(t.id); }}>
          <div className="row"><strong className="grow ellipsis">{t.title}</strong><LevelBadge level={t.level} /></div>
          {t.body && <div className="small muted" style={{ marginTop: 4 }}>{t.body}</div>}
        </div>
      ))}
    </div>
  );
}

export const short = (p: string) => (p.includes("::") ? p.split("::").pop()! : p.split("/").pop()!);

export function timeAgo(t: number) {
  const s = Math.max(0, Date.now() / 1000 - t);
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  return new Date(t * 1000).toLocaleDateString();
}

export function Modal({ title, onClose, children, footer }: { title: string; onClose: () => void; children: ReactNode; footer?: ReactNode }) {
  useEffect(() => {
    const h = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [onClose]);
  return (
    <div className="modal-bg" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="modal card" role="dialog" aria-modal="true" aria-label={title}>
        <div className="modal-head"><h3 className="grow">{title}</h3><button className="btn ghost" onClick={onClose} aria-label="Close">✕</button></div>
        <div className="modal-body">{children}</div>
        {footer && <div className="modal-foot">{footer}</div>}
      </div>
    </div>
  );
}
