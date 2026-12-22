/** Presentation-layer types for the architecture canvas. The analysis graph stays untouched. */
export type NodeKind = "domain" | "module" | "file" | "function" | "context";
export type ImpactState = "changed" | "direct" | "indirect" | "possible" | null;

export interface VNode {
  id: string;
  kind: NodeKind;
  label: string;
  sub?: string;
  badge?: string;
  meta?: unknown;
  /** extra stat cells rendered inside the node */
  stats?: [string, string][];
  x: number;
  y: number;
  w: number;
  h: number;
}

export interface VEdge {
  source: string;
  target: string;
  weight: number;
  confirmed: number;
  possible: number;
  status: string;
  dashed?: boolean;
}

export interface VGraph { nodes: VNode[]; edges: VEdge[] }

export const NODE_SIZE: Record<NodeKind, { w: number; h: number }> = {
  domain: { w: 292, h: 148 },
  module: { w: 258, h: 112 },
  file: { w: 244, h: 92 },
  function: { w: 228, h: 58 },
  context: { w: 208, h: 76 },
};
