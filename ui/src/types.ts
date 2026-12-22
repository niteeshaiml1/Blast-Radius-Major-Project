export type Level = "Low" | "Moderate" | "High" | "Critical";

export interface Contribution { label: string; raw: number; normalized: number; weight: number; points: number }

export interface FunctionImpact {
  id: string; name: string; kind: string; file: string; line: number;
  affected_functions: number; possible_functions: number; affected_files: number; share: number; critical: boolean;
  callers: { name: string; file: string; hops: number; possible?: boolean }[];
}

export interface Impact {
  changed: string[]; direct: string[]; indirect: string[]; possible: string[];
  hops: Record<string, number>; possible_hops: Record<string, number>; paths: Record<string, string[]>;
  depth: number; affected_count: number; affected_percentage: number; by_folder: Record<string, string[]>;
  level?: "file" | "function"; functions?: FunctionImpact[]; changed_symbols?: string[]; deleted?: string[];
  affected_function_count?: number; possible_function_count?: number;
}

export interface Risk {
  score: number; base_score: number; level: Level; thresholds: Record<string, number>;
  contributions: Record<string, Contribution>; overrides: { reason: string; minimum: number; applied: boolean }[];
  reasons: string[]; critical_changed: string[]; critical_affected: string[];
}

export interface DeltaRow { metric: string; before: number | string | null; after: number | string | null; change: number | null; tag: string }
export interface Delta {
  verdict: "improved" | "worsened" | "mixed" | "unchanged"; summary: string;
  rows: DeltaRow[]; file_rows: DeltaRow[]; project_rows: DeltaRow[];
  edges_added: [string, string][]; edges_removed: [string, string][]; links_before: number; links_after: number;
}

export interface Report {
  seq?: number; kind: string; label: string; time: number;
  impact: Impact; risk: Risk;
  tests: { to_run: string[]; maybe: string[]; total_tests: number; untested_changed: boolean };
  broken: { file: string; line: number; kind: string; detail: string }[];
  rule_violations: { rule: string; source: string; target: string }[];
  changed_symbols_display: string[];
  explanation: { source: string; headline: string; bullets: string[]; what_to_do: string[]; manager: string };
  delta?: Delta; notes?: Record<string, unknown>; analysis_ms: number;
}

export interface GraphNode {
  id: string; label: string; folder: string; language: string; lines: number; functions: number; classes: number;
  error: string | null; test: boolean; critical: boolean;
  fan_in: number; fan_out: number; degree_centrality: number; dependency_depth: number; blast_size: number;
}

export interface TierContainer { id: string; rank: number; label: string; depth_range: [number, number]; files: string[] }
export interface Tiers { tiers: TierContainer[]; node_tier: Record<string, string> }

export interface GraphData {
  nodes: GraphNode[]; edges: { source: string; target: string; types: string[]; status: string; symbols: string[] }[];
  stats: { files: number; edges: number; max_dependency_depth: number; max_blast: number; blast_surface: number; cycles: number; avg_fan_in: number };
  cycles: string[][]; hotspots: (GraphNode & { file: string })[];
  rule_violations: { rule: string; source: string; target: string }[];
  broken_references: { file: string; line: number; detail: string }[];
  errors: { file: string; error: string }[]; languages: Record<string, number>; engines: string[];
  limitations: string[]; analysis_ms: number; tiers: Tiers;
}

export interface SearchItem {
  id: string; kind: "file" | "function" | "class" | "method"; label: string; qualname: string | null;
  file: string; line: number; language?: string;
}

export interface CallGraphEntry { id: string; kind: "file" | "function"; label: string; file: string; line: number }
export interface CallGraphResult { target: string; kind: "file" | "function"; upstream: CallGraphEntry[]; downstream: CallGraphEntry[] }

export interface ProjectInfo {
  id: string; name: string; kind: string; root: string | null; source_ref: string | null;
  files?: number; links?: number; cycles?: number; languages?: Record<string, number>; is_git?: boolean;
  watching?: boolean; live_enabled?: boolean; error?: string | null; config_errors?: string[];
  ai?: { provider: string; model: string; base_url: string; has_key: boolean };
  simulations?: Record<string, string>; n_events?: number; last_level?: Level | null; opened?: number;
}

export interface EventRow { seq: number; time: number; kind: string; label: string; level: Level; score: number; affected: number; verdict: string | null }

export interface FunctionRow { id: string; name: string; kind: string; line: number; end: number; callers: number; caller_files: number }
