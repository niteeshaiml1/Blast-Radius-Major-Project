/** Shapes returned by GET /api/v2/projects/{id}/architecture (engine/architecture.py). */

export interface ArchFunction {
  id: string; name: string; kind: string; line: number; callers: number; fan_in: number; fan_out: number;
}

export interface ArchFile {
  path: string; name: string; domain: string; module: string; language: string; lines: number;
  functions: number; classes: number; test: boolean; error: string | null;
  fan_in: number; fan_out: number; blast_size: number; function_list: ArchFunction[];
}

export interface ArchModule { id: string; name: string; files: string[] }

export interface ArchDomain {
  id: string; name: string; file_count: number; function_count: number; lines: number;
  languages: Record<string, number>; modules: ArchModule[]; tests: number; share: number;
  dependents: number; dependency_pairs: number;
}

export interface ArchEdge {
  source: string; target: string; weight: number; confirmed: number; possible: number;
  status: string; sample: string[];
}

export interface Capability {
  name: string; function: string; file: string; line: number; fan_in: number; domain: string;
  source: "inferred" | "configured"; why: string;
}

export interface ArchHealth {
  cycles: string[][];
  broken: { file: string; line: number; kind?: string; detail: string }[];
  hotspots: { path: string; fan_in: number; blast: number; domain: string; module: string }[];
  orphans: string[];
  untested: { path: string; blast: number; domain: string }[];
  rules: { rule: string; source: string; target: string }[];
  errors: { file: string; error: string }[];
}

export interface ArchOverview {
  name: string; files: number; modules: number; domains: number; links: number;
  confirmed_links: number; possible_links: number; cycles: number; broken: number;
  languages: Record<string, number>; engines: string[]; external_packages: number;
  tests: number; functions: number; analysis_ms: number; max_blast: number; max_depth: number;
}

export interface Architecture {
  root: string[];
  overview: ArchOverview;
  summary: string;
  domains: ArchDomain[];
  domain_edges: ArchEdge[];
  module_edges: ArchEdge[];
  file_edges: ArchEdge[];
  files: ArchFile[];
  external: { name: string; files: number; imports: number }[];
  capabilities: Capability[];
  health: ArchHealth;
  generated_from: string;
}

