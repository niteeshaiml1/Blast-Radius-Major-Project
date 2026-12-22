"""Add monitor API helpers to ui/src/api.ts."""
import io

P = r"C:\Users\nitee\Downloads\Blast-Radius-main\Blast-Radius-main\ui\src\api.ts"
t = io.open(P, encoding="utf-8").read()

if "monitorControl" not in t:
    anchor = '  live: (id: string, enabled: boolean) => post<{ live: boolean }>(`/projects/${id}/live`, { enabled }),'
    add = anchor + """
  monitor: (id: string) => call<{ pid: string; watching: boolean; analyzing: boolean; version: number; last_file: string | null; last_analysis: number | null; error: string | null; root: string | null }>(`/projects/${id}/monitor`),
  monitorControl: (id: string, kind: "pause" | "resume" | "reanalyze") =>
    post<{ pid: string; watching: boolean; analyzing: boolean; version: number; last_file: string | null; last_analysis: number | null; error: string | null; root: string | null }>(`/projects/${id}/monitor`, { kind }),"""
    assert anchor in t
    t = t.replace(anchor, add, 1)

if '"analysis"' not in t:
    t = t.replace(
        '  | { type: "status"; live: boolean }',
        '  | { type: "status"; live: boolean; status?: Record<string, unknown> }\n'
        '  | { type: "analysis"; state: "started" | "completed" | "failed"; files?: string[]; version?: number; time?: number; message?: string }',
        1,
    )

io.open(P, "w", encoding="utf-8", newline="\n").write(t)
print("api patched")
